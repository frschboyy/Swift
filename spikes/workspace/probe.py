"""Workspace-context spike (stage 0 of docs/explorations/2026-11-29-workspace-aware-cards.md, §5 and §12).

Detection only: reads, classifies and logs. Changes nothing in Swift.

    PYTHONPATH=src <venv>/python spikes/workspace/probe.py            # poll every 2 s until Ctrl+C
    PYTHONPATH=src <venv>/python spikes/workspace/probe.py --for 60   # stop after 60 s
    PYTHONPATH=src <venv>/python spikes/workspace/probe.py --cost 50  # time 50 polls, print the cost, exit

Privacy (§5.2): reads only window handles and rectangles, monitor rectangles and work areas, the chosen window's class
name (only compared with Progman/WorkerW), seconds since the last input, which process ids have an active Core Audio
session, the call detector and SHQueryUserNotificationState. Never titles, content, URLs, screenshots, UI Automation,
media titles or keystrokes. Process names are compared in memory (the call apps list, the audio name match) and never
printed or logged. Every line is content-free.
"""

# ruff: noqa: RUF012  (comtypes reads _methods_ as a class-level list)
from __future__ import annotations

import argparse
import ctypes
import sys
import time
from ctypes import wintypes as wt
from pathlib import Path

# The rules and readers moved to Swift (stage 2); the spike keeps its log and timings.
from swift.workspace import (  # noqa: F401  (re-exported: tests/unit/test_workspace_probe.py reads them here)
    ENTER_S, FREE, FREE_S, IMMERSIVE, LEAVE_IMMERSIVE_S, NEAR_FRACTION, NEAR_IDLE_S, POLL_S, QUNS_APP, QUNS_BUSY,
    QUNS_D3D, QUNS_PRESENTATION, RECT, SHARING, WORKING, WORKING_S, Audio, Hysteresis, MONITORINFO, Reading, Windows,
    audio_match, busy, classify, covers, fullscreen, leading_run, monitor_idle, overlap, presenting,
)


def main() -> None:
    import psutil

    from swift import calls, presence

    ap = argparse.ArgumentParser()
    ap.add_argument("--for", dest="seconds", type=float, default=0, help="stop after this many seconds")
    ap.add_argument("--cost", type=int, default=0, help="time this many polls, print the cost, exit")
    ap.add_argument("--log", type=Path, default=Path(__file__).parent / "results" / "readings.log")
    args = ap.parse_args()

    # Physical pixels on every monitor, like the Tauri overlay; otherwise mixed-DPI rectangles are scaled.
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    win, idle_probe = Windows(), presence.WindowsProbe()
    t = time.perf_counter()
    audio = Audio()
    print(f"# audio setup {1000 * (time.perf_counter() - t):.1f} ms, {len(audio._managers)} output device(s)")
    holds: dict[int, Hysteresis] = {}

    def poll() -> tuple[list[tuple[int, Reading, str, str]], dict[str, float]]:
        t0 = time.perf_counter()
        mons = win.monitors()
        fg, front = win.front_windows(mons)
        idle = idle_probe.idle_s()
        quns = ctypes.c_int()
        ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(quns))
        t1 = time.perf_counter()
        # The process list and the call detector: what calls.WindowsProbe.in_call already costs Swift every 2 s.
        listed = list(psutil.process_iter(["name", "exe", "ppid"]))  # exe: None where access is denied
        procs = {p.pid: ((p.info["name"] or "").lower(), p.info["ppid"] or 0) for p in listed}
        paths = [p.info["exe"] for p in listed if p.info["exe"]]
        call = calls.mic_call(calls.WindowsProbe._mic_open(), {n for n, _ in procs.values()}, paths)
        t2 = time.perf_counter()
        active = audio.active_pids()  # read every poll here to answer §5.3; Swift would gate it (§5.2 Cost)
        out = []
        fg_mon = win.u.MonitorFromWindow(fg, 2) if fg else None
        for n, mon in enumerate(mons, 1):
            mi, h = win.info(mon), front.get(mon)
            m = mi.rcMonitor
            desk = bool(h) and win.desktop(h)
            window = bool(h) and not desk
            # The front app's largest window on this monitor stands for it (an ad strip may sit above a game).
            run = win.app_windows(h, mon, fg or 0) if window else []
            best = max(run, key=lambda w: overlap(win.rect(w), m)) if run else h
            r = win.rect(best) if best else RECT()
            match = audio_match(win.app_pid(h), active, procs) if window else "-"
            zoomed = window and bool(win.u.IsZoomed(wt.HWND(best)))
            caption = window and win.u.GetWindowLongPtrW(wt.HWND(best), -16) & 0xC00000 == 0xC00000  # WS_CAPTION
            # Geometry and window roles only, to explain a wrong reading. gap: the measured window's distance inside
            # each monitor edge, in pixels. pick: the front window's kind. fg: where the foreground window went.
            fg_note = ("none" if not fg else "front" if fg == h else f"skip:{win.skip(fg, fg) or 'other'}"
                       if win.u.MonitorFromWindow(fg, 2) == mon else "elsewhere")
            geo = (f"zoomed={zoomed:d} caption={caption:d} "
                   f"gap={r.left - m.left},{r.top - m.top},{m.right - r.right},{m.bottom - r.bottom} "
                   f"pick={win.kind(h)} fg={fg_note} run={len(run)} best={run.index(best) if run else 0}"
                   ) if window else f"fg={fg_note}"
            out.append((n, Reading(
                idle_s=monitor_idle(idle, fg_mon is None or mon == fg_mon),
                fullscreen=window and fullscreen(covers(r, m), zoomed, caption),
                near_full=window and overlap(r, mi.rcWork) >= NEAR_FRACTION,
                audio=match in ("pid", "tree"),
                desktop=desk,
                d3d=quns.value == QUNS_D3D and mon == fg_mon,
                busy=busy(quns.value) and mon == fg_mon,
                call=call,
                presenting=presenting(quns.value),
            ), match, geo))
        t3 = time.perf_counter()
        return out, {"win_ms": 1000 * (t1 - t0), "call_ms": 1000 * (t2 - t1), "audio_ms": 1000 * (t3 - t2),
                     "quns": quns.value}

    t = time.perf_counter()
    poll()
    print(f"# first poll {1000 * (time.perf_counter() - t):.0f} ms (psutil's first process list is slow)")

    if args.cost:
        costs = [poll()[1] for _ in range(args.cost)]
        for k in ("win_ms", "call_ms", "audio_ms"):
            v = sorted(c[k] for c in costs)
            print(f"{k}: median {v[len(v) // 2]:.1f}, p90 {v[int(len(v) * 0.9)]:.1f}, max {v[-1]:.1f}  (n={len(v)})")
        return

    args.log.parent.mkdir(parents=True, exist_ok=True)
    end = time.monotonic() + args.seconds if args.seconds else None
    with args.log.open("a", encoding="utf-8") as log:
        def emit(line: str) -> None:
            line = time.strftime("%Y-%m-%d %H:%M:%S ") + line
            print(line, flush=True)
            log.write(line + "\n")
            log.flush()

        emit("# start")
        while end is None or time.monotonic() < end:
            started = time.monotonic()
            readings, cost = poll()
            now = time.monotonic()
            for n, r, match, geo in readings:
                raw, reasons = classify(r)
                hold = holds.setdefault(n, Hysteresis())
                changed = hold.step(raw, now)
                flags = ",".join(f for f in ("fullscreen", "near_full", "audio", "desktop", "d3d", "busy", "call",
                                                  "presenting")
                                 if getattr(r, f)) or "-"
                emit(f"mon={n} ctx={hold.current or '-'} raw={raw or '-'} reasons={','.join(reasons)} "
                     f"idle={'other' if r.idle_s == float('inf') else f'{r.idle_s:.0f}s'} flags={flags} audio_match={match} quns={cost['quns']} "
                     f"{geo} win_ms={cost['win_ms']:.1f} call_ms={cost['call_ms']:.1f} audio_ms={cost['audio_ms']:.1f}")
                if changed:
                    emit(f"CHANGE mon={n} context={hold.current} reasons={','.join(reasons)}")
            time.sleep(max(0.0, POLL_S - (time.monotonic() - started)))


if __name__ == "__main__":
    if sys.platform != "win32":
        sys.exit("Windows only")
    try:
        main()
    except KeyboardInterrupt:
        pass
