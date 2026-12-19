# Screen control: what the trial found

**Status: a trial, not decided, not to be merged (2026-12-20).** Off unless `desktop.screen_control_python` is set.
The question: should screen control be v3's first step? Francis's own run: [`screen-control-test-sheet.md`](screen-control-test-sheet.md).

## Recommendation

**Don't make screen control v3's first step yet; it's now ready for Francis's 10 tasks.** It works in the background without
disturbing the owner, and with scripted steps it finished every plain task in four apps after three fixes (§2).

Neither bar is answered: the 10 tasks haven't been run, and no timing here includes a model, because Claude Code's
sign-in had expired in the session that tested it. Swift's own part takes about 1.4 s of the 3 s for the first task in an app and 0.7 s
after that. The likely problems now are the number of questions and cards, and pauses the owner didn't mean. Those are
rules to decide, not driver limits.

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
| Type | 15 to 52 ms, checked in the window | refused (§2) |
| Click | not tested | 111 and 176 ms, effect not confirmed then, confirmed later (§2) |
| Came to the front? | not in the driver-only run | **yes, twice** |

- **Edge took the front window** once when opened, though asked not to, and again about 7 s later. A click from the driver may
  have caused the second; it isn't proven.
- **Edge shows only its frame at first:** 6 elements, none from the page. `screen_look` now reads again for up to 1.5 s, and
  then got all 168.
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

For the first 3 finished runs, which window was in front wasn't recorded. In the other 5 it was Notepad, probably because the
owner clicked it.

### Four apps, after the three fixes

Same day and method as the runs below: the test's own windows, the owner away, **no model**, scripted steps.

| | Before | After |
|---|---|---|
| Finished | 11 of 21 | 9 of 9, a different mix |
| First action, first read of an app | median 3.9 s (7 runs) | median **1.4 s**, 1.0 to 2.1 (4 runs) |
| First action, later | median 1.1 s | median **0.7 s**, 0.5 to 0.9 |

1. **The helper starts with Swift,** which saves the 0.7 to 1 s it takes to load. The rest of the gain isn't explained: the PC was
   quieter too. Swift can't read an app early, because that would be looking before asking.
2. **Fields on a page are filled, not typed.** The driver can only set a page field's whole value in the background, so Swift does it
   only when the field is empty. It left a field and a draft that already had text alone. Ordinary boxes told the page about the
   new text; **an empty rich-text box showed it but the page got no input event**, so a web email might not keep
   it. Swift now stops there and says so.
3. **A harmless click that shows nothing no longer ends the task.** Swift carries on, names the click, and tells the
   model to look again before giving a result. A click it can't classify still stops. 48 times 17 gave 816, 3 times of 3.

Six of the 9 ran with the app behind another window (Calculator and File Explorer); the 3 Edge ones ran in front. None took
the front, the focus or the mouse.

### Four apps, before the fixes

Run while the owner was away (2026-12-20), on windows the test opened: same tools, **no model**, scripted steps.
"Background" means another of the test's windows covered them and stayed in front.

| | Finished | Finished, undisturbed |
|---|---|---|
| **Background** | 4 of 7 | 4 of 7 |
| **In front** | 7 of 14 | n/a |
| One app | 7 of 14 | |
| Two apps (Notepad and one other) | 4 of 7 | |

| | Finished | First action (median, range) |
|---|---|---|
| **Cold** | 2 of 7 | 3.9 s, 1.6 to 7.5 |
| **Warm** | 9 of 14 | 1.1 s, 0.6 to 2.0 |

- **No task took the front, the focus or the mouse**, in either mode.
- **Opening an app did:** Calculator, File Explorer and Edge each took the front when opened, though asked not to. Notepad didn't.
- **Why 10 didn't finish:** 5 pressed Clear on an empty calculator (the script's choice, but a model could do the same); 4 were typing in Edge;
  1 was Multiply, which Swift couldn't see had worked.
- **A stopped step leaves things half done.** After that Multiply, the next run carried on from it and got 39,168 for 48 times 17
  (it's 816). Swift reported every step as done, which was true, and the answer was wrong.
- **What worked:** Calculator's other keys, opening a folder and going up in File Explorer (each on its own card), a button and
  a checkbox in Edge, and carrying a number from Edge to Notepad.
- **Edge's password field** was recognised and its value never left the helper.
- The two-app tasks were scripted too, so they show the mechanics, not that a model would choose well. The File Explorer one
  only wrote a fixed word.
- **Not reached:** File Explorer in the background. Input arrived, so the test stopped and closed its windows.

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
- **On a web page:** only empty fields, and rich-text boxes such as an email body aren't reliable.
- **Refused on purpose:** paying, password and secret fields, card forms, terminals and code editors.
- **Not tested:** Word, Excel, Outlook, Settings, Clock; a real model choosing the steps; the trial started from the setup page's steps.

## 4. Tests

`tests/unit/test_screen_control.py` (38 tests, with a fake driver) covers stop, pause on touch, levels, refusals, filling page
fields and the target re-check. 40 guards were removed one at a time and each made a test fail. Four weren't caught at first;
the tests were tightened. No one but the author has reviewed this; the product rules ask for that before any of it could merge.
