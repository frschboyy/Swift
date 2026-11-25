# Live window pass, 2026-11-25: the real overlay against the Halo design

What this is: the Halo B8 states drawn on the **real overlay window** (an isolated Tauri test build), not the headless
dev harness. Method and safety rules: [`live-ui-loop.md`](live-ui-loop.md). Branch `claude/live-window-pass-a824e5`, no
product code changed. Screenshots: [`live-window-pass-2026-11/`](live-window-pass-2026-11/) (webview captures, 540 px wide).

## 1. How it was run

| | |
|---|---|
| Build | `C:\st\lw` target dir, identifier `dev.swift.overlay.lw`, `devUrl` `http://localhost:1437` (1420 owner, 1431/1432 left free for others); built from this worktree (14 min cold). |
| UI | vite on 1437 from this worktree's `overlay/` (`node_modules` junctioned to the main checkout's). |
| Backend | `swift.backend` with `%TEMP%\swift-test\config.yaml` (debug, echo worker, fake connectors, test hotkeys `Ctrl+Alt+Shift+F7/F8/F9`), port 8765. |
| Window | 1080 x 840 physical at **scale 1.5**: this PC is already at 150%, so every capture below is a 150% capture. |
| Driver | `walk.mjs` (new): replays every `__design` state from `overlay/dev/scenarios.ts` into the real window's socket handler (the same frames the harness injects), one capture each. `walk2/3/4.mjs` (new): real mouse clicks and keys (Expand, +5 min, F8, orb), pane windows, a real 10 s timer. `seq.mjs repeat,engine` for LL-01/LL-02. |
| Captures | CDP `Page.captureScreenshot` of each webview only (transparent areas render black). No desktop captures. |
| Design reference | The exported boards of `halo.pen` (`docs/design/halo-system/boards/*.png`) and `SPEC.md`. **The pencil app was not connected** (`get_app_state` failed), so the `.pen` nodes were not read; comparison is against the board PNGs at overview resolution and the spec's numbers. |

Anchors were set by writing the test copy's own `overlay.json` (never the owner's) and relaunching.

## 2. Result in one paragraph

All 91 `__design` states drew on the real window with no page errors and no card outside its window. In dark, the cards,
the amber band and halo, the tail, the stack edges, the notices and problems, the timer and the capsule states match the
boards closely at the level compared. I found **no large departure from the design**. The real differences are small:
step dots vanish in forced colours (LW-01), the paused pill's Resume touches its text (LW-03), and some behaviours the
design can't show (LL-01 and LL-02 still reproduce; the expanded workspace closed by itself once). The things that need
the owner's PC are listed in section 6.

## 3. Differences, ranked by distance from the design

| # | What and where | How it differs | Likely cause | Finding |
|---|---|---|---|---|
| 1 | "stop" while a scripted run is in listening, and "stop" with nothing running | No card at all (capsule idle, no Stopped card); the Close step has nothing to click. Boards/F6/F7 say a Stopped card shows | Scripted `debug.run` may not take the F6/F7 path; unproven for a real request | LL-01 (re-checked: reproduces) |
| 2 | Engine killed mid-run | Stays on "Reconnecting to Swift…" until the backend is started by hand | The test copy has no backend supervisor (it gets `SWIFT_BACKEND_PORT`) | LL-02 (re-checked: reproduces) |
| 3 | Forced colours, Working card steps (`forced-working.jpg`) | The green and blue step dots are gone; done and now differ only by weight. SPEC §5/§13 keep a mark per state | Dots are background-colour only, forced to nothing | LW-01 |
| 4 | Expand on a long answer, workspace window | Real click on Expand opens a second 560 x 696 window with the content; within 5 s it had closed and the card was back, no Esc pressed. The first capture of it was black | Unproven: the answer was injected, not a backend run, so the backend's "what is on screen" resync may have folded it. Needs a real long answer | none (unproven) |
| 5 | Paused pill at a right anchor (`paused.jpg`) | Resume touches "Not listening" with no gap; board 3 frame 2 has spacing and Resume on the right. The order is mirrored at right anchors by design (§8.5) | Gap missing in the mirrored layout | LW-03 |
| 6 | Docs vs window | 03-verify.md §4 says "Show all / Show less"; the card says **Expand / Minimize** (owner change 2026-11-24) and opens a pane window | Docs not updated | LW-02 |
| 7 | Answer card footer (`answer.jpg`) | Shows a mic glyph, **Pin** and **Copy**; board 3 frame 4 shows only "Swift … Copy" | A4 (Pin) was built after the board; not a defect | none |
| 8 | One click on a card body | In an early run a real click that missed a button moved the whole overlay to another position and saved it (`placed top-center … dropped`) | Probably drag-to-move starting on the card; not investigated | none |

Matches worth saying out loud (compared on the real window):

- **Confirm** (`confirm.jpg`, `confirm-tight.jpg`): amber band with shield, "Needs your OK", countdown pill; 2 px amber border with halo; Reject, Change, Send; the compact version (36 px band) fits with three edges behind it.
- **Tail** at all six anchors (`anchor-*.jpg`): on the card's top edge at top anchors, bottom edge at bottom anchors, 44 CSS px from the card's side at side anchors, centred at centre anchors; edges sit on the far side. Placement rects from the app log: 18,18 / 420,18 / 822,18 / 18,222 / 420,222 / 822,222, each 1080 x 840.
- **Working, Question, Failed, Stopped, Tree, Notices and Problems, Due**: draw as on boards 3, 6 and 9 (`working.jpg`, `question.jpg`, `failed.jpg`, `stopped.jpg`, `tree.jpg`, `notice-ready.jpg`, `problem-stopped.jpg`, `timer-due.jpg`).
- **Grayscale** (CSS `grayscale(1)` on the page; `gray-*.jpg`): OK, Waiting, Working, Stopped, Failed each still read apart by word, shape (shield, ring, square, "!") and band, as B3 requires.
- **Reduced motion** (`reduced-working.jpg`): the spinner is a static arc, as SPEC §13 says.
- **Stack pane** (`stack-pane.jpg`, a real second window, 280 x 80): "2 things need you / Next: …" pile, as board 9 §1.

## 4. The per-state walk (03-verify §3)

Every state below drew on the real window; the capture is in the folder or in the full run (`d-*.jpg`, kept outside the repo).

| Group | States | On the real window |
|---|---|---|
| stack | `stackClosed/Pile/Recent/Open` | Pane window: pile verified (`stack-pane.jpg`). The list opened by orb click was not re-captured in the open state. |
| tray | `trayListening/Paused` | **Not run**: the tray menu is a native/pane menu opened from the system tray; clicking the tray icon was not attempted. |
| timer | `timerOrb/Two/Due/Stack/Got`, plus a **real** timer | Real: "set a timer for 10 seconds" gave the card "Timer set…", the orb pill `0:05` with ring (`timer-orb-real.jpg`), the Due card (`timer-due.jpg`), and a real click on **+5 min** sent `due.snooze`, closed the card and put `4:58` on the orb. In one earlier run the same two clicks did nothing (card unchanged); not reproduced in the second run (clicks are timing-sensitive, see LW-04). |
| watch | `liveResearch/Done/Docked/Mini` | Card side only (`watch-card.jpg`: "In the watch · 0:01"); the docked and mini **watch windows** were not captured. |
| reader | `answerPdfPreview/OfficePreview`, Expand | Card drew; the workspace window opens as its own target but was unreliable (difference 4). |
| tree | `treeCard/treeFound` | Matches (`tree.jpg`): middle-cut file name, grey "Listed by the worker, not checked by Swift". |
| notices, problems | `noticeReady…problemHotkey` (10) | All drew; no page errors. |
| B5 | `cardCapped`, Expand | Cap with fade and scroll bar (`card-capped.jpg`, `b5-capped-expand.jpg`); Expand by real click opens the workspace; Esc by real key returned the card. "An OK arriving while expanded" was **not** tested: the Expand click failed in that run, so the OK arrived over the plain capped card (it took the front). "Show all/Show less" no longer exist. |
| B14 | timer due, +5 min | Done above. |

Passes never run on the real window before:

| Pass | Result |
|---|---|
| Grayscale | Fine (above). |
| Reduced motion | Fine for the spinner; the other motion (grow, fold, drain) was not timed. |
| Forced colours | Band becomes Highlight and halos drop, as specified. **LW-01**: step dots vanish. The orb keeps its blue gradient. The facts box loses its border (the preview box keeps one). |
| 150% scaling | The PC is at 150%: every capture is at 150%. All cards inside the 720 x 560 CSS window, including the tight confirm. 100% and 200% not run. |
| Six anchors | Fine (above). |
| Light theme | **Not run.** `prefers-color-scheme: light` emulation changed nothing (`light-emulation-working.jpg` is still dark): the app takes its theme from the Rust side. Needs Windows' light mode on the real PC. |

## 5. LL-01 and LL-02

- **LL-01 reproduces.** `seq.mjs repeat`: after the research run and three "stop" frames, and after "stop when nothing runs", the capsule is idle with no card; the "real click: Close, twice" step reports `no Close on screen`. F7 (a Stopped card kept after a stop with nothing running) did not show on the real window. Still unproven for a real spoken request (owner check).
- **LL-02 reproduces.** The engine step with a hand-started backend: the overlay shows "Reconnecting to Swift…" and is still there at 8 s; it recovered only after the backend was started again by hand.

Both findings in `docs/audit/findings.yaml` carry the re-check in their notes; four new ones are recorded: LW-01 to LW-04.

## 6. What could not be run, and what needs the owner at the real PC

- **Glass at 94% over real apps and wallpapers**, the orb's look on real backgrounds, the sleeping orb at viewing distance (SPEC §15 items 1, 3, 4, 5): the loop captures only the transparent webview.
- **Light theme** on the real window, and **100%/200% scaling** (needs the Windows setting).
- **Tray menu**, the **docked and mini watch** windows and the **expanded workspace** with real long work (B5 on real work), the **text box** (F8 reached a pane target but its capture was black) and **its keyboard focus from another app**.
- **Real speech, wake phrase, hotkeys in daily use**, push-to-talk feel, motion feel (B7), second monitor and the orb following it (A13), a real Teams call (A3): owner checks.
- The pencil `.pen` file: the pencil app was not connected in this session.

## 7. Tooling notes

New: `spikes/live_ui/walk.mjs` (design states on the real window, with `reduced|forced|gray|light`), `walk2.mjs`, `walk3.mjs`, `walk4.mjs` (interactive and pane checks; scratch-grade, they hold copies of the click helper). The driver is fragile (LW-04): wait about 8 s between launches, wait for vite's first compile, and start the backend before the overlay. The test copy's `overlay.json` lives under `%TEMP%\swift-test\lad`; the owner's was not touched. The mouse pointer on the real desktop moves during real-click steps.
