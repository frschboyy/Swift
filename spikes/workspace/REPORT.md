# Workspace-context spike (stage 0 of workspace-aware cards)

Design: [`docs/explorations/2026-11-29-workspace-aware-cards.md`](../../docs/explorations/2026-11-29-workspace-aware-cards.md) §5 and §12.
Probe: [`probe.py`](probe.py). It only reads and logs; nothing in Swift changes. Rules test:
[`tests/unit/test_workspace_probe.py`](../../tests/unit/test_workspace_probe.py) (9 tests, from the readings below).

## How to run it

From the repo (or a worktree), in PowerShell:

```powershell
$env:PYTHONPATH="src"; C:\Users\frchi\Documents\Swift\.venv\Scripts\python.exe spikes\workspace\probe.py
```

It polls every 2 s until Ctrl+C (`--for 600` stops after 10 min; `--cost 100` times 100 polls and exits). Each poll
prints one line per monitor and appends it to `spikes/workspace/results/readings.log` (git-ignored):

```
2026-11-29 14:24:53 mon=1 ctx=immersive raw=immersive reasons=fullscreen idle=80s flags=fullscreen,near_full,audio audio_match=tree quns=2 win_ms=1.0 call_ms=97.7 audio_ms=5.6
2026-11-29 14:24:53 CHANGE mon=1 context=immersive reasons=fullscreen
```

- `ctx` is the context after hysteresis (5 s to take effect, 10 s for Immersive to end); `raw` is this poll's reading.
- `reasons`: `fullscreen`, `d3d`, `near_full`+`audio`+`no_input_20s`, `desktop`, `typing`, `no_input_2m`, `call`,
  `presenting`, or `between` (60 s to 2 min without input: the context stays as it is).
- `audio_match`: how the monitor's front window relates to an active audio session: `pid` (its own process), `tree`
  (a child of it), `name` (another process with the same exe name, not counted) or `-`.
- `quns`: `SHQueryUserNotificationState` (2 BUSY, 3 D3D full screen, 4 presentation mode, 5 normal).
- The first poll takes 10-15 s (psutil's first process list); it's done before the log starts.

Content-free: no titles, names, paths or content are read into the log. Process names are compared in memory only.

## What it reuses

- Idle time: `swift.presence.WindowsProbe.idle_s`.
- Calls: `swift.calls.mic_call` and `WindowsProbe._mic_open`, on the same process list.
- Full screen: `win.rs` `foreground_fullscreen`'s rectangle test (window rect covers the monitor rect, desktop
  excluded), in ctypes, **plus "not maximised"** (finding 2).
- Audio: Core Audio `IMMDeviceEnumerator` → every active output device → `IAudioSessionManager2` → each session's
  `GetState` and `GetProcessId` only, through `comtypes` (declared in the probe; no new dependency, no pycaw).

Each monitor's front window is the foreground window on its own monitor; on other monitors it's the highest visible,
uncloaked, non-tool, non-topmost window in z-order (so a film on monitor 2 is still seen while Francis works on
monitor 1). The desktop (`Progman`/`WorkerW`) sits last in z-order, so an empty monitor reads `desktop`.

## Measured on this PC (2026-11-29, idle only)

One monitor, 1920×1080, **work area = whole monitor** (the taskbar is auto-hidden), 3 active output devices. I watched
no film and played no game; the front window was the app this session runs in.

| Question (§5.3) | Answer here | Proven? |
|---|---|---|
| Does a Chromium window's sound show as an active session of the window's process? | **No: only through the tree.** The front window here is a Chromium-based app with one active session. The session's process is the window process's direct child (same exe, the audio service utility process). `pid` match: no. `tree` match (depth 1): yes. | Proven for a Chromium-based app. Chrome and Edge share the architecture, so `tree` should match them too, but a **browser film is unmeasured**: owner run |
| Does a DRM player's full screen count as full screen? | Expected yes: DRM blocks capturing the pixels, not `GetWindowRect`. The Netflix Store app's window belongs to `ApplicationFrameHost.exe`, not the app, so in a *windowed* Store player the audio would read `-` (only `fullscreen` would catch it) | Unproven: owner run |
| Poll cost, without the audio read | Windows, idle and notification state: **median 0.6 ms**, p90 0.8, max 2.3 (n=100). Process list + call detector: median 87 ms, p90 118, max 215; Swift's `calls.WindowsProbe.in_call` already pays this every 2 s, so it isn't new | Measured |
| Poll cost, the audio read | **median 4.9 ms**, p90 6.7, max 20.6 (n=100), including the tree match; 200-280 ms once at start to open the devices | Measured |

Readings seen: the front window covered the whole monitor (`fullscreen`, not maximised) with `quns=2` (BUSY) and an
active session (`tree`), idle 64-86 s → raw `immersive`, effective after 5 s (`CHANGE` at the third poll, as designed).

## Findings for stage 2 (not fixed here)

1. **BUSY is not "presenting".** Windows reports BUSY whenever a full-screen app is in front (seen here). `calls.py`
   counts BUSY and D3D (`_PRESENTING = {2, 3, 4}`) as presenting, and §5.1 says "presentation mode or BUSY" is
   Sharing, so **every full-screen film or game would read Sharing**, not Immersive. The probe counts BUSY as
   presenting only when no full-screen window explains it, and D3D as Immersive (`presenting()`, tested). Stage 2
   must split these in one place (calls.py owns the notification state).
2. **An auto-hidden taskbar makes every maximised window "full screen".** With the work area equal to the monitor, a
   maximised window's rectangle covers the monitor, so `win.rs` `foreground_fullscreen` (today's overlay placement)
   and the §5.1 rule would call maximised Word Immersive. The probe adds "and not maximised" (`IsZoomed`). Unproven
   both ways: whether Chrome's F11 full screen is `IsZoomed` (if it is, F11 films would fall back to the near-full
   rule), and whether the window here is in a real full-screen mode or a borderless maximise that doesn't set
   `WS_MAXIMIZE` (both read the same; Windows' own BUSY agrees it's full screen). If Francis's app was just
   maximised, typing in a maximised borderless app reads Immersive, and the design needs a rule for it.
3. **"Keyboard input" is really any input.** `GetLastInputInfo` counts the mouse too, so moving the mouse over a
   windowed film restarts the 20 s, and reading the mouse as `typing` makes Working easier to reach. Keyboard-only idle
   would need a low-level keyboard hook, which is closer to keystrokes than §5.2 allows; I'd keep "any input".
4. **An active session isn't necessarily sound.** Here the session stayed active across polls with no film; whether it
   was audible is unknown. Chromium keeps an output stream open while a page holds audio, so a muted or paused tab
   may still read `audio`. That only matters for the near-full rule, which also needs 20 s without input.
5. **Cost.** The workspace part is about 6 ms a poll (window 0.6 + audio 5). The audio read could be gated (§5.2), but
   at 5 ms it needn't be. The tree match only needs the parents of the few active-session pids, so Swift needn't
   list every process for it.

## Owner run (Francis)

Start the command above, then do each step for about 30 s. Note the time you start each step. Each reading should be
right **within 10 s** (5 s of hysteresis plus up to 2 polls). Afterwards, send `spikes/workspace/results/readings.log`
(content-free) or the lines for each step.

| # | Do | Expect on that monitor |
|---|---|---|
| 1 | Play a film in Chrome or Edge, **maximised** (not full screen), hands off the mouse and keyboard | `immersive`, reasons `near_full,audio,no_input_20s`, `audio_match=tree` after 20 s without input (+5 s). If `audio_match=-`, the browser question above is answered "no" |
| 2 | The same film, **full screen** (F11 or the player's button) | `immersive`, reasons `fullscreen` (or `d3d`). If it reads the near-full reasons, F11 is `IsZoomed` (finding 2) |
| 3 | The film full screen on the **second monitor**, then click into a window on the first and type | monitor 2 stays `immersive`; monitor 1 `working` |
| 4 | A DRM film (Netflix in the browser or its app), full screen | `immersive`, `fullscreen` |
| 5 | Play a game | `immersive`, `fullscreen` or `d3d`, never `sharing` |
| 6 | Type in Word, maximised | `working`, `typing`. If it reads `immersive`, finding 2 bites |
| 7 | Show the desktop (Win+D) and leave it | `free`, `desktop` |
| 8 | Leave any normal window untouched for 2 min | `free`, `no_input_2m` |
| 9 | Optional: a Teams or Meet call; PowerPoint slide show | `sharing`, `call` / `presenting` |
