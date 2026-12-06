"""What the owner is doing, from window geometry, input time and sound (ADR-023; design
``docs/explorations/2026-11-29-workspace-aware-cards.md`` §5; measured in ``spikes/workspace``, closed 2026-11-30).

Swift uses one reading: whether the foreground window's monitor is Immersive (a film or a game), which holds what Swift
would show (``Lifecycle.set_watching``, the hold ``calls.py`` already gives a call). Sharing (a call or presentation
mode) stays with ``calls.py``.

Privacy (§5.2): reads only window handles and rectangles, monitor rectangles and work areas, a window's class name
(compared here with a few fixed names and dropped), seconds since the last input, which process ids have an active
Core Audio session, and ``SHQueryUserNotificationState``. Never titles, content, URLs, screenshots, UI Automation,
media titles or keystrokes. Process names are only compared in memory, and nothing here is logged.
"""

from __future__ import annotations

import ctypes
import sys
import threading
from ctypes import wintypes as wt
from dataclasses import dataclass, field
from typing import Any, ClassVar

FREE, WORKING, IMMERSIVE, SHARING = "free", "working", "immersive", "sharing"
POLL_S = 2.0
WORKING_S = 60.0  # input this recent: Working
FREE_S = 120.0  # no input this long: Free
NEAR_IDLE_S = 20.0  # a near-full window with sound needs this long without input to be Immersive
NEAR_FRACTION = 0.8  # of the monitor's work area
ENTER_S = 5.0  # a context must hold this long to take effect
LEAVE_IMMERSIVE_S = 10.0  # Immersive must be gone this long to end
QUNS_BUSY, QUNS_D3D, QUNS_PRESENTATION, QUNS_APP = 2, 3, 4, 7  # SHQueryUserNotificationState


# --- Pure part: classification and hysteresis (tests/unit/test_workspace_probe.py, test_workspace.py) ------------

@dataclass(frozen=True)
class Reading:
    """One monitor at one poll. Window fields describe that monitor's front window; call/presenting are PC-wide."""

    idle_s: float
    fullscreen: bool = False  # covers the whole monitor rectangle (win.rs foreground_fullscreen's test)
    near_full: bool = False  # covers >= 80 % of the monitor's work area
    audio: bool = False  # the window's process (or a child of it) has an active audio session
    desktop: bool = False  # the front window is Progman/WorkerW
    d3d: bool = False  # SHQueryUserNotificationState says D3D full screen, and this is the foreground's monitor
    busy: bool = False  # it says BUSY or APP (a full-screen app, or presentation settings), on the foreground's monitor
    call: bool = False
    presenting: bool = False


def classify(r: Reading) -> tuple[str | None, list[str]]:
    """The raw context for one reading (§5.1), with its reason codes. ``None``: idle between 60 s and 2 min with
    nothing else, so the context stays as it is (the design leaves that gap; keeping it favours the quieter one)."""
    if r.call or r.presenting:
        return SHARING, [c for c, on in (("call", r.call), ("presenting", r.presenting)) if on]
    if r.fullscreen or r.d3d:
        return IMMERSIVE, ["fullscreen"] if r.fullscreen else ["d3d"]
    # BUSY is PC-wide and goes stale (blinks while typing, 14:38:42; held over a silent window, 2026-12-06): it counts
    # only for a near-full window that plays sound itself, like the full-screen Sudoku (final run 04:18:51).
    if r.busy and r.near_full and r.audio:
        return IMMERSIVE, ["busy", "near_full", "audio"]
    if r.near_full and r.audio and r.idle_s >= NEAR_IDLE_S:
        return IMMERSIVE, ["near_full", "audio", "no_input_20s"]
    if r.desktop:
        return FREE, ["desktop"]
    if r.idle_s < WORKING_S:
        return WORKING, ["typing"]
    if r.idle_s >= FREE_S:
        return FREE, ["no_input_2m"]
    return None, ["between"]


def presenting(quns: int) -> bool:
    """Sharing from SHQueryUserNotificationState: presentation mode only. BUSY is what Windows reports for any
    full-screen app (every full-screen film in the owner run, 2026-11-29), and D3D is a game: both are Immersive.
    calls.py's ``_PRESENTING = {2, 3, 4}`` would make them Sharing."""
    return quns == QUNS_PRESENTATION


def monitor_idle(idle_s: float, foreground_here: bool) -> float:
    """Input belongs to the foreground window's monitor; the others count as idle (final run 2026-11-30 04:19:43:
    typing on monitor 1 turned monitor 2's maximised game Working). Unknown foreground: input counts everywhere."""
    return idle_s if foreground_here else float("inf")


def busy(quns: int) -> bool:
    """Windows says a full-screen app is in front: BUSY, or APP (a full-screen Store app; owner re-run 15:30:50)."""
    return quns in (QUNS_BUSY, QUNS_APP)


def fullscreen(covers_monitor: bool, maximised: bool, caption: bool) -> bool:
    """win.rs's rectangle test, less a maximised window with a title bar: with an auto-hidden taskbar a maximised
    Word covers the monitor too. Chromium's full screen keeps WS_MAXIMIZE and drops WS_CAPTION, so it still counts."""
    return covers_monitor and not (maximised and caption)


def leading_run(zorder: list[tuple[int, int]]) -> list[int]:
    """The front app's windows: from the monitor's front window down the z-order, ``(hwnd, app pid)`` pairs, the
    windows until the first one from another app. A Store game's ad strip sits above its full-screen window."""
    return [h for h, pid in zorder[: next((i for i, (_, p) in enumerate(zorder) if p != zorder[0][1]), len(zorder))]]


@dataclass
class Hysteresis:
    """§5.1: a context takes effect after holding ENTER_S; Immersive ends only after LEAVE_IMMERSIVE_S without it."""

    current: str | None = None
    _pending: str | None = field(default=None, repr=False)
    _pending_since: float = 0.0
    _other_since: float | None = None  # first poll, in the current run, whose raw context wasn't the current one

    def step(self, raw: str | None, now: float) -> bool:
        """Feed one raw context; True when the effective context changes."""
        if raw is None or raw == self.current:
            self._pending, self._other_since = None, None
            return False
        if self._other_since is None:
            self._other_since = now
        if raw != self._pending:
            self._pending, self._pending_since = raw, now
        held = now - self._pending_since >= ENTER_S
        if self.current == IMMERSIVE and now - self._other_since < LEAVE_IMMERSIVE_S:
            held = False
        if held:
            self.current, self._pending, self._other_since = raw, None, None
        return held


# --- Windows readers ------------------------------------------------------------------------------------------------

class RECT(ctypes.Structure):
    _fields_: ClassVar[list[Any]] = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class MONITORINFO(ctypes.Structure):
    _fields_: ClassVar[list[Any]] = [("cbSize", wt.DWORD), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", wt.DWORD)]


def covers(r: RECT, m: RECT) -> bool:
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


def overlap(r: RECT, m: RECT) -> float:
    w = max(0, min(r.right, m.right) - max(r.left, m.left))
    h = max(0, min(r.bottom, m.bottom) - max(r.top, m.top))
    area = (m.right - m.left) * (m.bottom - m.top)
    return w * h / area if area else 0.0


class Windows:
    """Monitors and, per monitor, its front window. Rectangles and handles only."""

    GW_HWNDNEXT, GWL_EXSTYLE = 2, -20
    WS_EX_TOOLWINDOW, WS_EX_TOPMOST = 0x80, 0x8
    DWMWA_CLOAKED = 14

    def __init__(self) -> None:
        self.u = ctypes.windll.user32
        self.dwm = ctypes.windll.dwmapi
        # No DPI change here: Swift's process keeps its own setting. Rectangles and monitors are read in the same
        # (possibly scaled) space, so the comparisons hold; the spike sets per-monitor awareness for its log.
        for f in ("GetForegroundWindow", "GetTopWindow", "GetWindow", "MonitorFromWindow"):
            getattr(self.u, f).restype = wt.HANDLE
        self.u.GetWindow.argtypes = [wt.HWND, wt.UINT]
        self.u.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
        self.u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        self.u.GetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int]

    def monitors(self) -> list[int]:
        found: list[int] = []
        proc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HANDLE, wt.HDC, ctypes.POINTER(RECT), wt.LPARAM)
        self.u.EnumDisplayMonitors(None, None, proc(lambda h, *_: found.append(h) or True), 0)
        return found

    def info(self, mon: int) -> MONITORINFO:
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(mi)
        self.u.GetMonitorInfoW(wt.HANDLE(mon), ctypes.byref(mi))
        return mi

    def kind(self, hwnd: int) -> str:
        """``desktop``, ``frame`` (a Store app's ApplicationFrameWindow), ``core`` (its CoreWindow) or ``app``. The
        class name is compared here and dropped; only this word is kept."""
        buf = ctypes.create_unicode_buffer(32)
        self.u.GetClassNameW(wt.HWND(hwnd), buf, 32)
        return {"Progman": "desktop", "WorkerW": "desktop", "ApplicationFrameWindow": "frame",
                "Windows.UI.Core.CoreWindow": "core"}.get(buf.value, "app")

    def desktop(self, hwnd: int) -> bool:
        return self.kind(hwnd) == "desktop"

    def skip(self, hwnd: int, fg: int) -> str:
        """Why this window can't be a monitor's front window, or ``""``."""
        h = wt.HWND(hwnd)
        if not self.u.IsWindowVisible(h):
            return "hidden"
        if self.u.IsIconic(h):
            return "minimised"
        ex = self.u.GetWindowLongPtrW(h, self.GWL_EXSTYLE)
        if ex & self.WS_EX_TOOLWINDOW:
            return "tool"  # taskbars, Swift's own overlay
        if ex & self.WS_EX_TOPMOST and hwnd != fg:
            return "topmost"  # picture-in-picture
        cloaked = ctypes.c_int()
        self.dwm.DwmGetWindowAttribute(h, self.DWMWA_CLOAKED, ctypes.byref(cloaked), 4)
        return "cloaked" if cloaked.value else ""

    def _candidate(self, hwnd: int, fg: int) -> bool:
        return not self.skip(hwnd, fg)

    def app_pid(self, hwnd: int) -> int:
        """The process behind a window: for a Store app's frame (owned by ApplicationFrameHost), its CoreWindow's."""
        if self.kind(hwnd) == "frame":
            core = self.u.FindWindowExW(wt.HWND(hwnd), None, "Windows.UI.Core.CoreWindow", None)
            if core:
                return self.pid(core)
        return self.pid(hwnd)

    def app_windows(self, front: int, mon: int, fg: int) -> list[int]:
        """``front`` and the windows below it on ``mon`` that belong to the same app (``leading_run``). The
        foreground counts even when it's a tool or topmost window, as long as it's visible and not cloaked."""
        zorder, h = [], front
        while h:
            if self.u.MonitorFromWindow(h, 2) == mon and (
                    self._candidate(h, fg) or (h == fg and self.skip(h, fg) in ("tool", "topmost"))):
                if self.kind(h) == "desktop":
                    break
                zorder.append((h, self.app_pid(h)))
                if zorder[-1][1] != zorder[0][1]:
                    break
            h = self.u.GetWindow(h, self.GW_HWNDNEXT)
        return leading_run(zorder)

    def front_windows(self, mons: list[int]) -> tuple[int | None, dict[int, int]]:
        """The foreground window, and each monitor's front window: the foreground on its own monitor, otherwise the
        highest normal window in z-order whose monitor it is. Desktop windows sit last, so an empty monitor gets one."""
        fg = self.u.GetForegroundWindow() or None
        front: dict[int, int] = {}
        if fg and (self.desktop(fg) or self._candidate(fg, fg)):
            front[self.u.MonitorFromWindow(fg, 2)] = fg
        h = self.u.GetTopWindow(None)
        while h and len(front) < len(mons):
            mon = self.u.MonitorFromWindow(h, 2)
            if mon not in front and (self._candidate(h, fg or 0) or self.desktop(h)):
                front[mon] = h
            h = self.u.GetWindow(h, self.GW_HWNDNEXT)
        return fg, front

    def rect(self, hwnd: int) -> RECT:
        r = RECT()
        self.u.GetWindowRect(wt.HWND(hwnd), ctypes.byref(r))
        return r

    def pid(self, hwnd: int) -> int:
        p = wt.DWORD()
        self.u.GetWindowThreadProcessId(wt.HWND(hwnd), ctypes.byref(p))
        return p.value


class Audio:
    """Process ids with an active render session on any active output device (Core Audio, comtypes).

    Reads only each session's state and process id: no display names, icons or volumes."""

    def __init__(self) -> None:
        import comtypes
        from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
        from comtypes.client import CreateObject

        P = ctypes.POINTER
        LPWSTR = ctypes.c_wchar_p

        class IAudioSessionControl2(IUnknown):
            _iid_ = GUID("{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}")
            _methods_: ClassVar[list[Any]] = [  # IAudioSessionControl first, then its own; only GetState and GetProcessId are called
                COMMETHOD([], HRESULT, "GetState", (["out"], P(ctypes.c_int), "state")),
                COMMETHOD([], HRESULT, "GetDisplayName", (["out"], P(LPWSTR))),
                COMMETHOD([], HRESULT, "SetDisplayName", (["in"], LPWSTR), (["in"], P(GUID))),
                COMMETHOD([], HRESULT, "GetIconPath", (["out"], P(LPWSTR))),
                COMMETHOD([], HRESULT, "SetIconPath", (["in"], LPWSTR), (["in"], P(GUID))),
                COMMETHOD([], HRESULT, "GetGroupingParam", (["out"], P(GUID))),
                COMMETHOD([], HRESULT, "SetGroupingParam", (["in"], P(GUID)), (["in"], P(GUID))),
                COMMETHOD([], HRESULT, "RegisterAudioSessionNotification", (["in"], ctypes.c_void_p)),
                COMMETHOD([], HRESULT, "UnregisterAudioSessionNotification", (["in"], ctypes.c_void_p)),
                COMMETHOD([], HRESULT, "GetSessionIdentifier", (["out"], P(LPWSTR))),
                COMMETHOD([], HRESULT, "GetSessionInstanceIdentifier", (["out"], P(LPWSTR))),
                COMMETHOD([], HRESULT, "GetProcessId", (["out"], P(wt.DWORD), "pid")),
            ]

        class IAudioSessionEnumerator(IUnknown):
            _iid_ = GUID("{E2F5BB11-0570-40CA-ACDD-3AA01277DEE8}")
            _methods_: ClassVar[list[Any]] = [
                COMMETHOD([], HRESULT, "GetCount", (["out"], P(ctypes.c_int), "n")),
                COMMETHOD([], HRESULT, "GetSession", (["in"], ctypes.c_int), (["out"], P(P(IUnknown)), "s")),
            ]

        class IAudioSessionManager2(IUnknown):
            _iid_ = GUID("{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}")
            _methods_: ClassVar[list[Any]] = [  # IAudioSessionManager's two first
                COMMETHOD([], HRESULT, "GetAudioSessionControl", (["in"], P(GUID)), (["in"], wt.DWORD),
                          (["out"], P(P(IUnknown)))),
                COMMETHOD([], HRESULT, "GetSimpleAudioVolume", (["in"], P(GUID)), (["in"], wt.DWORD),
                          (["out"], P(P(IUnknown)))),
                COMMETHOD([], HRESULT, "GetSessionEnumerator", (["out"], P(P(IAudioSessionEnumerator)), "e")),
            ]

        class IMMDevice(IUnknown):
            _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
            _methods_: ClassVar[list[Any]] = [
                COMMETHOD([], HRESULT, "Activate", (["in"], P(GUID)), (["in"], wt.DWORD), (["in"], ctypes.c_void_p),
                          (["out"], P(P(IUnknown)), "obj")),
            ]

        class IMMDeviceCollection(IUnknown):
            _iid_ = GUID("{0BD7A1BE-7A1A-44DB-8397-CC5392387B5E}")
            _methods_: ClassVar[list[Any]] = [
                COMMETHOD([], HRESULT, "GetCount", (["out"], P(ctypes.c_uint), "n")),
                COMMETHOD([], HRESULT, "Item", (["in"], ctypes.c_uint), (["out"], P(P(IMMDevice)), "d")),
            ]

        class IMMDeviceEnumerator(IUnknown):
            _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
            _methods_: ClassVar[list[Any]] = [
                COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], ctypes.c_int), (["in"], wt.DWORD),
                          (["out"], P(P(IMMDeviceCollection)), "c")),
            ]

        self._ctl2 = IAudioSessionControl2
        enum = CreateObject(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), interface=IMMDeviceEnumerator,
                            clsctx=comtypes.CLSCTX_ALL)
        devices = enum.EnumAudioEndpoints(0, 1)  # eRender, DEVICE_STATE_ACTIVE
        # shortcut: output devices are read once at start; a device plugged in later is missed until a restart.
        self._managers = []
        for i in range(devices.GetCount()):
            unk = devices.Item(i).Activate(IAudioSessionManager2._iid_, comtypes.CLSCTX_ALL, None)
            self._managers.append(unk.QueryInterface(IAudioSessionManager2))

    def active_pids(self) -> set[int]:
        pids: set[int] = set()
        for m in self._managers:
            sessions = m.GetSessionEnumerator()
            for i in range(sessions.GetCount()):
                s = sessions.GetSession(i).QueryInterface(self._ctl2)
                if s.GetState() == 1:  # AudioSessionStateActive
                    pids.add(s.GetProcessId())
        pids.discard(0)  # the system sounds session
        return pids


def audio_match(pid: int, active: set[int], procs: dict[int, tuple[str, int]]) -> str:
    """How the window's process relates to an active session: ``pid`` (itself), ``tree`` (a descendant of it, like
    Chrome's audio service), ``name`` (another process with the same exe name; not counted as audio) or ``-``."""
    if pid in active:
        return "pid"
    for a in active:
        p, hops = a, 0
        while p in procs and hops < 4:
            p, hops = procs[p][1], hops + 1
            if p == pid:
                return "tree"
    name = procs.get(pid, ("", 0))[0]
    if name and any(procs.get(a, ("", 0))[0] == name for a in active):
        return "name"
    return "-"


_local = threading.local()  # per thread: the COM objects stay in the thread (and apartment) that made them


class WatchProbe:
    """For ``calls.CallWatch``: is the foreground window's monitor Immersive? (``in_call`` is that watch's name for
    "the hold is on".) Reads only that monitor; the audio sessions only when a near-full window has had no input for
    ``NEAR_IDLE_S`` or Windows says BUSY, and nothing else already decides it (§5.2 Cost)."""

    def in_call(self) -> bool:
        if sys.platform != "win32":
            return False
        return classify(self.read())[0] == IMMERSIVE

    def read(self) -> Reading:
        from swift.presence import WindowsProbe as Idle

        win = getattr(_local, "win", None) or Windows()
        _local.win = win
        idle = Idle().idle_s()
        quns = ctypes.c_int()
        ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(quns))  # type: ignore[attr-defined]
        fg = win.u.GetForegroundWindow()
        if not fg:
            return Reading(idle_s=idle)
        mon = win.u.MonitorFromWindow(fg, 2)
        if win.desktop(fg):
            return Reading(idle_s=idle, desktop=True)
        mi, m = win.info(mon), win.info(mon).rcMonitor
        run = win.app_windows(fg, mon, fg)
        best = max(run, key=lambda w: overlap(win.rect(w), m)) if run else fg
        r = win.rect(best)
        zoomed = bool(win.u.IsZoomed(wt.HWND(best)))
        caption = win.u.GetWindowLongPtrW(wt.HWND(best), -16) & 0xC00000 == 0xC00000  # WS_CAPTION
        reading = Reading(idle_s=idle, fullscreen=fullscreen(covers(r, m), zoomed, caption),
                          near_full=overlap(r, mi.rcWork) >= NEAR_FRACTION, d3d=quns.value == QUNS_D3D,
                          busy=busy(quns.value))
        if classify(reading)[0] == IMMERSIVE or not reading.near_full or (idle < NEAR_IDLE_S and not reading.busy):
            return reading
        return Reading(**{**reading.__dict__, "audio": self._plays(win.app_pid(fg))})

    @staticmethod
    def _plays(pid: int) -> bool:
        import comtypes
        import psutil

        # shortcut: COM stays initialised on asyncio's shared worker threads (review 695cdfbb #8); nothing in src
        # conflicts today. A one-thread executor for the probe if anything else needs those threads in another mode.
        comtypes.CoInitialize()  # this pool thread's apartment; a second call only adds a reference
        audio = getattr(_local, "audio", None) or Audio()
        _local.audio = audio
        procs = {p.pid: ((p.info["name"] or "").lower(), p.info["ppid"] or 0) for p in psutil.process_iter(["name", "ppid"])}
        return audio_match(pid, audio.active_pids(), procs) in ("pid", "tree")
