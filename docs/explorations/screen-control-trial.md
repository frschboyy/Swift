# Screen control: what the trial found

**Status: a trial, not decided, not to be merged (2026-12-20).** Off unless `desktop.screen_control_python` is set.
The question: should screen control be v3's first step? Francis's own run: [`screen-control-test-sheet.md`](screen-control-test-sheet.md).

## Recommendation

**Don't commit v3 to it yet. Run the 10 tasks first.** The driver is fast and it works in the background on the one
app tested end to end, classic Notepad. Neither bar is answered:

- **7 of 10 finished:** not run. It's Francis's test.
- **First action within about 3 s:** not measured. Swift's own share, without the owner's answers, is about 0.7 s
  with the helper warm. The model's share is unknown: Claude Code's sign-in had expired in the session that tested it.

If the run misses the bar, the likely reasons are the number of questions and cards, pauses the owner didn't mean, and
apps that show no text structure. The first two are rules to decide, not driver limits.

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
| Came to the front? | never | **yes, twice** |

- **Edge took the front window** once when opened, though asked not to, and again about 7 s later. A click from the driver may
  have caused the second; it isn't proven. Testing stopped there.
- **Edge shows only its frame at first:** 6 elements, none from the page. `screen_look` now reads again for up to 1.5 s. That
  wasn't tried on Edge again.
- **Swift's own reads today:** 2 s to start, then 20 ms to find something by name and 110 ms to find it isn't there. It
  can't list a window's parts; a plain walk of the same Notepad took 102 ms. The driver isn't faster at reading: it
  adds background clicking and typing.

## 2. What works, through Swift's own tools

On classic Notepad with the real driver and cards answered by the test script (2026-12-20, 3 of 3 runs finished):

| Step | Time |
|---|---|
| Look, after the question is answered | 93 to 234 ms |
| Approved to first action | 407 to 437 ms (300 ms of it waits for quiet hands) |
| Two steps, each checked in the window | 753 to 978 ms |
| First use: the question is ready | 1.3 s (the helper starts) |
| Stop: the helper is gone | 14 ms, nothing left running; 0.7 s to start again |

- **Stop** reaches the action itself: the helper process is ended. It doesn't depend on PR #15.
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

`tests/unit/test_screen_control.py` (34, with a fake driver) covers stop, pause on touch, levels, refusals and the
target re-check. 30 guards were removed one at a time and each made a test fail. Four weren't caught at first;
the tests were tightened. No one but the author has reviewed this; the product rules ask for that before any of it could merge.
