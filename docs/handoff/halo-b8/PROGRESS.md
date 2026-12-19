# Halo B8: progress (branch `claude/halo-b8-build-4fbdf7`)

Stopped once for the owner's credits (at 6b4a5a1) and resumed on the owner's "Yes, resume". Every commit below
passed its tests when it was made. Nothing is half-done, and there is no WIP commit. Not pushed, not merged.

`halo.pen` check: board 9 (every surface, with the stack pile → list redraw and §6 modes) and A12/A13 (board 8)
are in the saved file.

## Committed

| Item | Commit | Kind |
|---|---|---|
| F1: an OK that lapses into the stack frees the front | 7593e4c | root (`_skip_card` clears the focus; two old tests that asserted the bug were updated) |
| F2: a lapsed OK never comes back to the front by itself | 0f65f42 | root (`P.promotion` skips `confirm` rows) |
| F3: after an overlay restart, a lapsed OK is in the pile | 3dbe236 | scenario only (F1's cause) |
| F4: the stage follows the presenter after a lapse | 847ca92 | scenario only (F1's cause; `syncStage` already followed `P.stageOf`) |
| F5: the same request asked again folds into one edge, "×N" | 3b69df1 | root (`deck.ts foldSame`; D: fold within 60 s) |
| F6: "stop" said before the request starts stops it, and says so | ff6d805 | root (new `swift/stops.py`; Esc while capturing stays a silent discard, per `test_voice`/`test_session`) |
| F7: "stop" with nothing running keeps the Stopped card | c5c1f77 | root (`stops.KEEP_S` 10 s) |
| Step B: Halo is the only look, no switch (ADR-019 §10, `brief-halo.md`) | 6259429 | structural |
| §1.1 the stack, pile → list | 0954d62 | restyle |
| §1.2 text box, §1.3 tray | 1b8bd21 | restyle |
| §1.4 notices and problems (State · Notice); D10 "ready" after update/crash only | 982b154 | restyle + D10 (`ready.ts`; `core:app:allow-version` added to the capability) |
| §1.5 the reply window on the orb, §1.6 "say approve again" | 7ef03b9 | restyle |
| Owner checks 414..5 (F8, F1-F4, F6-F7, board 9, D10) | 6bd887e | checks |
| Harness: design states draw without a backend; Due states carry origin | b85f980 | harness fix |
| B3: verified in grayscale (no code change; see below) | (this file) | verify |
| §8.2 relative times ("just now", "N min ago") | cb1074d | built |
| §8.3 a request's Failed card never fades | c45efec | partial (no "Try again from step N", no move to the stack) |
| §8.6 a compact confirm that still doesn't fit folds the deck | 5038d71 | built |
| §8.5 at right anchors the pill grows leftwards | efb9659 | built |
| §8.4 a problem with a run nobody asked for is Failed with Swift's origin | 5bac599, background.py (c6e4f2c, from 4454900 without learned trust); review fixes on `claude/84-sender-fixes` (7d72c06, 5db5ce2, 86a79af) | built: a due timer/alarm/reminder that fails to show sends origin "scheduled", detail = its label, with one fixed sentence as the cause; sent as Swift's own (no request's thread), only when a due card could be shown, so it waits behind a card or question in front; a failure when the item is shown later is covered too. The weekly improvement pass's failure card says scheduled, "Improve speech recognition". With the overlay gone the card is dropped (logged); the item was fired, never shown, so it comes back at restart. While it waits it is not in the stack. No owner check: only a fault shows it. **Second review (RCS-06):** passed with notes; RCS-06 fixed: a failed batch names the first item and how many more; failures while the card waits join one card and one wait; the improvement card carries no `detail` (it stays in the local log). **Needs a second review** |
| §8.1 confirm and question origin line; Block · Worker's content | 6ef45ea | partial (no "Runs in"/"Removes" rows: not on the frame) |
| B5 cards grow to a cap; Show all / Show less, Esc, the orb | a37589e | built (no node-boundary cut for diagrams; reading time is given back, not restarted: since restarted on Minimize, claude/zen-tharp-d37ea0) |
| B7 motion: grow, fold, edge forward, drain; reduced motion keeps the bar | 19cc84e | built (no tail ordering, no deck move 160 ms after a drain) |
| Owner check -7 (B7) | 46fbe4a | checks |
| B14 a running timer on the orb; "+5 min" on its Due card | 1743e23 | built (new `timers` and `due.snooze` frames; no Edge · Timer, stack RUNNING row, voice "5 more") |
| B4 Worker's content and Worker's pick in grey | 2f138f4 | restyle (shapes were built; no D7: charts carry no pick) |
| B13 file lists as a tree | 167dc5a | built (new `tree` shape; no Open / Show in folder / double-click yet) |
| B6/B11 the watch as a monitor | 97a522f | partial (no step counts "Step 4 of 6", no console line under the paper) |
| B10 Run link on the card; the card holds while its watch is open; watch clock ticks again | 7ccf5df | partial (B9 placements in the B9 row below; tether and B12 open-from-record blocked) |
| Modes §3 "ask me about everything" (+ owner check -9) | 64dd679 | built; **product rule: needs review** (no tray label yet) |
| A9 micro-feedback | 11abdda | built |
| A4 Pin an answer as an edge | aa1b6b6 | built (no open-in-reader from the edge). **Pins of a worker's answers survive a restart (ADR-022: implemented on `claude/answer-retention-cca1ef`, not merged, not verified on the PC; checks 477 and -2); a pin of Swift's own answer doesn't, and says so; Clear kept answers in the tray pane asks on its own card; independently reviewed and fixed, not merged** |
| A12 orb glance behind `explore.orb_glance` (off by default); the `explore` settings (+ owner check -10) | 0c29585 | built; next meeting line built (`next_meeting.py`: the calendar's next timed event in 24 h, title and time only, sent on the lifecycle announce while the glance is on; owner check 474); not checked against the board (pencil app was not connected) |
| "Ask me about everything": a function, not a lambda with a noqa (lint gate) | 0ee8239 | fix to 64dd679 |
| A5 Block · Caveat (new `add_caveat` tool, `caveat` on the result frame) (+ owner check -11 with A9, A4) | 2fe397d | built ("Check sources" added on claude/zen-tharp-d37ea0, as a toggle) |
| Forced colours for the new parts | af39398 | built |
| A6 captions (off by default, on/off by voice) and A1 earlier today in the stack (one commit: shared files) (+ checks -12, -13) | 94fb6f9 | built; A6 partial: no automatic default from muted sound or Windows captions |
| A2 a follow-up on the same card (+ check -14) | 52dca0c | built (presentation; a follow-up is still a new run in the same thread) |
| A8 how Swift shows things, in the tray (+ check -15) | 916377e | built (no "speak answers" / "watch opens": backend settings) |
| A7 keyboard entry on the card's buttons (owner approved 2026-11-18) (+ check -16) | 943d42e | built; **focus rule: needs review**; A7-01 (held hotkey pressed Approve) fixed on claude/fix-a7-01-1876d9: ring starts on the text, key repeat ignored (root; **product rule: needs a re-review by someone other than its author**); uses the text box's existing exception, so CLAUDE.md is unchanged |
| "Ask me about everything": typed words can't turn it off; the true source is kept; fails closed (owner, 2026-11-18) | b3721d3 | root fix; **product rule: needs review** |
| Test: a "yes" while a lapsed OK waits in the stack approves nothing | 806a75d | test only |
| Text box: typed text then Enter never presses the card's button | 373e932 | root fix (found by the A7 test request); **product rule: needs review** |
| A10 "What can I say?" and A11 next-step chips behind `explore.what_can_i_say` / `explore.next_steps` (one commit: shared files) (+ checks 442, -2) | see `git log` | built; phrases from the real grammar (`hints.py`, tested against `rules.route`); learning is counted in the overlay on this PC (3 Copy clicks); a chip only sends its words as a request, so an OK opens its own card |
| A13 the orb follows the active monitor behind `explore.follow_monitor` (+ check 444) | see `git log` | built (`follow.rs`, `cargo test`); **not tried on two monitors**: the owner check is the first real run |

Each fix F1, F2 and F5–F7 has a seam scenario in `tests/unit/test_seam_replay.py` that fails without its fix (checked
by undoing the fix). F3 and F4 fail with F1 undone.

## The gaps branch (`claude/halo-b8-gaps-6b8791`, from 8587d11)

Builds what the list below left. One commit per item; this table is kept current after each.

| Item | Commit | Kind |
|---|---|---|
| B5 diagrams cut at a node boundary; "Show all · 11 rows / 1 item / 5 steps" | 64f1d4b | built (`answer.ts howMuch`, `nodeCut`; harness `cardCappedRows`) |
| B7 the tail settles last (final 120 ms of the grow) and retracts first (80 ms); the deck moves up 160 ms after a drain | d3e92a4 | built (`shuffle.ts DECK_AFTER_DRAIN_MS`; measured in the harness: fade 400 ms, clear ≈ 600 ms) |
| B14 Edge · Timer with a card in front; RUNNING row with Cancel; voice "done" / "5 more"; Edge · Got it "Done: Tea timer" (+ check 432) | 3de9557 | built (`timers.heard`, `timers.stack_action`, `Drawn.front`; seam test `test_b14_done_and_five_more_*`; harness `timerStack`, `timerGot`; parity 413/423 unchanged). Voice "done" answers with a one-line Done card ("Done: Tea timer."), not the Got-it edge a click shows (still so: the result frame needs a marker, recorded in docs/testing/interaction-continuity-2026-11.md) |
| B4 D7 (`pick` on charts, a grey dashed outline + "Worker's pick" tag) and the fallback line (+ check 433) | 6ee126d | built (`shapes.Chart.pick`, `shapes.fallback`; the line rides the result's existing `note`, so it sat above the words (under them since claude/zen-tharp-d37ea0, told by "Shown as words:"); harness `answerChartPick`, `answerFallback`) |
| B6 Watch · Step rows, "Step N" in the meta line, the console line under the paper | 1330b93 | built (`live.ts` steps from the `doing` items). **Not built:** "of 6 · about 1 min left": a run doesn't know its total until a plan says so (§2's plan card can supply it) |
| "Ask me about everything": the tray's "Asking about everything" status and "Stop asking about everything" item; "Asking because you said…" on the gateway's own cards (+ check 434) | 5d872cb | built (`presence.asking`, new inbound `asking` {on: false}, `asking.from_tray`; the gateway passes `because=` to its confirmer only on a card it shows solely because of the setting). **Product rule: needs review** |
| "Ask me about everything": no forget phrase, source or `remember` reaches its record (ASK-01, ASK-03; `memory.SETTINGS`); typed text then Enter guarded in the listener (OVL-01) | see `git log` (branch `claude/fix-ask-01-987e41`) | root fix; **product rule: needs review by someone other than its author**. Left to the owner: ASK-02 (undo asks?; reviewer says leave it, write the exception), PLAN-06. Not seen on the real PC |
| Modes §2 the plan card (+ check 445) | see `git log` (branch `claude/infallible-spence-760d64`) | built; **product rule: needs review by someone other than its author**. New `propose_plan` tool and `executors/plan_card.py`; `WorkerTask.grant` is a tuple of `Grant`s used in order (`_Run.later`, `_spend`); a step is covered only if it lists commands and every one is `reversible` (all or nothing, so the card's "covered" is what the grant holds); steps with no commands yet or a delete/send/publish show "will ask you · why" and keep their own cards; commands only, never file edits; "ask me about everything" offers no plan; a new plan or a redirect replaces the grants; each listing bound per command (OWN-05). Overlay `planRows`/`planView`, harness `confirmPlan`, seam scenario `test_a_plan_card_says_which_steps_are_covered_and_which_will_ask`, rule tests `test_plan_card.py` (each fails with its guard removed). **Reviewed by another session (rules 1-7 held); its findings fixed:** a "Change" on a plan card ends the earlier grants; the plan card shows "Runs in". **Second review of 477ee02 (2026-11-18, not its author): PLAN-01 was only partly fixed; the rest on `claude/plan01-fixes`:** any new `propose_plan` or `propose_step` call ends the earlier approval at once, card or not (a plan Swift can't cover, a list that isn't a plan, a Change or a no on a step card, a no when the run can't be interrupted); only a yes to the new card grants again. As a side effect a proposal made while "ask me about everything" is on also ends the grant. **Needs review by someone other than its author.** **The owner's answers (2026-11-18, the reviewer's recommendation), same branch:** a Change on any card, a plain command card too, ends the plan, as a redirect does (review finding 3); turning "ask me about everything" on ends every earlier step or plan approval at once, so nothing covers again when it goes off (PLAN-04, `asking.turned_on`). **Third review (2026-11-18, not its author): pass with notes.** Its finding fixed: a Change on a read card or on Swift's own question (switching model) kept the plan; the rule now lives in `_decide`, which every card's answer passes through. Owner's call, unchanged: ask-everything turned on then off while a plan card is still showing, then a yes, grants that plan (the yes comes after both). Unchecked: whether `in_workflow_for` can change mid-run. **PLAN-07 and PLAN-05 fixed (branch `claude/fix-plan-07-dbd9b3`, not its reviewer; **needs re-review by someone other than its author**):** `step_grant.reversible` is now an allow-list of exact shapes (named options and plain operands only; `git remote -v` exact; no `//` in any path; `gh auth status` and `gh repo view [repo]` with no flags; `git commit` only `[-a] -m MSG`), so anything unnamed asks. The card covers at most 20 commands and 4000 characters (`plan_card.fit`): a step that doesn't fit is shown as "will ask you · the card has no room for it", never cut in half, and the step card lists only what fits. `_why` now says "it reaches another machine" / "it shows a login". Tests `test_plan_allow_list.py`, each guard undone to see red. **Owner decisions left open, not changed:** PLAN-06 (end a plan's permission on lock or away; reviewer says yes) and ASK-02 (undo while ask-everything is on). **Left:** PLAN-03 is only partly answered (the card is short now; the overlay's own scroll was not checked). `gh auth status` and `gh repo view` still ask GitHub with the owner's login (read only; owner's B2 choice). `_why` words `git rm` as "can't tell it can be undone" (it still asks); "used in order" isn't enforced (a later step's command is covered early, on purpose). **Not done:** "Change" is the existing text box, not a plan editor; not seen in the harness or on the real PC; the run's total ("of 6", B6) isn't fed from the plan yet |
| A2 replace the answer in place while the same run goes on | see `git log` (branch `claude/a2-followup-run-284469`) | built (root, backend): a follow-up (`followup`, `typed`, `click` continuing a thread) joins the thread's first run: new `threadrun.py` gives every frame, the row, Stop, the watch and History the first run's id; the run record links it (`started.root`, `followup`/`followup_ended` on the root, status running meanwhile); the journal names the root; History lists a thread once. **Nothing approving is shared:** each request keeps its own scope, provider run, card ids, grants and digests (design note `docs/explorations/a2-followup-same-run.md`). Tests `test_followup_same_run.py` (each guard fails when removed), seam scenario `test_a_follow_up_on_the_card_is_the_same_run_on_screen`, owner check 475. **Needs review by someone other than its author** (run id, Stop and the journal's run). Not built: the overlay's live view for a re-used id and the real window not tried; correction/retry/answer still start a run of their own on purpose |

| §8.1 "Runs in" on command cards | 5a8f26f | built (`confirm.request.facts.runs_in`: the executor's own folder, never the agent's words; harness `confirmRunsIn`). **"Removes" blocked**: telling what a command removes from its text is the parser two reviews fooled (`claude_mapping.py confirm_card`); it comes with Swift's own delete tool (decision 7, not built), whose paths are known |
| §8.3 a Failed card keeps its steps (✓, ! where it failed) and offers "Try again from step N"; after 10 min it moves to the stack, still Failed, counted on the badge (D9) (+ check 435, with §8.1) | 3ab5fe8 | built (new `retrying.py`: the step goes to the worker as Swift's context note, never into the owner's words; `retry` takes optional `from_step`; the stack row is the overlay's own, like a timer's; harness `failedPartial`, `?failms=` shortens the 10 min) |
| B13 tree Open / Show in folder / double-click (path from the file system), arrow keys and Enter in the reader (+ check 436) | 609d124 | built (new `files.py`: a tree's `root` is kept only if it's an absolute folder in the read folders that exists; each entry gets `found` from the disk; `tree.open` acts only under a folder verified this session and never runs code: .exe/.bat/.ps1/.lnk… are shown in their folder). Structural: new `frames.py` holds the small inbound frames (`due.snooze`, `asking`, `watch`, `tree.open`); session.py 4985 → 4980, ratchet lowered |
| A1 voice "what did you find about …" (+ check 437) | 410c2dd | built (`recent.found`: the best-matching earlier answer of this session, again, as this request's answer; nothing runs; intercepted before routing like B14's "done", so parity is unchanged, 413/423). **After a restart (ADR-022: implemented on `claude/answer-retention-cca1ef`, not merged, not verified on the PC):** `recent.found` also finds a worker's answers kept on disk (`kept_answers.py`; recent ones 7 days, plain file, "From before Swift restarted" in the reply); needs the owner's review of the new kept-data category and check 477 |
| A6 captions on by themselves when the sound is muted or Windows Live captions runs, until the owner says on or off (+ check 438) | 0326562 | built (`captions.refresh` on each lifecycle tick (60 s) and each overlay: `control.get_mute` and `tasklist` for LiveCaptions.exe, read only; "captions off" is now kept as a record, so a muted PC doesn't turn them back on). Up to a minute late after the sound changes |
| B9 the watch docked (full height, on the orb's edge, a Windows app bar) and mini (300 wide, opposite bottom corner: title bar, progress, the step); the Dock button cycles beside → docked → mini, kept for the next watch (D3) (+ check 440) | c5c997d | built (`panes.rs` geometry and its test; `win.rs` `SHAppBarMessage` ABM_NEW/QUERYPOS/SETPOS/REMOVE; `place_watch`; the app bar is removed on close and quit; harness `liveDocked`, `liveMini`). Shortcut: app bar notifications (another bar, full-screen apps) aren't handled. **Tether blocked**: the watch and the card are separate windows, so a 2 px line between them needs a third click-through window spanning both; with D4 (no tether when docked) the Run link chip already joins them. **B12 "Open the answer" after a restart: not built.** Missing: a watch to press it on after a restart (`live.ts` and `_focus_row` know this session's runs only) and a run record with content to open in the reader (run records are content-free; a kept answer has no steps or sources). A kept answer opens from History as a card instead (ADR-022). Rechecked 2026-12-01 with kept answers merged: still doesn't, because a watch opens only on a running request and a kept answer has no run behind it (`test_seam_replay.py::test_b12_...`) |
| A8 "Speak answers" (Default / Always / When I talk / Never) and "Watch opens" (When I ask / When it writes / Long requests) in the tray (+ check 439) | cd81fed | built (`display.ts` keeps both on this PC; `speak` frame → `frames.py` sets `speech_replies`, "Default" restores config.yaml's, no voice in config stays off; the watch opens once per request from the 1 s tick, `display.watchOpens`) |
| A3 hold during calls, behind `explore.hold_during_calls` (off by default) (+ check 441) | 7ab2b70; review fixes on `claude/a3-review-fixes` (3e68871, bc5b9a1, bc0a6e8, 3f29fc3, 2cdee31, ffac4d2, 6463761, 7f0fc4f, f7cf512, 537b490) | built (overlay side on `claude/a3-overlay-8654b0`, check 473). `swift/calls.py` (the spike's detector: a running call app holds the mic, or Windows says presenting; 2 s poll, 5 s hysteresis) → `Lifecycle.set_call` → the away hold (`hold_cards(away or in_call)`; freed at the end of a call unless away). Cards hidden with countdowns stopped, speech and due notices held, shown after (`notify_due`). **Overlay side built:** `overlay/src/calls.ts` (pure) and `main.ts` `drawHold`/`onCallEnd`: while `presence.call` the stack is not drawn (so a held card can't be opened), and the orb wears a read-only moon pill "Holding N till your call ends" with an amber Badge · OK when a held card needs an OK; when the call ends the backend sends `call.end` (`lifecycle.set_call`, after the cards are released and presence says so) and the overlay draws one digest card "While you were in your call · N min" of what still waits, an OK marked and listed first for "Go through them", each row opening as a normal card (`stack.action` open). The released OK comes back as the front card as after away, so the digest lists only what else waited; never over a request, and not while away. Proved: `overlay/tests/calls.test.ts`, `tests/unit/test_calls_screen.py` (seam), harness `holdPill`, `holdQuiet`, `callDigest` captured dark and light. **Not verified:** a real call, the real window, a shared screen (whether the pill is captured). **Needs review by someone other than its author:** a held card is never opened or approved while held (the stack is hidden, the pill has no click) and the digest never approves. The digest shortcut: a digest is not redrawn if a request is in front when the call ends (the stack still lists it). Only `call.end` is new on the wire. **Needs review by someone other than its author** (presence/approval-adjacent: nothing is approved by the hold, and hands-free listening rules are untouched, but the hold also runs `dialogue.forget()` as away does). Only an idle PC was measured; plain window shares go undetected. **Review (rejected as it stood) fixed, findings 1-10:** a card that comes to the front during a call is held at once (1, partial: result and notice cards are still drawn, no hold exists for them); Store apps (new Teams…) count by their running package folder (2); the tray says "Holding · You're on a call" (`presence.call`) and a key opened over 4 h ago doesn't hold (3); opening the held card from the stack shows it until the next call (4); a failing hold doesn't end detection (5); the probe runs off the loop (6); forget only when the hold begins (7); exact exe names (8); a failing probe logs once (9); records say held_call (10). **Second review (RCS-01..06, `claude/review-calls-sender-0c940a`) rejected it for RCS-01; fixed on `claude/fix-rcs-calls-44cb48`:** RCS-01 (critical, **partial**): a named voice yes ("Swift, yes", "Hey Swift, approve") approved a card the away or call hold had hidden, because `_answer_text` never passed `in_front`; it does now, so no voice approves a held card (the away hold had the same hole); but a card not drawn on screen, with no hold, is still approved by a named yes. RCS-04 (partial, safeguard): a hung call probe is given up on after 10 s, the last state kept, no second probe started; one that hangs during a call still keeps the hold on. **Left for the owner (xfail kept):** RCS-02 (a call over 4 h stops holding; the 4 h limit guards against a crashed app's stale key), RCS-03 (the due chime sounds during a hold), RCS-05 (result and notice cards still drawn during a call). **Needs a re-review by someone other than the fix's author** (RCS-01 is a product-rule fix); do not turn on `explore.hold_during_calls` before it; still no live call tried. **Re-review (RCR-01..10, `claude/elegant-lederberg-5b0d22`) accepted RCS-01's fix as a safeguard only; fixed on `claude/fix-rcr-onscreen-53714a`:** `onscreen.card` is the one place that says a card is on screen and in front (the open confirm, drawn per `Drawn`, not held, not locked, the words begun after it came into view), asked by the hands-free, hotkey, typed, debug and click doors (RCR-01, 02, 03, 06, root); `Drawn` alone owns seen, by frame (RCR-09, root); `intake.approves` needs `in_front` (RCR-10) and the correction offer takes no yes while held or locked (RCR-05, root); the refusal says why (RCR-07, partial: no bring forward); a hold clears the noisy-room "say it again" (RCR-08, root). RCS-01 now fixed. **Owner's decisions, unchanged:** RCR-04 (an unnamed "no" on a hidden card; reviewer: treat it as not there) and whether the hotkey may approve while listening is paused (lifecycle.py allows it; CLAUDE.md says not paused). Check 472. **Needs a re-review by someone other than its author**; no real overlay, lock or call tried |

Group 1 is done (B5, B7, B14, B4, B6, "ask me about everything"; A2 blocked). Group 2 is done (§8.1, §8.3, B13, A1,
A6, A8, B9; "Removes", answers after a restart, the tether and B12 after a restart blocked). `session.py` is at its
ratchet (4980): nothing more goes into it.

Merged here on 2026-11-18 at the owner's word: group 5 (A10, A11, A13 behind switches, `claude/upbeat-poincare-d02e4a`,
8f8cee0) and group 4 (the A3 call-detector spike, `claude/charming-neumann-94e5d2`, 34da4b1). On the merged tree:
Python 2421 passed (1 skipped, 31 xfailed), overlay tsc clean and 180 tests, Rust 46, routing parity 413/423. Group 3
(modes study §1/§2) is not merged: nothing committed on `claude/frosty-rhodes-8ed251` yet.

## B3 (grayscale)

Captured in headless Edge with `grayscale(1)`: OK (light band, shield, "Needs your OK"), Waiting (tag pill, 5 px
ring), Working (spinner, "Working", m:ss, steps), Stopped (one-line row, square mark), Failed ("!" disc, "Failed",
full card), Due (bell, "Due · now", 1 px accent border and 5 px ring: D8's default). Each pair the spec names differs
in at least two ways that survive grayscale (band or tag or row, mark shape, the word). No change needed.

## Where it is now

Stopped here (a natural end, not a credit stop): everything below is not built and recorded as such.

## Left, in the README's order

1. **F8:** owner check 414 written. No `AllowSetForegroundWindow` change unless it fails.
2. **Step B, what's left:** a rule-by-rule cull of old `styles.css` rules Halo's later rules override (needs before
   and after captures of every state). Stack section labels (RUNNING, EARLIER TODAY) wait for A1.
3. **B-items, partial parts** (each commit says what it lacks): §8.1 "Runs in"/"Removes" rows (not on the confirm
   frame); §8.3 "Try again from step N" and a Failed card moving to the stack after 10 min (D9); §8.4 a sender for
   scheduled/watching errors; B5 node-boundary cuts and "Show all · 11 rows"; B7 tail ordering and the deck moving
   160 ms after a drain; B14 Edge · Timer, the stack RUNNING row with Cancel, voice "done"/"5 more", "Done: Tea
   timer"; B4 D7 (charts have no pick) and the fallback line; B13 Open / Show in folder / double-click (path from the
   file system) and reader arrow keys; B6 step counts and the console line; B9 docked and mini placements (a Windows
   app bar), the tether, B12 "Open the answer" from the run record after a restart.
4. **Modes study:** §3 built. **§1 learned trust and §2 the plan card not built**: both are product-rule work (one
   lowers an approval level and adds an offer card; the other adds `propose_plan` and grants used in order) and
   deserve their own session and review. Also not built for §3: the tray's "Asking about everything" status and
   "Stop asking" item, the line on the gateway's own cards.
5. **A-ideas:** the "Do next" list is done except A7 and A3: A5, A6 (partial: captions don't yet turn on by
   themselves when the sound is muted or Windows captions are on, since Swift reads neither), A9, A4, A1, A2, A8.
   **A7** built after the owner's approval: its hotkey opens the text box on the card's buttons, so it stays the text
   box's exception (CLAUDE.md unchanged; action-authority.md and the B8 README say how). **A3** hold during calls built behind `explore.hold_during_calls` (see its row).
   Explore: A12 built (out of the README's order, before A5; nothing depended on it), behind `explore.orb_glance`,
   off by default. **A10, A11, A13 not built**, by instruction; their off-by-default switches are already in
   `config.yaml explore`.
6. **The live loop on the real window** (`docs/testing/live-ui-loop.md`: the isolated test build, `seq.mjs`) was not
   run. What ran instead, in headless Edge against the dev harness (no backend): grayscale (B3), reduced motion
   (B7), forced colours (every new part), the confirm fit in a short window at 1.5× (§8.6), the orb's position at
   three anchors (§8.5), and captures of every new state in dark and light.
7. STT corrections (`claude/stt-corrections`): left alone as asked.

## New owner checks (provisional ids, `plan.py --renumber` at merge)

414 F8 the text box gets the keyboard · -2 F1-F4 a lapsed OK · -3 F6/F7 "stop" · -4 every surface
(board 9) · -5 D10 "Swift is ready" · -6 B5 grow and Show all · -7 B7 motion · -8 B14 timer on the orb, +5 min · -9
"ask me about everything" · -10 A12 orb glance · -11 A9, A4, A5 · -12 A6 captions · -13 A1 earlier today · -14 A2 follow-up · -15 A8 how
Swift shows things · -16 A7 keyboard entry. Report lines (LOOK) and ledger areas are in.

## Harness states added

stackPile, stackOpen (one click), typeFollow, typeKeyed, typeFix, trayListening (pane.html), noticeReady,
noticeRunning, noticeHoldToTalk, noticeNotCaught, problemStarting, problemReconnecting, problemRestarting,
problemStopped, problemCantRestart, problemHotkey, followup, confirmAgain, failedScheduled, cardCapped,
cardExpanded, timerOrb, timerTwo, timerDue (+5 min), treeCard, pinned, caveat, capsuleCaptions, stackRecent,
followupThread, trayDisplay (pane.html). Harness without `?port=` now draws
design states (a stand-in socket); `?explore=1` turns the glance on.

## Review flags (product-rule fixes: another author must review)

- **F1** (a lapsed OK and the front), **F2** (no OK brought forward without the owner), **F6** and **F7** ("stop"
  before a run and with nothing running) change confirm and stop behaviour.
- **"Ask me about everything"** (64dd679) changes where cards are decided (gateway, system lane, step grants). The gaps branch adds its tray item (turns it off only) and the gateway's `because=` line (display only, never in the digest).
- B14 added `timers`/`due.snooze` frames and `due.snooze` sets timers from Swift's own items: worth a second look.
- A5 gives the worker a new tool (`add_caveat`); what it says shows on Done cards, marked as the worker's.
- A12 makes the idle orb take the pointer, only when `explore.orb_glance` is on.
- **b3721d3**: "ask me about everything" off only by speech; fails closed. **373e932**: typed text then Enter never
  presses a card button (a race between the pane and the main window). Both product-rule fixes.
- Seen, not changed (806a75d): the backend accepts a `confirm.reply` for an OK in the stack, off screen; the overlay
  can only send one for a card it shows.
- Not changed, worth a decision: memory facts ("remember that …") typed in the text box are still stored as `said`;
  only the asking setting now records `typed`.
- **A7** (943d42e) is a focus-rule change: a hotkey opens the text box, ring on the text. Tested by
  `overlay/tests/focus.test.ts`.
- A6 and A1 add optional fields to existing frames (`speech.text`, `stack.recent`); captions and "ask me about
  everything" are kept as records in the memory store (keys `captions-on`, `asking-everything`), left out of
  "what do you know about me".
- The new capability permission `core:app:allow-version` (read-only, for D10) should be looked at too.

## Tests at the stopping point (373e932 + this file)

- Python: 2397 passed, 1 skipped, 31 xfailed, 0 failed (full suite).
- Overlay: `tsc --noEmit` clean; `npm test` 172 tests, 170 pass, 0 fail (2 known "todo" findings).
- Rust (`cargo test`): 41 passed.
- Vite production build: OK.
- Routing parity: 413/423, the same ten web misses as before this branch.
- `grep -rE "data-look|VITE_SWIFT_LOOK|look=halo" overlay` (excluding `node_modules`, `target` and the git-ignored,
  stale `dist`): nothing.

## A full run that failed test_example_file_is_valid (checked 2026-11-18)

The orchestrator's full Python run "on 0e4112b" ended 1 failed: `tests/unit/test_settings.py::test_example_file_is_valid`,
passing on its own. Cause (reproduced): that run used this worktree while A7 was being written. The run imports
`swift.settings` at collection; minutes later the test reads `config.example.yaml`, which by then had A7's
`hotkeys.card` line, which 0e4112b's `Settings` forbids (`extra="forbid"`): `SettingsError: config.example.yaml:
hotkeys.card: Extra inputs are not permitted`. 0e4112b's settings with 0e4112b's example pass; HEAD's pair passes; the
full suite at 943d42e passed (2391). No code fix: don't run the suite in a worktree another session is editing.

## Notes for whoever picks it up

- Harness design captures: run the harness **without** `?port=` (the live debug backend re-sends an empty stack and
  wipes an injected one). A headless-Edge CDP capture script is easy to rebuild: navigate to
  `dev/harness.html?theme=…`, call `__design(name)`, then `Page.captureScreenshot`. `dev/pane.html?label=…&state=…`
  does the same for panes.
- `session.py` is at its line ratchet (4985). Put new backend logic in small modules, as `stops.py` does.

## The continue branch (`claude/halo-b8-continue-7f85db`, from d85065b)

| Item | Commit | Kind |
|---|---|---|
| Modes §1 learned trust: built in 6a7ff23 and cc236cf, then **removed** (both reverted) after an independent review rejected it; the owner agreed on 2026-11-18. Owner check halo-b8-continue-7f85db-1 withdrawn with it. What would have to change before it comes back: `modes-study.md` §1, "Removed 2026-11-18" | reverted | removed; nothing in the code lowers a level now |

Started as their own sessions (each reports on its own branch): A3 hold during calls (`halo-a3-calls`), the live
loop and styles cull (`halo-live-cull`), the plan card (`halo-plan-card`), §8.4 sender (`halo-84-sender`).

## Live loop on the real window (2026-11-18, branch claude/optimistic-mahavira-48764b)

Run per `docs/testing/live-ui-loop.md`: a fresh isolated test build (own identifier, `C:\st\t2`, UI from `vite` on
**1432** because a leftover vite from the b4-compare worktree held 1431; the owner's 1420 was never touched), the
debug backend with fakes and test hotkeys, `seq.mjs messy,conflict,repeat,timeout,hotkeys,engine`.
`live.mjs` now reads `SWIFT_UI_PORT` and `SWIFT_TEST_EXE` (defaults unchanged).

- **Result:** 27 of 28 steps ok. Messy, conflict (one `confirm.reply` from a real double click), repeat (three same
  questions fold to one "×3" row), timeout (the lapsed OK frees the front, a new question answers), hotkeys (taps over
  a card never approve; the overlay never took focus). No page errors.
- **Not ok:** `repeat · real click: Close, twice` ("no Close on screen"): a "stop" said while the scripted run was in
  *listening* left no Stopped card (LL-01, open, unproven for a real request; not a blocker).
- **Engine step:** only meaningful when the backend runs with the config path `%TEMP%\swift-test\config.yaml`
  (the step kills by that path). Done that way, the overlay shows "Reconnecting to Swift…" and stays there: the test
  copy has no backend supervisor (LL-02, a doc/driver gap, not a product bug).
- **Not walked on the real window:** the per-state B8 list in `03-verify.md` §3 (stack, tray, timer, watch, reader...)
  was seen only in the harness (the cull captures below, 107 views a theme). B5 expand, B14 timer-due and the grayscale,
  reduced-motion, forced-colours and 150% passes were not run. Real speech stays an owner check.

## Step B cull of `overlay/src/styles.css`

One batch, one commit: **115 declarations removed** (about 97 lines), plus the rules they left empty. The rule that
picks them is static, so the cascade can't change. A declaration goes only when every selector in its rule is set,
for the same property and in the same `@media` context, by one of two later rules: an identical one, or the same
selector prefixed with `#stage`. The `#stage` form has higher specificity, and every overlay element sits inside
`main#stage` in `index.html` and `pane.html`. `!important` on the old declaration keeps it.

The pre-Halo `.btn`, `.card`, `.capsule[data-p=…]`, confirm, `.band`, `.facts`, `.mail-body`, `.q-pill`, `.edge`
and `.live` sizes and borders went this way. The script is outside the repo (`cull.mjs` in the session scratchpad).
A further cull, of rules that only partly overlap, needs someone's judgement.

- `tests/layout.test.ts` asserted the old, overridden capsule sizes (orb 36 px plus `margin: 4px 0`, idle 12 px).
  It now asserts the rules that win: `--orb: 36px` with the orb rule's margin, and Halo's 14 px idle dot with
  `margin: 15px`. The tokens test (`styles.css` carries `tokens.css`) is unchanged and passes.
- **Captures:** headless Edge, with the HEAD tree on 1433 and this tree on 1432, each state driven on both at once.
  That is every `__design` state (90) and every `dev/pane.html` view (17), in dark and light: 214 views.
  - All 34 pane views are pixel-identical.
  - Harness states are pixel-identical in at least one run, or differ only in the 3 px time bar or the working
    spinner's 18 px box. The time bar (y 590, a few to a few hundred pixels) drains between the two shots.
  - Seven states differ more in every run: `answerProjects`, `answerDiagramLong`, `capsuleCantHear`, `capsuleIdle`,
    `deckBehindSpeaking`, `liveResearch` and `liveMini`. A control run with the **same** CSS in both browsers
    (HEAD vs HEAD) shows the same differences: `capsuleCantHear` is 20622 px either way. That is how far each page
    got through a timed scenario, not CSS. `liveMini` also had near-identical pairs (405 px, the spinner) in another
    run. The harness has no frozen clock: under virtual time the scenarios don't run, and every frame comes out blank.
- **Not covered:**
  - The six anchors: only the default anchor was captured.
  - Reduced motion and forced colours: those `@media` blocks were only culled against rules in the same block.
  - The real overlay window after the cull.
  - A whitespace-only tidy after the captures (collapsed spaces after `{`).
- **After the cull:** `tsc --noEmit` is clean, and `npm test` runs 182 tests: 180 pass, 0 fail, 2 todo.
  Label: **root** (dead-code removal, no behaviour change intended).
