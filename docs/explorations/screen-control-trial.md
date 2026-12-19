# Screen control: what the trial found

**Status: a trial, not decided, not to be merged (2026-12-20).** Off unless `desktop.screen_control_python` is set.
The question: should screen control be v3's first step? Francis's own run: [`screen-control-test-sheet.md`](screen-control-test-sheet.md).

## Recommendation

**Don't commit v3 to it yet. Run the 10 tasks first.** The driver is fast, and Swift finished tasks with it in the one app tested end to end, classic Notepad. Neither bar is answered:

- **7 of 10 finished:** not run. It's Francis's test.
- **First action within about 3 s:** not measured. Swift's own share was 0.5 to 1.6 s warm, but **2.0 to
  3.6 s cold**, which leaves a first request little or nothing for the model. The model's share is unknown: Claude Code's sign-in had expired in the session that tested it.

If the run misses the bar, the likely reasons are the number of questions and cards, pauses the owner didn't mean, and
apps that show no text structure. The first two are rules to decide, not driver limits. The cold start can be cut by
starting the helper ahead of the request; that isn't built.

## 1. The driver

cua-driver 0.73.7 (MIT), the newest on PyPI, pinned by hash in `spikes/screen_control/requirements.txt`. It runs in
its own environment and its own helper process, never in Swift's `.venv`.

**Nothing is reported, for the in-process library.** Its source depends on no HTTP client, and its DLL has no trace of
the reporting service, the reporting switch or a web library. While running, it held only two connections, both from
the PC to itself. The command-line programs in the same package do have reporting code; they were never run. The
switches are set to off anyway.

| Measured 2026-12-19 and 20 | Classic Notepad (a copy) | Edge (own profile, local page) |
|---|---|---|
| First read / later reads (median) | 180 ms / 77 ms | 242 ms / 188 ms |
| Picture of the window | 98 ms | 77 ms |
| Type | 15 to 52 ms, checked in the window | not tested |
| Click | not tested | 111 and 176 ms, **effect not confirmed** |
| Came to the front? | not in the driver-only run | **yes, twice** |

- **Edge took the front window** once when opened, though asked not to, and again about 7 s later. A click from the driver may
  have caused the second; it isn't proven. Testing stopped there.
- **Edge shows only its frame at first:** 6 elements, none from the page. `screen_look` now reads again for up to 1.5 s. That
  wasn't tried on Edge again.
- **Swift's own reads today:** 2 s to start, then 20 ms to find something by name and 110 ms to find it isn't there. It
  can't list a window's parts; a plain walk of the same Notepad took 102 ms. The driver isn't faster at reading: it
  adds background clicking and typing.

## 2. What works, through Swift's own tools

Classic Notepad, the real driver, window text only, **no model**, and cards answered by the test script (2026-12-20). Each
run is one look and two typings, timed from the start of the request. Cold means the helper wasn't running.

| | Finished | First action | Total |
|---|---|---|---|
| **Cold** | 3 of 4 | 2.0, 2.6, 3.6 s (median 2.6) | 2.5, 2.9, 4.1 s (median 2.9) |
| **Warm** | 5 of 6 | 0.5, 0.6, 0.7, 0.7, 1.6 s (median 0.7) | 0.9, 1.0, 1.2, 1.3, 2.0 s (median 1.2) |

Both unfinished runs sent no action: the owner was using the PC. Three earlier runs the same day, left out here, all
stopped for that reason, and one more cold run was skipped.

**What wasn't split:**

- **Background or in front:** for the first 3 finished runs, which window was in front wasn't recorded. In the other 5,
  Notepad was in front. It got there during a run that had sent no click or typing, while the owner was using the PC,
  so the owner probably clicked it; that isn't proven. **So no run through Swift's tools is shown to have finished undisturbed
  in the background.** Only the driver's own run is.
- **Tasks across more than one app:** none run.
- **A model, warm or cold:** none. For scale, 292 of the last 300 requests in the owner's log found Claude already
  started.

Other people's numbers are why the test sheet now splits these. They aren't results for this PC:
[Cua's own Windows benchmark](https://cua.ai/blog/cua-driver-bench) reports 26 of 40 background tasks finished, only 11 without disturbing the user,
and no driver fully passing a task across apps. [One user's benchmark](https://github.com/lymvista/DeskDive/discussions/117) reports 3.1 to 5.6 s for
a single screenshot turn.

**Also checked:**

- **Stop** reaches the action itself: the helper is gone in 14 ms, and takes 0.7 s to start again. It doesn't depend on PR #15.
- **Pause on touch:** Swift's own actions don't look like the owner's. Windows' input clock was unchanged after 27 of
  27 actions started from a quiet moment.
- **Rules:** every look is asked for by window; every action goes through `ActionGateway`, which binds it to what the
  card showed; the window and target are checked again just before each step. Swift decides the level. A click it can't classify gets its own card.

## 3. What doesn't, or isn't known

- **"Any touch pauses" will pause often.** With nothing from Swift running, the owner's normal use moved the clock in
  343 of 400 samples in one stretch, mostly without the pointer moving (a held key or a finger resting on the touchpad would do that). In that
  stretch Swift refused to start, 3 runs of 3. **To decide:** should only touching the window Swift is working in pause it?
- **Many questions.** Each look asks, and each unknown click has its own card. A task with several screens will feel slow.
- **No pictures:** an app that shows no text structure can't be used. **No key presses:** the driver can't say what has
  the focus, so there's nothing to bind an approval to. **No scrolling**, only a window's first 400 parts, and typing adds to
  what's there.
- **Refused on purpose:** paying, password and secret fields, card forms, terminals and code editors.
- **Not tested:** Calculator, File Explorer, Word, Excel, Outlook, Settings, Store apps; clicking or typing in
  Edge; whether Edge marks a password field (the code treats an unmarked one as secret); a real model choosing the steps;
  the trial started from the test sheet's steps. Opening these can take the front window, so it needs Francis's go-ahead.

## 4. Tests

`tests/unit/test_screen_control.py` (34 tests, with a fake driver) covers stop, pause on touch, levels, refusals and the
target re-check. 30 guards were removed one at a time and each made a test fail. Four weren't caught at first;
the tests were tightened. No one but the author has reviewed this; the product rules ask for that before any of it could merge.
