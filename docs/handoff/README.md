# Swift: handoff (updated 2026-12-03)

Read this first when picking Swift up in a new session or account. The map of every other document is [`docs/README.md`](../README.md); decisions already taken are listed in [`docs/decisions/log.md`](../decisions/log.md). It holds everything still open: what's built, what's left, what the owner must run and decide, and in what order. The working rules are in [`CLAUDE.md`](../../CLAUDE.md).

## In one minute

- **The direction changed on 2026-12-03: Vision v3.** Francis accepted all six decisions in
  [`vision-v3.md`](../product/vision-v3.md) §10. Swift becomes an adaptive layer over Windows: the adaptation loop
  (module 3, the presentation policy, and module 6, the adaptation log) is built first; voice-native, not
  voice-only; the measure is use on 5 of 7 days for 4 weeks, with two guard rails. The order is §4 below.
- **Branches:** `main` stays today's Swift (v2) and gets only fixes from the core-path campaign. v3 work goes on
  branches off **`v3`** (pushed to GitHub), each reviewed in a pull request into `v3`. Today's v2 is backed up as
  `backup/v2-2026-12-03` on GitHub. Pushing any branch but `main` is allowed (`CLAUDE.md`).
- **The freeze, until step 5 is merged into `v3`:** no findings work below high (blockers to daily use still
  fixed), no new owner checks except the 22 core-path ones, no new explorations except module 3's design.

The rest of this section is the state as of 2026-11-25:

- **The code is well ahead of what's been checked on the real PC.** Most fixes since 2026-11-13 are merged and waiting for their owner checks (`ROADMAP.md`'s "Next up": every re-run group is at 0 passed, mostly because the code changed after it failed). The owner's runs so far: 2026-11-13 (two), 2026-11-14 (both PCs) and 2026-11-18 22:03 to 00:26 (checks 1–4 passed; its items drove the 2026-11-24 merges).
- **Daily use started on 2026-11-13** (usage report, 2026-11-25): 227 requests on 8 days, much of it testing; answered by Swift 24%, done cleanly 65%, agent p50 12.4 s, $1.57. The weekly report hasn't been pasted yet.
- **Halo is Swift's only look** (ADR-019 §10, merged 2026-11-18): no switch, no `VITE_SWIFT_LOOK`. The Halo B8 build is merged (`docs/handoff/halo-b8/PROGRESS.md`), and so are pins, History, Expand/Minimize and the stack's Cancel (2026-11-24, ADR-018 §6a, ADR-019 §11).
- **The foundation decisions** (accepted 2026-11-15): 1–6, 8 and 10 are built, owner checks not run; 7 (deleting) and 9 (paying) apply when W2 file tools and C2 are built ([`action-authority.md`](../product/action-authority.md) §5).
- **Merged 2026-11-25:** IA-01 phases 0–4 (a system action asked for in other words gets Swift's own question instead of dead-ending; [`intent-architecture.md`](../explorations/intent-architecture.md)) and the executor fixes EX-01 to EX-04.
- **The groundwork is half built** (v2's groundwork; the rest is now part of v3 step 5, §4): run records, the memory store, `WorkerTask` and the step grant are in; the `session.py` split, settings in Swift's own store (product-direction §6.3), quiet modes and B-05 are not.
- **The Deck's Step 1 is on `main` (merged 2026-11-07); its checks haven't passed yet** ([ADR-018](../decisions/ADR-018-the-deck.md) §4.1). Whether to keep it is still the owner's call (it adds more lines than it removes).
- **Seen in `swift.log` on 2026-11-25:** "local classifier unavailable": the local classifier didn't load on this PC, so keywords set demand and Swift makes none of IA-01's guesses (sound-alikes like "wafer" still ask). Cause not checked.
- **Next (superseded by §4 on 2026-12-03):** a test campaign (`/campaign`, [`strategy.md`](../testing/strategy.md) §4.1, merged 2026-11-25): one build, one check at a time, a pass retires the check, ideas go to an inbox instead of becoming checks. Until it starts: run the "Run these first" list and paste the report, keep using Swift daily, paste the weekly usage report (§3).

- **§6 lists the work that isn't on `main` yet.** Every session reads §6 before it starts, and adds its own branch there. `plan.py --next-id` gives a new owner check its id.

- **Three workstreams** (owner, 2026-11-13): task orchestration and state, adaptive UI and UX, agent autonomy. Every item from the owner's run, with its checks and what's known, is in [`workstreams.md`](workstreams.md); `roadmap.md` tracks them.
- **The owner's plan for the coming weeks** is [`roadmap.md`](roadmap.md). Its live version, with where each step stands and the problems in the logs, is `ROADMAP.md` at the top of the Swift folder, written by `spikes/owner_checks/roadmap.py`.

## 1. Where things stand

**Local `main`** (not pushed anywhere) has all of this:

| Area | What | Where it's described |
|---|---|---|
| Lanes | Fast local answers, the system lane (timers, volume, display, radios, windows…), the light model lane, workflows, the agent | ADR-007 §10, ADR-016 §13–14 |
| Speech | Local speech-to-text (parakeet), wake listening, the room-relative noise gate, Swift speaks (Windows voices) | `docs/stt-*.md`, ADR-016 §15 |
| Actions | Gateway with confirm cards and undo; calendar (look, change, cancel, Meet links); Gmail drafts written as the owner; Google Contacts | ADR-010, ADR-011 |
| Attention | Up to 3 requests at once, presence, held cards, the waiting stack, typing to Swift | ADR-013, ADR-014, ADR-015 |
| Overlay | Halo, the only look since 2026-11-18 (glass cards growing from the orb, dark and light, the tray panel, pause listening, the watch as a monitor, docked or mini); the Deck; pins, History, Expand/Minimize (2026-11-24) | ADR-019 §10–11, ADR-018, `docs/design/halo-system/`, `docs/handoff/halo-b8/` |
| Dialogue | Swift asks for what's missing, the question card, carry-over, end of speech | ADR-016 §16 |
| Recordings | Saved recordings that improve hearing (7-day loop) | `src/swift/stt/recordings.py`, [`privacy.md`](../security/privacy.md) |
| Sign-ins | Google's and Claude Code's sign-ins checked at start-up, daily and when refused, with a card to sign in again | `swift/signin.py`, owner checks 120–123 |
| Confirming | Swift's own "Turn off Wi-Fi?" is a Yes/No card; a plain "yes" or a click works only while it's on screen | §5, owner checks 128–131, 163–164 |
| Offline | An agent request is answered at once with what still works; "turn it back on" follows the last switch | `swift/network.py`, owner checks 132–134, 150–153 |
| Seams audit | One window per question, what's on screen resent on every connection, lane capabilities and a run watchdog, one set of intake rules, the report can say FAIL | [`2026-11-seams-audit.md`](../audit/2026-11-seams-audit.md), owner checks 139–162 |
| Reliability review | Items 1–8 of the review's list (below) | [`2026-11-reliability-audit-review.md`](../audit/2026-11-reliability-audit-review.md) §7 |
| Log privacy | `swift.log`'s interaction line is an allow-list. Failures and denials log a type or a code, tracebacks have no messages, and a recipient's domain stays in the journal. Older lines in `swift.log` are unchanged | Seams audit X-03, X-04, X-05, X-19; owner check 123 |
| Health audit | Every finding from every audit in one register, rechecked against the code, with fresh reviews of the unaudited modules; fixes for HA-CFG-01, HA-HEAR-02, X-02, HA-FAKE-01, HA-FAKE-03, HA-SYS-01, B-10. `test_findings_register.py` keeps the register honest; `test_structure_ratchet.py` stops new package cycles and `session.py` growth | [`2026-11-12-health-audit.md`](../audit/2026-11-12-health-audit.md), [`findings.yaml`](../audit/findings.yaml), owner checks 240–241 |

**The review's items, all committed:**

| Item | What | Commit |
|---|---|---|
| 1 | A plain "yes" answers only the question on screen | `dde1105` |
| 2 | The overlay holds one state, the presenter's | `34b9395` |
| 3 | No lost answers: a question's card ends in order | `b653549` |
| 4 | Report check 149 fails when a due card was sent and not drawn | `6ae9672` |
| 5 | `fragment` refuses hesitations only; the one-word confidence bar is off until measured | `d5fa03f` |
| 6 | A seam test: real backend frames through the real presenter | `2610e71` |
| 7 | Swift's own questions belong to a live request (prototype kept: `session.py` +110, −385) | `79c3318` |
| 8 | A due item is never refused: it waits in the stack | `fdfdb23` |

**Measured on `main` at `08a4310` (2026-11-25):**

| Suite | Result |
|---|---|
| Python | 2,906 passed, 1 failed, 1 skipped, 27 expected failures (open findings). The failure, the noqa gate (79 `noqa`, limit 78, since `6f65cdf`), is fixed in the next commit: that `noqa` was never needed |
| Overlay | 192 tests: 191 passed, 1 todo (HA-UI-05, an open finding); `tsc` clean |
| Rust, routing parity | Not rerun; at the B8 merge (2026-11-18): Rust 46 passed, parity 413/423 (the 10 misses are the web lane) |

**Limit of these tests:** the seam test reaches the real presenter and the Deck's order but not the DOM or Tauri, and it replays one way only (`test_seam_replay.py`). The harness now draws other requests as the app does, so frames replayed there show the same edges, but it still has no pane windows. Green tests have coexisted with bad days on the real PC before.

## 2. What's open in the code

No work is in progress on `main`. These are the known problems, most serious first.

### Product-rule and safety gaps

X-17, X-07, X-18, X-01 and X-08 are fixed (2026-11-07 and 2026-11-10), each reviewed by someone other than its author. What each left is in its audit entry. Owner checks 183–184 and 212–215 cover them on the real PC.

- **X-08's window:** an approved email waits 5 seconds ("Say “stop” to keep it"). A stop then keeps it; after that it goes. Unproven on screen: whether "You stopped it in time" shows over the run's "Cancelled" card (check 215).
- **X-01's limits:** only the word right after the searched name is compared, so "Chianu Francis" isn't caught. A surname that is also a common word ("Francis Will"), or typed lowercase among capitalised words, gets through without asking. Some typed lowercase requests still ask ("email francis budget numbers"). Where Swift can't ask (no `ask_fn`), a guessed contact is still resolved, as before.
- **Path spellings:** this PC's own drive shares (`\\localhost\c$`) and `\\?\C:\…` now get the same never-read verdict as `C:\…`. So do C:'s volume GUID (`\\?\Volume{…}\…`) and device name (`\\?\GLOBALROOT\Device\HarddiskVolumeN\…`), which `realpath` resolved to `\\?\C:\…`. Until 2026-11-14 that slipped past the list: Swift's own log got a card, not a refusal. A volume spelling that can't be resolved (WinError 6 or 1005) used to raise out of `verdict`. The CLI then got an error, not an answer, with no card and no log line. Now it is refused (`never`). The device number differs per PC (C: is `HarddiskVolume4` on the second PC), so tests look it up. Both fixes touch the never-read rule and wait for a review by someone who didn't write them. On the second PC, `\\127.0.0.2\c$` (WinError 1231) and `\\<PC>.local\c$` (1326) raised the same way and are now refused. A Read of another computer's share that fails to resolve (offline, wrong sign-in) is refused too. It used to fail as an error. The refusal says the place "holds sign-ins, keys or other secrets", which is wrong for a NAS. Unproven: whether the CLI's Read tool opens `\\?\Volume{…}` paths at all.
- **A flaky test:** `test_parked.py::test_finish_the_named_task` fails about one run in three, alone or in the full suite. Nothing changed on 2026-11-10 touches it.

The X-05 entry in the audit lists what that fix left: `workflow skipped` can quote a workflow file, `redact` doesn't recognise a bare `sk-ant-…` key, the backend's stderr is unchecked, and a failed action's text is kept nowhere on disk.

**What a separate review found:** on X-05, each of the first three rounds caught a real fault, two of them added by the follow-up commit under review. X-17 went the same way: the first two rounds each blocked it (agent text could pass for Swift's own, first by quotes, then by a wrapped row), and the third passed it. Keep sending product-rule fixes, and their follow-ups, to a reviewer who didn't write them.

**What X-17's review left, all low:**

- Dropping the "Blocked" note: an approved call to another file also counts as working around a refused one, and it counts when approved rather than when it succeeds. It needs the agent to misreport, and nothing unapproved is written. The fix is to match on the path and clear on a successful result.
- The file name in a card's title is still the agent's text, unmarked. The marked path is below it.
- Lines of U+2800 aren't collapsed as blank. A card reopened after a hold may start at the top.
- The generic card for other tools still shows 60–300 characters. The default `confirm_tools` don't reach it.
- Not seen on the real PC: the mouse wheel on the card and the "More below" sign hiding itself as you scroll. The Claude browser pane was hidden, so it drew no frames. Owner check 183 covers both.

### The owner's runs of 2026-11-13

Two runs (10:05–11:05 and 13:37–15:20) found most of what is now tracked as the three workstreams. Each item's
current state is in [`workstreams.md`](workstreams.md); the day's diagnosis, with times and causes as first proven, is
[`2026-11-13-owner-runs.md`](../archive/2026-11-13-owner-runs.md). Two things from it to keep in mind: two emails were
really sent during the 10:05 run (both approved by a click), and check 213 showed the never-read rule covered Read,
Glob and Grep only (X-20, safeguard merged; the root fix is a shell that can't open those folders).

### Root causes still open

- **The overlay can still refuse a frame silently.** `presenter.ts:273–277` declines frames and the backend isn't told. Only due cards have an acknowledgement. Frames also go out through two doors (`_send`, `_raw_send`) and fire-and-forget tasks, and each countdown runs on both sides (T-08). The planned fix is review item 9, in §4.
- **Speech acceptance is tuned incident by incident.** The review's M4 counts eight commits with no proven cause. The improvement pass now reports a sentence that was right and went wrong (W-03, merged 2026-11-13), on the owner's own test set. The read and noisy corpora are checked by `eval/stt/gate.py` (merged 2026-11-13), to run before and after any change to speech recognition. Unsafe word fixes can still be proposed (W-01, W-02). Saying "no" over Swift's voice has four failing tests (V-02). A misheard single word reaches the agent again until a bar is scored on saved clips (item 5).
- **`session.py` is 4,965 lines** (2026-11-25), up from 4,401 when the split was agreed; `test_structure_ratchet.py` stops it growing. New work goes in small modules.

### Not understood yet

Say "unproven" about these until they're reproduced:

- **Wake reliability after idle:** three rounds of fixes, no proven cause. The `short_wake` counter in the "wake listening" log line shows how often the short "Hey Swift" rule fires.
- **Gmail "couldn't put the cursor in the body":** comes from a focus check in `desktop/windows.py`. Not investigated.
- **False-wake rate:** not measured.
- **B-05:** the first request after start is 8–25 s slower. Not rechecked.

### The rest of the seams register

Details are in the register, [`2026-11-seams-audit.md`](../audit/2026-11-seams-audit.md) §3. Findings there with no "fixed" mark are open, except as noted here. Those without a test or code reference above weren't rechecked on 2026-11-06.

- **Timers and state:** T-04 and T-05 (expected-failure tests), T-09, T-10, T-12.
- **Overlay:** O-03 (todo test), O-09 to O-14. O-04's card scroll landed in `ab09f51`; confirm with owner check 137.
- **Speech:** V-03, V-04, W-04 to W-07.
- **Routing and measurement:** R-07 (the light lane; 0% of requests in the usage report), R-08, R-09, R-10, Q-02 (partly addressed by the seam test), Q-03.
- **Executors and privacy:** X-02, X-06, X-09, X-11, X-13, X-14.
- **Not done from S1 and S2:** the heartbeat (H-06), and an aside question during a lane question still ending it (the rest of D-02; since `79c3318` it goes to the stack).

## 3. What the owner runs next

The owner tests on the real PC with [`docs/testing/owner-checks.md`](../testing/owner-checks.md), then pastes the report.

1. Restart Swift: Tray → Quit Swift, then in `overlay`:
   ```bash
   npm run tauri dev
   ```
2. Note the time, and run the **"Run these first"** list at the top of `owner-checks-status.md`. `spikes/owner_checks/plan.py` works it out from every result so far and what changed in the code since: checks that failed and have changed come first, then new checks for product rules. Its "Where every check stands" section says what is verified, stale, failing, or never run, and what the open branches will change.
3. Paste the report:
   ```bash
   uv run python spikes/owner_checks/report.py --since HH:MM
   ```
   The next session records it (`plan.py --record`, `CLAUDE.md`), then diagnoses it against `%LOCALAPPDATA%\Swift\logs\swift.log` and fixes what failed, using the rules in `CLAUDE.md`: prove the cause first, one finding per commit.
4. **Then use Swift for real, every day, for two weeks:** the requests you'd make anyway, not test phrases. Once a week, paste the usage report (counts only, nothing you said), with the date you started:
   ```bash
   uv run python spikes/usage/report.py --since YYYY-MM-DD
   ```
   Add `--exclude YYYY-MM-DD` for a day spent testing; the report flags days with over 100 requests.
   - From a Claude Code session, the sandbox shows an old copy of `%LOCALAPPDATA%\Swift`. Pass `--interactions //localhost/c$/Users/frchi/AppData/Local/Swift/interactions.jsonl` to read the real log.
   - **So far (2026-10-29 to 11-06):** 150 requests on 4 days, 38% answered by Swift, 0% by the light model, 69% done cleanly, agent p50 22.0 s, $0.82. Most of this is testing. Targets are in product-direction §9.

**The rest of the checks** (50–165) stay in the file. Run a section when its area misbehaves or changes; a full pass waits: under the freeze, only the 22 core-path checks run (§4). Notes for those sections:
- **110–116:** remove `save_audio: true` first.
- **120–123:** in Google Cloud Console → Google Auth Platform → Audience, **publish the app** (In production, unverified), if that hasn't been done. In Testing, Google ends the sign-in every 7 days.
- **ADR-016 A2** isn't in the checks file: "turn off Bluetooth" → yes → "undo that"; "turn on airplane mode" → no; "turn on do not disturb"; "turn the volume down and write a haiku about tea".

## 4. The order of work

**Set on 2026-12-03 by Vision v3** ([`vision-v3.md`](../product/vision-v3.md) §9, which explains each step). It
replaces the v2 order of 2026-11-06 (product-direction §8). Every item that order planned is mapped onto v3 in
`vision-v3.md` §8, with when it comes back and why not now; nothing is dropped. The old §4 text is in git history
(`git show 68fbba58:docs/handoff/README.md`).

1. **Adopt the vision and the push rule:** done 2026-12-03.
2. **Core-path campaign on `main`:** the 22 checks in `vision-v3.md`'s appendix, in one or two sittings, with
   `/campaign`. Done 2026-12-03 (campaign-1: 21 checks, 15 passed, 2 rough, 3 failed, 1 blocked).
3. **Fix what it finds on `main`:** critical and high only, one finding per commit. Merge those fixes into `v3`. **This is next.** The campaign's
   high findings, in order: CAMP1-01 and CAMP1-02 (Gmail compose doesn't fill from another Edge tab, slow, breaks
   when the mouse moves), then FD-01 (a held "yes" doesn't answer Swift's question; raised to high). Its medium and
   low findings (CAMP1-03 to 09, GLANCE-01, HIST-01) wait, or go if v3 replaces those surfaces.
4. **Design module 3** (a few days): the interaction layer's nine decisions
   ([`interaction-layer.md`](../explorations/interaction-layer.md)), the facets, the first plain rules, and the
   adaptation-decision class. Also the ADRs for decisions 4a-4c (I8 for all sensing, the adaptation class, learning
   presentation from overrides), each with a second reviewer. This is the one new design document allowed.
   **Drafted 2026-12-05 (PR into `v3`):** [`module-3-presentation-policy.md`](../design/module-3-presentation-policy.md)
   and ADR-024 to ADR-026 (Proposed); Francis's decisions D1-D11 are at the end of the design. **Revised
   2026-12-06** from his architecture questions (who started it first, R1b, the sharing rule, timing by score, the
   Why? button and Why page, ADR-024 and ADR-025 rewritten); what doesn't belong in module 3 (system shape, window
   experiment, Space, screen awareness, watchers and mail, build order) is in
   [`v3-architecture-direction.md`](../design/v3-architecture-direction.md).
5. **On `v3`, build modules 3 and 6** (2 to 3 weeks): one presentation-policy owner outside `session.py`
   (`TAKES_FRONT`, the shrink, due timing, call holds and the anchor move into it); `intake.approves` asks it
   "shown and present?" instead of taking `in_front=`; the adaptation log and a weekly report; built-in comparisons
   of an offer's deadline and lifetime. Quiet modes, call detection, settings in Swift's own store and the
   `session.py` split happen here, as part of the same work.
6. **Use `v3` daily** as soon as step 5 runs, and watch the measure.
7. **Modules 1 and 2:** the context snapshot, activity with confidence, presentation preferences from overrides.
   Then the modes grow.
8. **Learn within bounds** after about a month of log data.
9. **Then content:** watchers, recipes, file tools, C9, in the order the log shows you need them (watchers and file
   tools not before 2027-03-01 unless module 3 runs sooner).

**`v3` becomes `main`** when it does everything the core path does and the measure holds on it. Francis decides when.

**The test for all of this** (`vision-v3.md` §6): Swift used on at least 5 of 7 days for 4 weeks running (a day
counts only if Francis started a request; testing excluded; baseline about 3.5 of 7 on 2026-12-03). Guard rails:
unwanted interruptions per day and manual overrides per day, both falling.

## 5. Decisions waiting on the owner

**Open from the Deck's Step 1** (ADR-018 §4.1):

| Decision | Why it's open | Recommendation |
|---|---|---|
| Keep Step 1? | It adds more than it removes (+948, −366 in source, overlay and Rust), which `CLAUDE.md` asks the owner to weigh for a structural step | Keep it if 168 and 173 feel right on the real screen; the one-window spike is where the deletions would come from |

**Open from the reliability audits:**

- **Check 13's number:** counting transcription as the prime improves the number and makes nothing faster for the owner. The change was removed; the decision is still the owner's.
- **The short "Hey Swift" rule:** keep or remove once the `short_wake` counter shows how often it fires. It's unproven.
- **The ledger:** was item g of the v2 order; under v3 it's decided in module 3's design (§4 step 4).
- **Older lines in `swift.log`:** lines from before the log fixes still hold words and domains. Log rotation will remove them in time. Deleting them sooner can't be undone.

**Still open from the checks of 2026-11-04:** when Swift speaks and how much; local models for offline questions; the Watch window shrinking (#10, seams O-09); a held card not coming back on screen (#14: fixes landed in S1, so confirm it's gone).

**Answered:**

- **2026-12-03, Vision v3:** all six decisions accepted ([`vision-v3.md`](../product/vision-v3.md) §10): the
  adaptation loop leads; voice-native, not voice-only; the 5-of-7-days measure; I8 for all sensing, the adaptation
  class and learning presentation from overrides (each needs its ADR); the out list as written; the freeze. Also:
  push any branch except `main`.

- **2026-11-18, the owner took each recommendation** (relayed by the orchestrator; code work queued on its own branches,
  one finding per commit):
  - Seams 2: the light lane is turned off until it is retargeted at thread questions, "try again" and small talk, and
    its warm CLI is dropped while it is off (the audit's own fix for R-07).
  - Seams 4: clicking the capsule opens the text box; the hotkey stays.
  - Seams 5: Windows' communications microphone path (echo cancellation) as a trial behind a setting, off by default.
  - Seams 6: answers with "Read more" stay on screen until dismissed.
  - Seams 7: a weekly labelling card for misheard clips; typing the right words labels, never approves.
  - Seams 8: daily use keeps the Vite dev server.
  - X-17: the file-change card limit stays 12,000 characters; Approve works without scrolling to the end (the "More
    below" sign only); a long card's countdown is unchanged.
  - HA-HEAR-01: typing never answers Swift's own "Turn off Wi-Fi?" (typed words never approve). The intake table
    changes to match: a product-rule change, with a failing test first and a review by someone other than its author.
  - HA-UI-01: Esc is taken from other apps only while Swift types into an app or a card waits.
  - OCT-01: test on VS Code first, before choosing a fix.
  - B-10: the provider handoff step becomes generic (names no provider).
  - Halo B8 D1 to D12: the README defaults, exactly.

- A stop during "Sending…" (seams decision 3): an approved email waits 5 seconds, when a stop keeps it; after that it goes, and a stop lets it finish (2026-11-10, X-08).
- Saved recordings: keep 7 days, and only if they serve a purpose.
- B-01 reads: allowed without a card in the working folders, Documents and Downloads.
- Confirming a reversible change: a Yes/No card; a plain spoken "yes" or a click does it, and typing doesn't. Emails, calendar changes and anything that can't be undone still need "Swift, yes" or a click on Approve. Confirmations aren't read aloud (`speech.read_confirms: false`).
- A plain "yes" counts only when the question is on screen (2026-11-05).
- A recipient's domain stays out of `swift.log` and in the journal (2026-11-06, X-19).
- How requests share the screen: the Deck; other requests stop being draggable on their own; a handoff to the corner, with a spike on one large window later (2026-11-06, ADR-018). Building it before the short checks (2026-11-07). A request said beside a working card stays behind it, and a plain "stop" asks which while the one just said is behind (2026-11-07, ADR-018 §4.1).
- "Say yes and I'll send a correction" follows the same rule as a question: only on screen, and typed only with Swift's name (2026-11-07).
- A run with no progress for 90 s ends by itself and stays in the stack (seams decision 1).
- The lane yes/no window is 25 s from the end of Swift's speech (seams decision 9).

**Running on a default** (change any time):

| # | Decision | Default |
|---|---|---|
| 2 | Idle capsule dot: tray option to hide it? | Shown; suggest adding the option |
| 3 | Pause card countdowns after 60 s without input? | No (a card that runs out goes to the stack) |
| 4 | "Show in Word" on long answers? | Later |
| 5 | Timer card with its length and "+5 min" snooze? | Built (B14, 2026-11-18): a running timer on the orb, "+5 min" on its Due card |
| 6 | Question window 20 s (design) or 25 s? | 25 s |
| 7 | Hotkey works while listening is paused? | Yes |
| 8 | Chime when a confirm card appears? | Not yet; suggest yes |
| 9 | "via Claude Code" line on confirm cards? | No |
| 10 | Voice: Windows voices or Piper? | Windows voices; Piper after the listening test (`spikes/tts/voice_test.py`, not run by the owner yet) |
| 11 | When Swift speaks | Never: answers on cards only, apart from "Hello" (`speech.replies: never`, owner 2026-11-07); the tray's "Speak answers" changes it on this PC |
| 12 | Mic opens by itself after Swift asks a question | Yes (Phase C) |
| 13 | Continuous conversation mode | No: one exchange at a time |
| 14 | Power actions | Lock by voice; sleep, restart and shut down only on a card |
| 15 | Music | Whatever player is running (media keys) |

Decisions 2–9 come from `docs/design/swift-overlay/IMPLEMENTATION.md` (owner questions). Decisions 10–15 come from ADR-016 §11.

**Open, needed before the step named:**

| # | Decision | Needed before |
|---|---|---|
| 16 | Messaging apps actually used (WhatsApp, Telegram, Slack, Teams, SMS) | Connectors (ADR-016 E) |
| 17 | Smart home (Home Assistant, Hue, Matter), or out of scope | Connectors |
| 18 | Maps/travel-time API key acceptable? | Travel-time answers |
| 19 | Offline: a local model (Ollama), or local lanes only | Offline (G) |
| 20 | Voice ID enrolment | H |
| 21 | Phone companion (tunnel), or leave it out | H |
| 22 | Which two watchers or nudges first (boss emails, tech news, opportunities, meeting soon, morning brief). Recommended 2026-12-06: **emails from specific people** first ([`v3-architecture-direction.md`](../design/v3-architecture-direction.md) §6b) | Watchers (v3 step 9) |
| 23 | Personal index of mail, calendar and folders (local); which first | ADR-016 §6.1 |
| 24 | ~~Parity target~~: superseded by the product direction (2026-10-28): parity only where daily use asks for it | Answered |
| 25 | A plain privacy statement in settings (AI work in Claude's cloud; speech, system lane and index local) | Step 7 |
| 26 | Screenshots to a cloud model as a fallback (ADR-012 D5). Replaced 2026-12-06 by decision 30 (ADR-024 option b) | See 30 |
| 27 | Other AI providers (Codex, Hermes), and which tasks they'd take | A second worker (Later) |
| 28 | Learning by watching PC use (ADR-011 L3), a strong privacy decision | Never without a yes |
| 29 | Keep Windows first but make the core not depend on Windows, and put provider independence ahead of it? Saved 2026-11-15, not studied: [`cross-platform-readiness.md`](../explorations/cross-platform-readiness.md) | When the owner is ready; not before Swift is stable on Windows |
| 30 | **Attaching a screen image to a cloud request yourself** (ADR-024 §2.5): (a) strict, pixels never leave; or (b) attached by you with a gesture, shown on the card like a file, never automatic, never the agent's choice, never from an excluded app. Recommended (b); a product-rule change, reviewed by someone other than its author | C9 (screen), or any feature that reads an image |
| 31 | **A freeze exception for reading mail on demand** ("reply to Janet" needs Swift to read her thread): the `gmail.readonly` scope (Francis signs in again), a privacy-doc update, and a product-rule review of recipients from a thread ([`v3-architecture-direction.md`](../design/v3-architecture-direction.md) §6a) | Reading mail before step 5 merges; otherwise after it |

## 6. Branches, sessions and folders

**Checked 2026-12-01, after the cleanup** (owner's OK) against `git branch --no-merged main`. Keep this table current: a session that starts a branch adds a row, and the session that merges it removes the row.

| Branch | What | State |
|---|---|---|
| `claude/v3-module3-design-0a0fe5` | Module 3 design and ADR-024 to ADR-026 (docs only), PR into `v3` | Revised 2026-12-06 (direction doc added); waiting for the ADRs' second review and Francis's decisions D1-D11 |
| `v3` | Long-lived branch for Vision v3, cut from `main` at `174cf692` on 2026-12-03; on GitHub | v3 work branches off it and merges back by pull request |
| `backup/v2-2026-12-03` | Today's v2, backed up on GitHub (same commit as `v3`'s start) | Keep; never change it |
| `claude/c9-screen-awareness-design` | C9 screen-awareness design, `docs/design/c9-screen-awareness.md` only (from `3fa5c2eb`, its stale handoff edits dropped); worktree `Swift.worktrees/c9-design-privacy-scope-swift` | Docs only. Not reviewed, not merged |
| `agents/step-0-fix-rcs07-probe-issue` | RCS-07: the call probe retries after a timeout and compares the call stream with the app's start (`calls.py`) | Not reviewed. Parked by the owner (2026-12-01 audit). Under v3, call holds move into module 3 (step 5); rebase onto it then |
| `agents/implement-overlay-capture-exclusion-step1` | Capture-exclusion status passed into call holds; changes the protocol (`ipc`, frames fixture) | Not reviewed. Parked as above; rebase after RCS-07, and it needs a seam check |

**Merged 2026-12-01:** `claude/kept-answers-finish-9541dc` (owner check 484), `claude/rv15-lock-rule-dc2c39` (RV-15, owner check 485), `claude/calls-cards-typing-design-f25560` (calls design). **Bundled, then deleted:** `backup/wake-porcupine-trial-pre-rebase` and `agents/c9-design-privacy-scope-swift`, in `C:\Users\frchi\Documents\Swift-bundles\swift-old-branches-2026-12-01.bundle` (restore with `git fetch <bundle> <branch>:<branch>`).

The branches the 2026-11-25 table listed (tree and tool mapping, SHAPE-02, the IA-01 phase 3 and 4 branches, dazzling-curie, sweet-wu, the typing fixes) no longer exist locally; their work is on `main` (2026-12-01 handoff, [`other-account-2026-12-01.md`](other-account-2026-12-01.md)).

Every branch the 2026-11-18 table listed (Halo B8 and its gaps, the intent architecture, the typed-Enter fix, A12/C9, the docs consolidation, the 11-19 UI fixes, listening feedback, cards and stack) is merged. The merged worktrees under `.claude/worktrees/` were removed on 2026-12-01.

**Cleaned up on 2026-11-15 (owner's OK):** every other local branch and worktree.
- `claude/audit-fixes-google-calendar` and `claude/audit-fixes-recipients` (the second is inside the first) were
  checked fix by fix: every one is on `main` already, brought over on 2026-11-14 (owner checks 350-353), or
  replaced by a stricter fix (recipients by X-02, "not found" by `http_status`, HA-FAKE-01). Deleted locally; their
  copies on origin are untouched.
- Uncommitted work from five 2026-11-14 worktrees is saved as patches, now kept in git in `docs/handoff/saved-wip/`
  (the old `.claude/stale-wip/` folder is gone). Nothing in them needed bringing over. Two are worth knowing about: `serene-sanderson-27dd51.patch` (the next
  `session.py` split step: `Run` into `run.py`, written against an older `session.py`) and
  `sharp-mirzakhani-696281.patch` (an early learned-trust module that keeps trusts in the memory store's settings,
  which OWN-07 removed: the modes build must first decide where trust settings live). The A10 WIP is FD-12.

**Next free owner check number:** `plan.py` prints it, counted across `main` and every open branch (240 on 2026-11-12). When two sessions add checks at the same time, they still say which numbers they took here.

**Docs added to `main` on 2026-11-10**, from branches that were never merged:
- [`2026-11-08-interaction-investigation.md`](../audit/2026-11-08-interaction-investigation.md)
- [`assistant-ux-research.md`](../explorations/assistant-ux-research.md)
- [`2026-11-10-workflow-lifecycle-audit.md`](../audit/2026-11-10-workflow-lifecycle-audit.md). It recommends run records first, which matches v2's groundwork (built).
- The voice listening test script, `spikes/tts/voice_test.py` (decision 10).

**Moved out of the repo:** the old pen-dev pack from `b9ca8c3` is now in `C:\Users\frchi\Documents\Swift-design-screens\pen-dev-handoff-b9ca8c3`. The current pack is `docs/archive/design/pen-dev-handoff/`.
Cleaned up on 2026-11-06 with the owner's OK: every `claude/*` branch and its worktree. `claude/reliability-audit-review` was force-deleted. Its two commits, ending at `43b1273`, added only the review document, which is on `main` unchanged.

Removed on 2026-11-10 with the owner's OK: every merged worktree and branch.

**Kept on purpose:** `mvp/overlay` and `phase0/scaffold` (both merged), and `C:\Users\frchi\Documents\Swift-design-screens` outside the repo (screenshots for the redesign brief).

A session that finishes and merges its work removes its own worktree and branch once the owner agrees:

```bash
git worktree remove <path>
```

```bash
git branch -d <branch>
```
