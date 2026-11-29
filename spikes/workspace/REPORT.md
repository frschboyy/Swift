# Workspace-context spike (stage 0 of workspace-aware cards)

Design: [`docs/explorations/2026-11-29-workspace-aware-cards.md`](../../docs/explorations/2026-11-29-workspace-aware-cards.md) §5 and §12.
Probe: [`probe.py`](probe.py). It only reads and logs; nothing in Swift changes. Rules test:
[`tests/unit/test_workspace_probe.py`](../../tests/unit/test_workspace_probe.py) (13 tests, from the readings below and Francis's run).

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
- `reasons`: `fullscreen`, `d3d`, `busy`+`near_full`, `near_full`+`audio`+`no_input_20s`, `desktop`, `typing`, `no_input_2m`, `call`,
  `presenting`, or `between` (60 s to 2 min without input: the context stays as it is).
- `audio_match`: how the monitor's front window relates to an active audio session: `pid` (its own process), `tree`
  (a child of it), `name` (another process with the same exe name, not counted) or `-`.
- `quns`: `SHQueryUserNotificationState` (2 BUSY, 3 D3D full screen, 4 presentation mode, 5 normal).
- `zoomed`, `caption`, `gap`: the front window's geometry, to explain a wrong reading. `gap` is its distance inside
  the monitor's left, top, right and bottom edges in pixels (0 or negative on every side = covers the monitor).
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

## Re-run for Francis (only what's left)

Start the command at the top, do each step for about a minute, and note when each starts. Each should be right
**within 10 s**. Then send `spikes/workspace/results/readings.log` (content-free).

| # | Do | Expect on that monitor |
|---|---|---|
| 1 | A film in the browser made full screen with **F11**, then with the **player's own full-screen button** | `immersive`, `fullscreen` (the line shows `zoomed=1 caption=0` if it was maximised first), never `sharing` |
| 2 | Netflix, full screen | `immersive`, `fullscreen` |
| 3 | A game (a native one if you have it, not in the browser) | `immersive`, `fullscreen` or `d3d`, never `sharing` |
| 4 | If you have a second monitor: the film full screen there, then click into a window on the first and type | monitor 2 stays `immersive`; monitor 1 `working` |
| 5 | Leave a normal window untouched for 2½ min | `working`, then `free`, `no_input_2m` after 2 min (+5 s) |
