"""Swift's desktop on Windows (ADR-012 D1-D2). Owner-run checks only: tests use ``fake.py``.

What each part uses:

| Part | Through |
|---|---|
| App in front, its process, focused window, last input, cursor, key presses | Win32 (``ctypes``) |
| Word: the selection, writing, undo | Word's object model (pywin32 ``win32com``) |
| Outlook: a draft for the owner to send | Outlook's object model |
| File Explorer: the selected files | ``Shell.Application`` |
| Focused control's type, password flag, selection; Value pattern; Gmail's compose fields | UI Automation (``comtypes``) |

UI Automation needs ``comtypes`` (``uv sync`` after it was added to ``pyproject.toml``).
Without it, the context reports the focused window's class instead of the control type,
writing at the focus goes straight to paste or keystrokes, and Gmail can't be filled in
(Outlook still can). ``uia_available()`` says which.

Writing tries, in order (ADR-012 §5.3): Word's object model; UI Automation's Value
pattern (an empty field only: Value replaces the whole field, and Swift never guesses the
caret); a clipboard paste (only when the clipboard holds nothing or plain text, which is
put back afterwards); keystrokes. UI Automation's Text pattern can read a selection but
not insert, so it is used for reading only.

Every COM call runs on one thread of its own (COM apartments), never on the event loop.
Nothing read here is logged; titles are used only to check the never-read list.
"""

from __future__ import annotations

import asyncio
import contextlib
import ctypes
import itertools
import os
import time
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes
from functools import partial
from typing import Any, TypeVar

import psutil
from loguru import logger

from swift.desktop import gmail_fill
from swift.desktop.base import (
    APP_NAMES, BROWSERS, TERMINALS, DesktopContext, DesktopError, Mode, NeverRead, Route, Where, WriteReceipt,
    HIDDEN_CONTROLS, app_name, hidden_controls, unrun_message,
)

T = TypeVar("T")

GMAIL_COMPOSE_URL = "https://mail.google.com/mail/?view=cm&fs=1"
GMAIL_WAIT_S = 20.0
# The compose URL opens in the default browser: its ProgId (UserChoice) -> its executable. Another ProgId: every browser.
DEFAULT_BROWSER_PROGIDS = {"MSEdgeHTM": "msedge.exe", "ChromeHTML": "chrome.exe", "BraveHTML": "brave.exe",
                           "FirefoxURL": "firefox.exe"}
URL_CHOICE_KEY = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice"
# Gmail's compose fields as UI Automation names them (its aria-labels).
GMAIL_FIELDS = {"to": ("To recipients", "To"), "subject": ("Subject",), "body": ("Message Body", "Message body")}
# The collapsed To row's text, when the compose window opened without the cursor in it; its row is a
# keyboard-focusable group two levels up (UIA tree read on this PC, 2026-11-14).
GMAIL_TO_ROW = ("Recipients",)
GMAIL_TO_ROW_DEPTH = 4
# A paste is read by the app after Ctrl+V is processed: wait before the clipboard changes again.
PASTE_SETTLE_S = 0.12
MAX_SELECTION_READ = 100_000

# UI Automation control type ids -> the words the context uses.
CONTROL_TYPES = {
    50000: "button", 50003: "combo box", 50004: "edit", 50005: "link", 50007: "list item", 50008: "list",
    50020: "text", 50025: "custom", 50026: "group", 50029: "data item", 50030: "document", 50032: "window",
    50033: "pane", 50036: "table",
}
# Win32 window classes of focused controls, when UI Automation isn't available.
WINDOW_CLASSES = {"Edit": "edit", "_WwG": "document", "Chrome_RenderWidgetHostHWND": "document",
                  "Scintilla": "edit", "NetUIHWND": "pane", "DirectUIHWND": "list"}

# ---- Win32 -------------------------------------------------------------------------------------

user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True) if os.name == "nt" else None
GWL_STYLE = -16
ES_PASSWORD = 0x20
EM_GETSEL = 0x00B0
WM_GETTEXT, WM_GETTEXTLENGTH = 0x000D, 0x000E
INPUT_MOUSE, INPUT_KEYBOARD, KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0, 1, 0x2, 0x4
MOUSEEVENTF_MOVE, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x1, 0x2, 0x4
MOUSEEVENTF_ABSOLUTE, MOUSEEVENTF_VIRTUALDESK = 0x8000, 0x4000
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79
SW_RESTORE = 9
GW_OWNER = 4
VK_RETURN, VK_SHIFT, VK_CONTROL, VK_RIGHT = 0x0D, 0x10, 0x11, 0x27
CF_TEXT, CF_OEMTEXT, CF_UNICODETEXT, CF_LOCALE = 1, 7, 13, 16
ULONG_PTR = ctypes.c_size_t


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD), ("hwndActive", wintypes.HWND),
                ("hwndFocus", wintypes.HWND), ("hwndCapture", wintypes.HWND), ("hwndMenuOwner", wintypes.HWND),
                ("hwndMoveSize", wintypes.HWND), ("hwndCaret", wintypes.HWND), ("rcCaret", wintypes.RECT)]


WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_UNION)]


def _foreground() -> int:
    return int(user32.GetForegroundWindow() or 0)


def _process(hwnd: int) -> tuple[int, int, str]:
    """(thread id, process id, executable name) of a window."""
    pid = wintypes.DWORD()
    tid = user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        exe = psutil.Process(pid.value).name()
    except psutil.Error:
        exe = ""
    return tid, pid.value, exe


def _title(hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, buffer, 512)
    return buffer.value


def _class(hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buffer, 256)
    return buffer.value


def _focus(tid: int) -> int:
    info = GUITHREADINFO(cbSize=ctypes.sizeof(GUITHREADINFO))
    if not user32.GetGUIThreadInfo(tid, ctypes.byref(info)):
        return 0
    return int(info.hwndFocus or 0)


def _key(vk: int, up: bool = False) -> INPUT:
    return INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=KEYBDINPUT(wVk=vk, dwFlags=KEYEVENTF_KEYUP if up else 0)))


def _click_inputs(x: int, y: int, back: tuple[int, int], desk: tuple[int, int, int, int]) -> list[INPUT]:
    """A left click at (x, y), then the pointer back, each event carrying its own position: an event without one
    lands wherever the pointer is when Windows handles it. ``desk`` is the virtual screen (left, top, width, height)."""
    left, top, width, height = desk

    def at(px: int, py: int, flags: int) -> INPUT:
        dx = (px - left) * 65535 // max(width - 1, 1)
        dy = (py - top) * 65535 // max(height - 1, 1)
        flags |= MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK
        return INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(dx=dx, dy=dy, dwFlags=flags)))

    return [at(x, y, MOUSEEVENTF_LEFTDOWN), at(x, y, MOUSEEVENTF_LEFTUP), at(*back, 0)]


def _send(inputs: list[INPUT]) -> None:
    if not inputs:
        return
    array = (INPUT * len(inputs))(*inputs)
    if user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT)) != len(inputs):
        raise DesktopError("Windows didn't accept Swift's key presses.", "Swift can't type into windows run as administrator.", reason="send_input_refused")


def _chord(modifier: int, key: int, times: int = 1) -> None:
    _send([_key(modifier), *([_key(key), _key(key, True)] * times), _key(modifier, True)])


def _keystrokes(text: str) -> list[INPUT]:
    """The key presses that type ``text``. A line break is Shift+Enter, never a bare Enter: in a chat
    app, a form or a search box Enter sends or submits, and nothing Swift writes is sent without a card."""
    inputs = []
    for char in text:
        if char == "\n":
            inputs += [_key(VK_SHIFT), _key(VK_RETURN), _key(VK_RETURN, True), _key(VK_SHIFT, True)]
            continue
        units = char.encode("utf-16-le")
        for i in range(0, len(units), 2):
            code = int.from_bytes(units[i:i + 2], "little")
            inputs += [INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=KEYBDINPUT(wScan=code, dwFlags=flags)))
                       for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)]
    return inputs


def _type(text: str) -> None:
    _send(_keystrokes(text))


def _edit_selection(hwnd: int) -> int:
    start, end = wintypes.DWORD(), wintypes.DWORD()
    user32.SendMessageW(hwnd, EM_GETSEL, ctypes.byref(start), ctypes.byref(end))
    return max(0, end.value - start.value)


def _edit_text(hwnd: int) -> str:
    length = user32.SendMessageW(hwnd, WM_GETTEXTLENGTH, 0, 0)
    buffer = ctypes.create_unicode_buffer(min(length, MAX_SELECTION_READ) + 1)
    user32.SendMessageW(hwnd, WM_GETTEXT, len(buffer), buffer)
    return buffer.value


# ---- clipboard ------------------------------------------------------------------------------------

_TEXT_FORMATS = {CF_TEXT, CF_OEMTEXT, CF_UNICODETEXT, CF_LOCALE}


def _clipboard(fn: Any) -> Any:
    import win32clipboard

    for _ in range(10):  # another app may hold it for a moment
        try:
            win32clipboard.OpenClipboard()
            break
        except Exception:  # noqa: BLE001
            time.sleep(0.05)
    else:
        raise DesktopError("The clipboard is busy.", "Try again in a moment.", reason="clipboard_busy")
    try:
        return fn(win32clipboard)
    finally:
        win32clipboard.CloseClipboard()


def _saved_clipboard() -> str | None:
    """The clipboard's text ("" when empty), or None when it holds more than text (it can't be put back)."""

    def read(cb: Any) -> str | None:
        formats, fmt = set(), cb.EnumClipboardFormats(0)
        while fmt:
            formats.add(fmt)
            fmt = cb.EnumClipboardFormats(fmt)
        if not formats <= _TEXT_FORMATS:
            return None
        return cb.GetClipboardData(CF_UNICODETEXT) if CF_UNICODETEXT in formats else ""

    return _clipboard(read)


def _set_clipboard(text: str) -> None:
    def write(cb: Any) -> None:
        cb.EmptyClipboard()
        if text:
            cb.SetClipboardData(CF_UNICODETEXT, text)

    _clipboard(write)


# ---- COM ----------------------------------------------------------------------------------------


def _com_thread() -> None:
    import pythoncom

    pythoncom.CoInitialize()


def _word(create: bool) -> Any:
    import win32com.client

    try:
        return win32com.client.GetActiveObject("Word.Application")
    except Exception:  # noqa: BLE001 - not running
        if not create:
            raise
    try:
        return win32com.client.Dispatch("Word.Application")
    except Exception as exc:  # noqa: BLE001
        raise DesktopError("Word isn't available on this computer.", "Ask for the text instead.", reason="word_unavailable") from exc


class _Uia:
    """UI Automation through comtypes, made on the desktop thread."""

    def __init__(self) -> None:
        import comtypes.client

        try:
            from comtypes.gen import UIAutomationClient as client
        except ImportError:
            comtypes.client.GetModule("UIAutomationCore.dll")
            from comtypes.gen import UIAutomationClient as client
        self.api = client
        self.automation = comtypes.client.CreateObject(client.CUIAutomation, interface=client.IUIAutomation)

    def focused(self) -> Any:
        return self.automation.GetFocusedElement()

    def pattern(self, element: Any, pattern_id: int, interface: Any) -> Any:
        try:
            found = element.GetCurrentPattern(pattern_id)
        except Exception:  # noqa: BLE001
            return None
        return found.QueryInterface(interface) if found else None

    def value(self, element: Any) -> Any:
        return self.pattern(element, self.api.UIA_ValuePatternId, self.api.IUIAutomationValuePattern)

    def selection(self, element: Any, limit: int) -> str | None:
        text = self.pattern(element, self.api.UIA_TextPatternId, self.api.IUIAutomationTextPattern)
        if text is None:
            return None
        ranges = text.GetSelection()
        return "".join(ranges.GetElement(i).GetText(limit) for i in range(ranges.Length))[:limit]

    def find(self, root: Any, names: tuple[str, ...]) -> Any:
        for name in names:
            condition = self.automation.CreatePropertyCondition(self.api.UIA_NamePropertyId, name)
            try:
                found = root.FindFirst(self.api.TreeScope_Descendants, condition)
            except Exception:  # noqa: BLE001 - a live page changed while being read (ADR-012 §9.2)
                continue
            if found:
                return found
        return None

    def same(self, a: Any, b: Any) -> bool:
        try:
            return bool(self.automation.CompareElements(a, b))
        except Exception:  # noqa: BLE001
            return False


def _default_browser() -> str | None:
    """The default browser's executable, lower case; None if it isn't one Swift knows."""
    import winreg  # Windows only, like user32
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, URL_CHOICE_KEY) as key:
            prog_id = str(winreg.QueryValueEx(key, "ProgId")[0])
    except OSError:
        return None
    return browser_of(prog_id)


def browser_of(prog_id: str) -> str | None:
    """A ProgId's browser executable (Firefox's ends in a per-install hash), else None."""
    return next((exe for prefix, exe in DEFAULT_BROWSER_PROGIDS.items() if prog_id.startswith(prefix)), None)


class _GmailScreen:
    """Gmail's compose window as Win32 and UI Automation see it (``gmail_fill.ComposeScreen``).

    Titles are read only for the never-read list; nothing read here is logged.
    """

    def __init__(self, uia: _Uia, never_read: NeverRead) -> None:
        self.uia, self.never_read = uia, never_read

    def front(self) -> int:
        return _foreground()

    def front_label(self, hwnd: int) -> str:
        """The app in front, by a name Swift knows, else "other": never a title."""
        exe = _process(hwnd)[2].lower() if hwnd else ""
        return APP_NAMES.get(exe, "other") if exe else "none"

    def is_browser(self, hwnd: int) -> bool:
        return bool(hwnd) and _process(hwnd)[2].lower() in BROWSERS

    def private(self, hwnd: int) -> bool:
        return self.never_read.blocks(_process(hwnd)[2], _title(hwnd))

    def browser_windows(self) -> list[int]:
        """Visible top-level windows of the default browser (any browser if unknown), top of the z-order first.

        Swift opened the compose URL there, so a compose window behind is one of them (CAMP1-01: 13 Chrome
        windows were read on every poll while Gmail opened in Edge's one)."""
        found: list[int] = []
        default = _default_browser()

        @WNDENUMPROC
        def visit(hwnd: int, _: int) -> bool:
            if (user32.IsWindowVisible(hwnd) and not user32.GetWindow(hwnd, GW_OWNER) and self.is_browser(hwnd)
                    and default in (None, _process(hwnd)[2].lower())):
                found.append(int(hwnd))
            return True

        user32.EnumWindows(visit, 0)
        return found

    def fields(self, hwnd: int) -> dict[str, Any]:
        try:
            root = self.uia.automation.ElementFromHandle(hwnd)
        except Exception:  # noqa: BLE001 - the window closed while being read
            return {}
        # Subject first: every compose has one, and each search walks the whole window. Five searches in each
        # window without Gmail made one poll outlast the wait (CAMP1-01: 13 Chrome windows, the front read once).
        subject = self.uia.find(root, GMAIL_FIELDS["subject"])
        if not subject:
            return {}
        found = {key: self.uia.find(root, names) for key, names in GMAIL_FIELDS.items() if key != "subject"}
        return {"subject": subject} | {key: element for key, element in found.items() if element}

    def open_to(self, hwnd: int) -> bool:
        """Put the keyboard on Gmail's collapsed To row, which opens the To box; False if there is none."""
        try:
            node = self.uia.find(self.uia.automation.ElementFromHandle(hwnd), GMAIL_TO_ROW)
            walker = self.uia.automation.RawViewWalker
            for _ in range(GMAIL_TO_ROW_DEPTH):
                if node is None:
                    return False
                if node.CurrentIsKeyboardFocusable:
                    node.SetFocus()
                    return True
                node = walker.GetParentElement(node)
        except Exception:  # noqa: BLE001 - the page changed while being read: the next poll asks again
            return False
        return False

    def subject_in_use(self, fields: dict[str, Any]) -> bool:
        """A compose window Swift opened has an empty subject; a reply or the owner's own draft doesn't."""
        return bool((self.value(fields["subject"]) or "").strip())

    def bring_forward(self, hwnd: int) -> bool:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
        if user32.SetForegroundWindow(hwnd) and _foreground() == hwnd:
            return True
        # Windows lets a background process bring a window forward only through the input of the app in front.
        mine = kernel32.GetCurrentThreadId()
        theirs = user32.GetWindowThreadProcessId(_foreground(), None)
        attached = bool(theirs) and theirs != mine and bool(user32.AttachThreadInput(mine, theirs, True))
        try:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(mine, theirs, False)
        return _foreground() == hwnd

    def settable(self, element: Any) -> bool:
        value = self.uia.value(element)
        return value is not None and not value.CurrentIsReadOnly

    def set_value(self, element: Any, text: str) -> None:
        self.uia.value(element).SetValue(text)

    def value(self, element: Any) -> str | None:
        value = self.uia.value(element)
        try:
            return None if value is None else str(value.CurrentValue)
        except Exception:  # noqa: BLE001 - the page changed while being read
            return None

    def set_focus(self, element: Any) -> None:
        with contextlib.suppress(Exception):  # has_focus decides: a refusal is a field that didn't take it
            element.SetFocus()

    def _inside(self, node: Any, element: Any) -> bool:
        walker = self.uia.automation.RawViewWalker
        for _ in range(6):
            if node is None:
                return False
            if self.uia.same(node, element):
                return True
            node = walker.GetParentElement(node)
        return False

    def has_focus(self, element: Any) -> bool:
        """Whether the keyboard is in ``element`` (or inside it): a paste goes wherever it is."""
        try:
            return self._inside(self.uia.focused(), element)
        except Exception:  # noqa: BLE001 - the page changed while being read
            return False

    def focus_place(self, fields: dict[str, Any], hwnd: int) -> str:
        for key in gmail_fill.FIELDS:
            if key in fields and self.has_focus(fields[key]):
                return key
        if _foreground() != hwnd:
            return "other_window"
        try:
            return "page" if self.uia.focused() is not None else "none"
        except Exception:  # noqa: BLE001
            return "none"

    def _click_point(self, element: Any, hwnd: int) -> tuple[Any, str]:
        """Just inside the field's top left, where its first line starts, and what is there (``CLICK_SPOTS``)."""
        if _foreground() != hwnd:
            return None, "not_front"
        try:
            rect = element.CurrentBoundingRectangle
            width, height = rect.right - rect.left, rect.bottom - rect.top
            if width <= 0 or height <= 0:
                return None, "no_size"
            point = wintypes.POINT(rect.left + min(24, width // 4), rect.top + min(16, height // 4))
            under = self.uia.automation.ElementFromPoint(point)
            if self._inside(under, element):
                return point, "field"
            return point, CONTROL_TYPES.get(under.CurrentControlType, "other") if under else "other"
        except Exception:  # noqa: BLE001 - the page changed while being read
            return None, "unreadable"

    def click_spot(self, element: Any, hwnd: int) -> str:
        return self._click_point(element, hwnd)[1]

    def click(self, element: Any, hwnd: int) -> bool:
        """Click there; only if the compose window is in front and that point is this field, not a window or
        popup over it. The mouse goes back."""
        point, spot = self._click_point(element, hwnd)
        if spot != "field":
            return False
        saved = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(saved))
        desk = tuple(user32.GetSystemMetrics(m) for m in
                     (SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN))
        _send(_click_inputs(point.x, point.y, (saved.x, saved.y), desk))  # one batch: Windows keeps its order
        return True

    def paste(self, text: str) -> None:
        saved = _saved_clipboard()
        if saved is None:
            _type(text)
            return
        _set_clipboard(text.replace("\n", "\r\n"))
        _chord(VK_CONTROL, ord("V"))
        time.sleep(PASTE_SETTLE_S)
        _set_clipboard(saved)


# ---- writers ------------------------------------------------------------------------------------


class _Writer:
    route: Route
    app: str
    card_shows_all = False  # a terminal's card (or VS Code's): every character it types was on it

    def __init__(self, desktop: WindowsDesktop) -> None:
        self.desktop = desktop
        self.chunks = self.chars = 0

    async def write(self, text: str, last: bool) -> None:
        if self.card_shows_all and hidden_controls(text):
            raise DesktopError(HIDDEN_CONTROLS, "", reason="terminal_control_character")
        await self.desktop._run(self._write, text, last)
        self.chunks += 1
        self.chars += len(text)

    async def changed(self) -> str | None:
        return await self.desktop._run(self._changed)

    async def finish(self) -> WriteReceipt:
        target = await self.desktop._run(self._finish)
        return WriteReceipt(self.app, self.route, self.chunks, self.chars, target)

    def live(self) -> WriteReceipt:
        return WriteReceipt(self.app, self.route, self.chunks, self.chars, self._live_target())

    def _write(self, text: str, last: bool) -> None: ...
    def _changed(self) -> str | None: ...
    def _finish(self) -> Any: ...
    def _live_target(self) -> Any: ...


class _WordWriter(_Writer):
    route: Route = "object_model"
    app = "Word"

    def __init__(self, desktop: WindowsDesktop, mode: Mode, new_document: bool) -> None:
        super().__init__(desktop)
        word = _word(create=True)
        word.Visible = True
        doc = word.Documents.Add() if new_document or word.Documents.Count == 0 else word.ActiveDocument
        doc.Activate()
        self.word, self.doc, self.name = word, doc, doc.FullName
        selection = word.Selection
        if selection.Start != selection.End and mode == "insert":
            selection.Collapse(0)  # wdCollapseEnd: after the selection, not over it
        elif selection.Start != selection.End:
            selection.Delete()
        try:  # everything Swift writes is one step of Word's own undo
            word.UndoRecord.StartCustomRecord("Swift")
            self.recording = True
        except Exception:  # noqa: BLE001 - older Word: undo step by step
            self.recording = False
        self.steps = 0
        self.expected = selection.Start

    def _write(self, text: str, last: bool) -> None:
        selection = self.word.Selection
        for prefix, style in (("## ", -3), ("# ", -2)):  # wdStyleHeading2, wdStyleHeading1
            if text.startswith(prefix):
                selection.Style = self.doc.Styles(style)
                text = text[len(prefix):]
                self.steps += 1
                break
        if text:
            selection.TypeText(text)
            self.steps += 1
        if not last:
            selection.TypeParagraph()
            self.steps += 1
        self.expected = selection.Start

    def _changed(self) -> str | None:
        try:
            if self.word.ActiveDocument.FullName != self.name:
                return "another document is in front in Word"
            if self.word.Selection.Start != self.expected:
                return "the cursor moved in Word"
        except Exception:  # noqa: BLE001
            return "Word stopped answering"
        return None

    def _finish(self) -> Any:
        if self.recording:
            with contextlib.suppress(Exception):
                self.word.UndoRecord.EndCustomRecord()
        steps = 1 if self.recording else self.steps
        return ("word", self.name, self.doc.Content.End, steps)

    def _live_target(self) -> Any:
        return ("word", self.name, 0, 0)  # enough for ``show``; never for ``undo``


class _ValueWriter(_Writer):
    route: Route = "value"

    def __init__(self, desktop: WindowsDesktop, app: str, element: Any, value: Any) -> None:
        super().__init__(desktop)
        self.app, self.element, self.value, self.text = app, element, value, ""

    def _write(self, text: str, last: bool) -> None:
        self.text += text + ("" if last else "\n")
        self.value.SetValue(self.text)

    def _changed(self) -> str | None:
        uia = self.desktop._uia()
        if uia is None or not uia.same(self.element, uia.focused()):
            return f"the focus moved in {self.app}"
        if self.value.CurrentValue.replace("\r\n", "\n") != self.text:
            return "you started typing"
        return None

    def _finish(self) -> Any:
        return ("value", self.value, self.text)

    def _live_target(self) -> Any:
        return ("value", self.value, self.text)


class _KeyWriter(_Writer):
    """Paste (``clipboard`` not None: the owner's text to put back) or keystrokes, into the focused window."""

    def __init__(self, desktop: WindowsDesktop, app: str, hwnd: int, focus: int, clipboard: str | None,
                 collapse: bool, terminal: bool = False) -> None:
        super().__init__(desktop)
        self.app, self.hwnd, self.focus, self.clipboard, self.terminal = app, hwnd, focus, clipboard, terminal
        self.route = "keys" if clipboard is None else "paste"
        if collapse:  # insert after the selection, not over it
            _send([_key(VK_RIGHT), _key(VK_RIGHT, True)])

    def _write(self, text: str, last: bool) -> None:
        text += "" if last else "\n"
        if self.terminal:
            self._run_command(text)
            return
        if self.route == "keys":
            _type(text)
            return
        _set_clipboard(text.replace("\n", "\r\n"))
        _chord(VK_CONTROL, ord("V"))
        time.sleep(PASTE_SETTLE_S)

    def _run_command(self, text: str) -> None:
        """A terminal's approved card: type its one line, then, if the same window is still in front, press Enter."""
        if "\n" in text:  # each line would run; the card ran one command
            raise DesktopError("Swift runs one command at a time in a terminal.", "", reason="terminal_line_break")
        _type(text)
        if (why := self._changed()) is not None:
            raise DesktopError(unrun_message(self.app, why), "", reason="terminal_changed_before_enter")
        _send([_key(VK_RETURN), _key(VK_RETURN, True)])

    def _changed(self) -> str | None:
        if _foreground() != self.hwnd:
            return f"{self.app} isn't in front any more"
        tid, _, _ = _process(self.hwnd)
        if self.focus and _focus(tid) != self.focus:
            return f"the focus moved in {self.app}"
        return None

    def _finish(self) -> Any:
        if self.route == "paste":
            time.sleep(PASTE_SETTLE_S)
            try:
                _set_clipboard(self.clipboard or "")
            except DesktopError:
                logger.warning("couldn't put the clipboard back")
        return ("keys", self.hwnd)

    def _live_target(self) -> Any:
        return ("keys", self.hwnd)


# ---- the desktop ------------------------------------------------------------------------------


class WindowsDesktop:
    def __init__(self, never_read: NeverRead | None = None) -> None:
        self.never_read = never_read or NeverRead()
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="swift-desktop", initializer=_com_thread)
        self._uia_state: _Uia | None | bool = False  # False: not tried yet
        self._outlook: dict[str, Any] = {}
        self._ids = itertools.count(1)

    async def _run(self, fn: Any, *args: Any) -> Any:
        return await asyncio.get_running_loop().run_in_executor(self._pool, partial(fn, *args))

    def _uia(self) -> _Uia | None:
        if self._uia_state is False:
            try:
                self._uia_state = _Uia()
            except Exception as exc:  # noqa: BLE001 - comtypes missing or UIA unavailable
                logger.info("UI Automation unavailable; using Win32 only", error=type(exc).__name__)
                self._uia_state = None
        return self._uia_state  # type: ignore[return-value]

    def uia_available(self) -> bool:
        return self._pool.submit(self._uia).result() is not None

    # ---- context ----

    async def context(self) -> DesktopContext:
        return await self._run(self._context)

    def _context(self) -> DesktopContext:
        hwnd = _foreground()
        if not hwnd:
            return DesktopContext()
        tid, pid, exe = _process(hwnd)
        if self.never_read.blocks(exe, _title(hwnd)):
            return DesktopContext(hwnd, exe, pid, private=True)
        control, password, selection = self._focused(exe.lower(), hwnd, _focus(tid) or hwnd)
        return DesktopContext(hwnd, exe, pid, control, password, 0 if password else selection)

    def _focused(self, exe: str, hwnd: int, focus: int) -> tuple[str, bool, int]:
        """(control type, password field, selection length) of the focused control."""
        if exe == "winword.exe":
            with contextlib.suppress(Exception):
                selection = _word(create=False).Selection
                return "document", False, max(0, selection.End - selection.Start)
        if exe == "explorer.exe":
            return "list item", False, len(self._explorer_selection(hwnd))
        uia = self._uia()
        if uia is not None:
            with contextlib.suppress(Exception):  # fall back to Win32
                element = uia.focused()
                password = bool(element.CurrentIsPassword)
                control = CONTROL_TYPES.get(element.CurrentControlType, "other")
                selected = 0 if password else len(uia.selection(element, MAX_SELECTION_READ) or "")
                return control, password, selected
        cls = _class(focus)
        password = cls == "Edit" and bool(user32.GetWindowLongW(focus, GWL_STYLE) & ES_PASSWORD)
        control = WINDOW_CLASSES.get(cls, "edit" if cls.startswith("RichEdit") else "unknown")
        selected = _edit_selection(focus) if control == "edit" and not password else 0
        return control, password, selected

    async def selection_text(self, limit: int = 4000) -> str | None:
        return await self._run(self._selection_text, limit)

    def _selection_text(self, limit: int) -> str | None:
        context = self._context()
        if not context.hwnd or context.private or context.password or not context.selection:
            return None
        exe = context.exe.lower()
        if exe == "winword.exe":
            return str(_word(create=False).Selection.Text)[:limit]
        uia = self._uia()
        if uia is not None:
            try:
                return uia.selection(uia.focused(), limit)
            except Exception:  # noqa: BLE001
                return None
        tid, _, _ = _process(context.hwnd)
        focus = _focus(tid)
        if focus and _class(focus) == "Edit":
            start, end = wintypes.DWORD(), wintypes.DWORD()
            user32.SendMessageW(focus, EM_GETSEL, ctypes.byref(start), ctypes.byref(end))
            return _edit_text(focus)[start.value:end.value][:limit]
        return None

    async def selected_files(self) -> list[str]:
        return await self._run(lambda: self._explorer_selection(_foreground()))

    def _explorer_selection(self, hwnd: int) -> list[str]:
        import win32com.client

        with contextlib.suppress(Exception):  # not a folder window, or Explorer busy
            for window in win32com.client.Dispatch("Shell.Application").Windows():
                if int(window.HWND) == hwnd:
                    items = window.Document.SelectedItems()
                    return [str(items.Item(i).Path) for i in range(items.Count)]
        return []

    # ---- writing ----

    async def writer(self, where: Where, mode: Mode, new_document: bool = False, terminal: bool = False) -> _Writer:
        writer = await self._run(self._writer, where, mode, new_document, terminal)
        writer.card_shows_all = terminal
        return writer

    def _writer(self, where: Where, mode: Mode, new_document: bool, terminal: bool) -> _Writer:
        if where == "word":
            return _WordWriter(self, mode, new_document)
        context = self._context()
        if not context.hwnd:
            raise DesktopError("No app is in front to write in.", "Click where the text should go, then ask again.", reason="no_app_in_front")
        exe = context.exe.lower()
        if context.private or context.password or (exe in TERMINALS and not terminal):
            raise DesktopError(f"Swift doesn't write in {context.app} there.", "", reason="not_writable_there")
        if exe in TERMINALS:  # approved on its own card: keystrokes, exactly the line it showed, then Enter; no paste
            tid, _, _ = _process(context.hwnd)
            return _KeyWriter(self, context.app, context.hwnd, _focus(tid), None, False, terminal=True)
        if exe == "winword.exe":
            return _WordWriter(self, mode, False)
        uia = self._uia()
        if uia is not None and not (mode == "replace" and context.selection):
            with contextlib.suppress(Exception):  # next rung
                element = uia.focused()
                value = uia.value(element)
                if value is not None and not value.CurrentIsReadOnly and not str(value.CurrentValue).strip():
                    return _ValueWriter(self, context.app, element, value)
        tid, _, _ = _process(context.hwnd)
        saved = _saved_clipboard()
        collapse = mode == "insert" and context.selection > 0
        return _KeyWriter(self, context.app, context.hwnd, _focus(tid), saved, collapse)

    async def owner_input(self) -> tuple[int, tuple[int, int]]:
        info = LASTINPUTINFO(cbSize=ctypes.sizeof(LASTINPUTINFO))
        user32.GetLastInputInfo(ctypes.byref(info))
        point = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(point))
        return int(info.dwTime), (point.x, point.y)

    async def undo(self, receipt: WriteReceipt) -> str:
        return await self._run(self._undo, receipt)

    def _undo(self, receipt: WriteReceipt) -> str:
        kind = receipt.target[0]
        if kind == "word":
            _, name, end, steps = receipt.target
            word = _word(create=False)
            doc = next((d for d in word.Documents if d.FullName == name), None)
            if doc is None:
                raise DesktopError("That Word document isn't open any more.", "", reason="document_closed")
            if doc.Content.End != end:
                raise DesktopError("The document has changed since Swift wrote in it.", "Use Ctrl+Z in Word instead.", reason="document_changed")
            doc.Undo(steps)
            return "Undid what I wrote in Word."
        if kind == "value":
            _, value, text = receipt.target
            if value.CurrentValue.replace("\r\n", "\n") != text:
                raise DesktopError(f"The text in {receipt.app} has changed since.", f"Use Ctrl+Z in {receipt.app}.", reason="text_changed")
            value.SetValue("")
            return f"Removed what I wrote in {receipt.app}."
        _, hwnd = receipt.target
        if _foreground() != hwnd:
            raise DesktopError(f"{receipt.app} isn't in front.", f"Click in {receipt.app} and say “undo that” again.", reason="app_not_in_front")
        _chord(VK_CONTROL, ord("Z"), receipt.chunks)
        return f"Pressed Ctrl+Z in {receipt.app} {receipt.chunks} time{'s' if receipt.chunks != 1 else ''}."

    async def show(self, receipt: WriteReceipt) -> str:
        return await self._run(self._show, receipt)

    def _show(self, receipt: WriteReceipt) -> str:
        kind = receipt.target[0]
        if kind == "word":
            try:
                word = _word(create=False)
            except Exception as exc:  # noqa: BLE001 - Word was closed
                raise DesktopError("Word isn't open any more.", "", reason="word_closed") from exc
            doc = next((d for d in word.Documents if d.FullName == receipt.target[1]), None)
            if doc is None:
                raise DesktopError("That Word document isn't open any more.", "", reason="document_closed")
            word.Visible = True
            doc.Activate()
            word.Activate()
            try:
                hwnd = int(word.ActiveWindow.Hwnd)  # Word 2013 and later
            except Exception:  # noqa: BLE001 - word.Activate() already brought it up
                hwnd = 0
        elif kind == "keys":
            hwnd = receipt.target[1]
        else:
            raise DesktopError(f"Swift can't bring {receipt.app} to the front.", f"Switch to {receipt.app} yourself.", reason="cant_bring_forward")
        if hwnd:
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
        return f"Here it is in {receipt.app}."

    async def open_path(self, path: str) -> None:
        await asyncio.to_thread(os.startfile, path)  # type: ignore[attr-defined]  # Windows only

    # ---- email, filled in for the owner to send ----

    async def fill_in_email(self, app: str, to: list[str], subject: str, body: str) -> str:
        if app == "outlook":
            return await self._run(self._outlook_draft, to, subject, body)
        if await self._run(self._uia) is None:
            raise DesktopError("Filling in Gmail needs UI Automation, which isn't installed yet.",
                               "Run `uv sync`, then restart Swift; or use Outlook.", code="gmail_no_uia")
        await asyncio.to_thread(os.startfile, GMAIL_COMPOSE_URL)  # type: ignore[attr-defined]
        started = time.monotonic()
        waiting: gmail_fill.Waiting | None = None
        opened: set[int] = set()  # To rows this fill opened: each once (gmail_fill.find_compose)
        behind: list[int] = []  # windows behind not read yet this round (gmail_fill.find_compose)
        polls = 0
        while time.monotonic() - started < GMAIL_WAIT_S:
            await asyncio.sleep(0.5)
            polls += 1
            found = await self._run(self._fill_gmail, to, subject, body, opened, behind)
            if isinstance(found, str):
                return found
            waiting = found
        raise gmail_fill.gave_up(waiting, time.monotonic() - started, polls)

    def _fill_gmail(self, to: list[str], subject: str, body: str, opened: set[int],
                    behind: list[int]) -> str | gmail_fill.Waiting:
        """Fill the compose window once its fields exist; ``Waiting`` (why not yet) while they don't."""
        uia = self._uia()
        assert uia is not None
        screen = _GmailScreen(uia, self.never_read)
        found = gmail_fill.find_compose(screen, opened, behind=behind)
        if isinstance(found, gmail_fill.Waiting):
            return found
        gmail_fill.fill(screen, *found, to, subject, body)
        return f"gmail-compose-{next(self._ids)}"

    def _outlook_draft(self, to: list[str], subject: str, body: str) -> str:
        import win32com.client

        try:
            outlook = win32com.client.Dispatch("Outlook.Application")
            mail = outlook.CreateItem(0)  # olMailItem
        except Exception as exc:  # noqa: BLE001
            raise DesktopError("Classic Outlook isn't available.", "Use Gmail instead, or start Outlook first.", reason="outlook_unavailable") from exc
        mail.To = "; ".join(to)
        mail.Subject = subject
        mail.Body = body
        mail.Display(False)  # shown, not sent: the owner presses Send
        receipt = f"outlook-draft-{next(self._ids)}"
        self._outlook[receipt] = mail
        return receipt


def describe() -> dict[str, Any]:
    """For the owner-run check: what this machine offers. Reads the app in front, prints no text."""
    desktop = WindowsDesktop()
    context = desktop._pool.submit(desktop._context).result()
    return {"uia": desktop.uia_available(), **context.as_dict(), "app": app_name(context.exe)}


if __name__ == "__main__":
    print(describe())
