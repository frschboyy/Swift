# Workspace-context spike (stage 0 of workspace-aware cards)

**Stage 0 closed on 2026-11-30 by Francis**, after three owner runs (2026-11-29 14:35 and 15:30, 2026-11-30 04:12).

Proven on his PC:
- **Free, Working and Immersive** read right within 10 s: a browser film maximised (`near_full,audio,no_input_20s`)
  and full screen (`fullscreen`), typing and maximised Word (`typing`), Win+D (`desktop`), 2 min idle (`no_input_2m`).
- **Nothing reads Sharing** without a call or presentation mode. BUSY and APP mean a full-screen app (findings 1, 2).
- **A browser's sound** is an active session of its audio-service child process: matching needs the process tree.
- **A full-screen Store game** reads Immersive once the front app's largest window is measured: its front window was
  a smaller window of the same app on top (`run=4 best=3`).
- **Each monitor reads separately.**
- **Cost:** about 6 ms a poll for the workspace part (windows 0.6 ms, audio 5 ms).

Moved to stage 2:
- Owner checks for a browser film on monitor 2, full screen and maximised, while Francis types on monitor 1. Neither
  was captured.
- Findings 1-6 below: split BUSY/D3D/APP from presenting in `calls.py`, the full-screen rule for `win.rs`, any input
  vs keyboard, active vs audible sound, cost, and per-monitor input.

Design: [`docs/explorations/2026-11-29-workspace-aware-cards.md`](../../docs/explorations/2026-11-29-workspace-aware-cards.md) §5 and §12.
Probe: [`probe.py`](probe.py). It only reads and logs; nothing in Swift changes. Rules test:
[`tests/unit/test_workspace_probe.py`](../../tests/unit/test_workspace_probe.py) (17 tests, from the readings below and Francis's runs).

## How to run it

From the repo (or a worktree), in PowerShell:

```powershell
$env:PYTHONPATH="src"; C:\Users\frchi\Documents\Swift\.venv\Scripts\python.exe spikes\workspace\probe.py
```

It polls every 2 s until Ctrl+C (`--for 600` stops after 10 min; `--cost 100` times 100 polls and exits). Each poll
prints one line per monitor and appends it to `spikes/workspace/results/readings.log` (git-ignored):

```
2026-11-29 15:09:21 mon=1 ctx=immersive raw=immersive reasons=fullscreen idle=151s flags=fullscreen,near_full,audio,busy audio_match=tree quns=2 zoomed=1 caption=0 gap=0,0,0,0 win_ms=0.5 call_ms=36.3 audio_ms=8.8
2026-11-29 15:09:21 CHANGE mon=1 context=immersive reasons=fullscreen
```

- `ctx` is the context after hysteresis (5 s to take effect, 10 s for Immersive to end); `raw` is this poll's reading.
- `reasons`: `fullscreen`, `d3d`, `busy`+`near_full` (until CAMP2-04, 2026-12-06: BUSY goes stale, so it's no longer read), `near_full`+`audio`+`no_input_20s`, `desktop`, `typing`, `no_input_2m`, `call`,
  `presenting`, or `between` (60 s to 2 min without input: the context stays as it is).
- `audio_match`: how the monitor's front window relates to an active audio session: `pid` (its own process), `tree`
  (a child of it), `name` (another process with the same exe name, not counted) or `-`.
- `quns`: `SHQueryUserNotificationState` (2 BUSY, 3 D3D full screen, 4 presentation mode, 5 normal).
- `zoomed`, `caption`, `gap`: the measured window's geometry, to explain a wrong reading. `gap` is its distance inside
  the monitor's left, top, right and bottom edges in pixels (0 or negative on every side = covers the monitor).
- `pick`: the kind of the monitor's front window: `frame` (a Store app's frame), `core` (a Store app's own window) or
  `app`. The class name is compared in memory; only this word is logged. `fg`: where the foreground window went
  (`front`, `skip:<why>` if it was passed over on this monitor, `elsewhere`, `none`). `run`: how many windows of the
  front app sit on top of this monitor before another app's; `best`: which of them was measured (the largest).
- The first poll takes 10-15 s (psutil's first process list); it's done before the log starts.

Content-free: no titles, names, paths or content are read into the log. Process names are compared in memory only.

## What it reuses

- Idle time: `swift.presence.WindowsProbe.idle_s`.
- Calls: `swift.calls.mic_call` and `WindowsProbe._mic_open`, on the same process list.
- Full screen: `win.rs` `foreground_fullscreen`'s rectangle test (window rect covers the monitor rect, desktop
  excluded), in ctypes, **less a maximised window with a title bar** (finding 2).
- Audio: Core Audio `IMMDeviceEnumerator` → every active output device → `IAudioSessionManager2` → each session's
  `GetState` and `GetProcessId` only, through `comtypes` (declared in the probe; no new dependency, no pycaw).

Each monitor's front window is the foreground window on its own monitor; on other monitors it's the highest visible,
uncloaked, non-tool, non-topmost window in z-order (so a film on monitor 2 is still seen while Francis works on
monitor 1). The desktop (`Progman`/`WorkerW`) sits last in z-order, so an empty monitor reads `desktop`.

## Measured on this PC (2026-11-29, idle)

One monitor, 1920×1080 at 150 %, **work area = whole monitor** (the taskbar is auto-hidden), 3 active output devices.
I watched no film and played no game; the front window was the app this session runs in (Chromium-based).

| Question (§5.3) | Answer | Proven? |
|---|---|---|
| Does a Chromium window's sound show as an active session of the window's process? | **No: only through the tree.** The session's process is the window process's direct child (same exe, the audio service utility process). `pid` match: no. `tree` match (depth 1): yes | **Proven** here, and in Francis's run: the maximised browser film read `audio_match=tree` (14:39:26), and no reading in 733 polls matched by `pid` |
| Does a DRM player's full screen count as full screen? | Netflix in Francis's run read like the other full-screen films: `near_full`, BUSY, `audio_match=tree` (so it was in a Chromium browser), never `fullscreen` because of finding 2. With the fix, it reads Immersive (`busy,near_full`). The Netflix Store app's window belongs to `ApplicationFrameHost.exe`, so *windowed* its audio would read `-` | Rule fixed and tested on the recorded readings; **re-run needed** to see `fullscreen` |
| Poll cost, without the audio read | Windows, idle and notification state: **median 0.6 ms**, p90 0.8, max 2.3 (n=100). Process list + call detector: median 87 ms, p90 118, max 215; Swift's `calls.WindowsProbe.in_call` already pays this every 2 s, so it isn't new | Measured |
| Poll cost, the audio read | **median 4.9 ms**, p90 6.7, max 20.6 (n=100), including the tree match; 200-280 ms once at start to open the devices | Measured |

## Francis's run (2026-11-29, 14:35-15:00, one monitor, 733 polls)

| Step | Read | Right? |
|---|---|---|
| Film maximised in a browser | `immersive` at 14:39:32 (`near_full,audio,no_input_20s`, `audio_match=tree`) | Yes |
| Film full screen, Netflix, a game (14:41:34, 14:46:31, 14:54:48, 2-5 min each) | `sharing`, `presenting`: `flags=near_full,audio,presenting quns=2`. `fullscreen` was never set | **No**, fixed below |
| Typing, Word maximised | `working`, `typing` (quns 5) | Yes |
| Win+D | `free`, `desktop` at 14:53:32 | Yes |
| 2 min idle; second monitor | Not observed | Re-run |

All three full-screen periods read `audio_match=tree`, so each was a Chromium window (the "game" was probably in a
browser too; a native game would read `pid` or `-`). BUSY also blinked for one poll while typing (14:38:42,
`flags=audio`, no near-full window), so BUSY alone isn't a reliable signal.

**Why `fullscreen` was false: `IsZoomed`.** Chromium enters full screen by clearing only `WS_CAPTION` and
`WS_THICKFRAME` and moving the window to the monitor rectangle; it keeps `WS_MAXIMIZE`
(`ui/views/win/fullscreen_handler.cc`, `ProcessFullscreen`). A film made full screen from a maximised window
therefore covers the monitor *and* is maximised, and the probe's "not maximised" check (finding 2) rejected it. Then
BUSY with "no full-screen window to explain it" became `presenting`. Proven on this PC for a Chromium window: the
front window read `zoomed=1 caption=0 gap=0,0,0,0` (15:09:21), so the rectangle and the monitor rectangle were right
and `IsZoomed` alone made it fail. For Francis's three windows it's the same signature (Chromium, `near_full`,
BUSY), but the old log didn't record `zoomed`; the new `zoomed`/`caption`/`gap` fields confirm it in the re-run.

**Fix (in the probe):** full screen = covers the monitor, unless it's maximised *with* a title bar (maximised Word
keeps `WS_CAPTION`; Chromium's full screen drops it). BUSY with a near-full front window on its monitor is Immersive
(`busy,near_full`). Sharing comes only from presentation mode (quns 4) or a call. D3D stays Immersive. Tested on the
recorded readings in `test_workspace_probe.py`.

## Francis's re-run (2026-11-29, 15:30-15:43, two monitors)

| Step | Read | Right? |
|---|---|---|
| Film in the browser, full screen | `immersive`, `fullscreen` at 15:32:16 (`zoomed=0 caption=0 gap=0,0,0,0`, `audio_match=tree`) | Yes |
| Anything reading Sharing | Nothing did (no `raw=sharing` after 15:30:13) | Yes |
| 2 min idle | `free`, `no_input_2m` at 15:37:04 | Yes |
| Monitor 2 | Read separately: `free`, `desktop` (258 polls) | Yes, but **no film was shown there**: step 4 is still open |
| Sudoku (Store game) full screen, 15:30:34-15:31:28 | `working`, `typing` throughout: `flags=busy` / `audio,busy`, `audio_match=pid`, `quns=2` (once `quns=7`, QUNS_APP), `zoomed=0 caption=0 gap=0,976,0,0`, idle 0-1 s | **No** |

**Why Sudoku missed: the probe measured the wrong window.** `gap=0,976,0,0` is a 1920×104 strip along the bottom of
the monitor, not the screen, while Windows itself said a full-screen app was in front (BUSY, then APP). The rule
order wasn't the problem: `fullscreen` comes before `typing` in `classify`, so a measured full-screen window reads
Immersive even with constant input (now tested). What the strip is is **unproven**. The evidence points to the game's
ad banner: the package (`ReflectionIT.SudokuPhoneGame`, a UWP app) ships an ad SDK (Pubfinity) and WebView2, the
strip is full width at the bottom, and it belongs to the process with the game's audio (`audio_match=pid`). The
other candidates are a Store app's frame and CoreWindow being separate windows, or the foreground window being passed
over. The game wasn't running afterwards, and I didn't launch it over Francis's screen.

**Fix (in the probe), which holds for each of those causes:**
- A monitor's front app is its front window plus the windows below it on that monitor from the same app, up to the
  first window of another app (`leading_run`, tested). The largest of them is measured. A Store app's frame counts as
  its CoreWindow's process (`app_pid`), which also lets a windowed Store player's audio match.
- The foreground window joins that run even if it's a tool or topmost window.
- APP (quns 7) counts like BUSY: with a near-full or full-screen window on the foreground's monitor, it's Immersive
  (`busy()`, tested).
- New log fields `pick`, `fg`, `run` and `best` record which window was measured, so one minute of Sudoku settles the
  cause.

## Francis's final run (2026-11-30, 04:12-04:20, two monitors)

| Step | Read | Right? |
|---|---|---|
| Sudoku on monitor 2, typing on monitor 1 | Monitor 2 `immersive` at 04:18:51: `busy,near_full`, `audio_match=pid`, `quns=2`, `pick=app fg=skip:tool run=4 best=3` (the game was maximised: `zoomed=1 caption=1`). Monitor 1 stayed `working` | Yes |
| A browser film on monitor 2 | Not captured: no `audio_match=tree` in the run | Moved to stage 2's owner checks |

**The Sudoku cause is proven:** the monitor's front window was a smaller window of the game's own app, and the
measured window was the largest of the 4 in the app's stack (`best=3`). Which smaller window it was isn't logged
(most likely the ad strip seen as `gap=0,976,0,0` on 2026-11-29). The foreground window was a tool window
(`fg=skip:tool`), passed over as the front window, as designed.

At 04:19:43 focus moved to monitor 1 (quns 5). Monitor 2's raw reading went straight to `working, typing` and began
leaving Immersive (finding 6). For that one poll monitor 2's front window was a zero-size window
(`gap=0,0,1920,1080`); the hysteresis absorbed it, and stage 2 should skip windows with no area.

## Findings for stage 2 (not fixed in Swift)

1. **BUSY and D3D are not "presenting".** Windows reports BUSY for any full-screen app in front (every full-screen
   film in Francis's run), and once while he typed. `calls.py` counts BUSY and D3D (`_PRESENTING = {2, 3, 4}`) as
   presenting, and §5.1 says "presentation mode or BUSY" is Sharing, so **every full-screen film or game would read
   Sharing**. The same set means `calls.WindowsProbe.in_call` returns true during any full-screen film or game today, so the call hold (`explore.hold_during_calls`, when on) holds cards through them. The probe makes only presentation mode (4) Sharing,
   and BUSY with a near-full window Immersive. Stage 2 must split these in one place (calls.py owns the notification
   state) and the design's §5.1 row needs the same change.
2. **Full screen needs more than the rectangle and `IsZoomed`.** With an auto-hidden taskbar a maximised window covers
   the monitor, so `win.rs` `foreground_fullscreen` (today's overlay placement) calls maximised Word full screen. But
   excluding maximised windows also excludes Chromium's full screen, which keeps `WS_MAXIMIZE` (Francis's run). The
   probe's rule, "covers, unless maximised with `WS_CAPTION`", fits both; `win.rs` should take the same rule in
   stage 1. Unproven: a borderless app maximised without `WS_CAPTION` (some Electron apps) would read full screen.
3. **"Keyboard input" is really any input.** `GetLastInputInfo` counts the mouse too, so moving the mouse over a
   windowed film restarts the 20 s, and reading the mouse as `typing` makes Working easier to reach. Keyboard-only idle
   would need a low-level keyboard hook, which is closer to keystrokes than §5.2 allows; I'd keep "any input".
4. **An active session isn't necessarily sound.** Chromium keeps an output stream open while a page holds audio, so a
   muted or paused tab may still read `audio`. That only matters for the near-full rule, which also needs 20 s without
   input.
5. **Cost.** The workspace part is about 6 ms a poll (window 0.6 + audio 5). The audio read could be gated (§5.2), but
   at 5 ms it needn't be. The tree match only needs the parents of the few active-session pids, so Swift needn't
   list every process for it.
6. **Idle time is PC-wide.** `GetLastInputInfo` has no monitor, so typing on monitor 1 counts as input on monitor 2
   too (final run 04:19:43). A full-screen film on monitor 2 holds, because `fullscreen` needs no idle (tested, not
   seen on the PC). A maximised film there reads Working while Francis types elsewhere. Rule: input counts only for the
   foreground window's monitor; the others count as idle. **Done in the probe** (`monitor_idle`, tested; the log
   shows `idle=other`), not seen on the PC yet. A consequence for the design: a monitor with an ordinary window and
   no focus then reads Free, not Working, while Francis types on the other one.

## Second re-run for Francis (done 2026-11-30)

Sudoku: done, proven above. A film on monitor 2: not captured, moved to stage 2's owner checks. A native game: not run.
