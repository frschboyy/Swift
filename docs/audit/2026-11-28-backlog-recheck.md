# Backlog recheck, 2026-11-28

The owner asked whether every backlog item is still relevant. Every unfixed finding in
[`findings.yaml`](findings.yaml) (status open, partial, unproven or stale: 201 entries) was rechecked against the
code on branch `claude/recheck-backlog-cbe078` (from integration at 69995de). Each one now ends its note with a
dated line, "Rechecked 2026-11-28, ...", giving the verdict and the file:line or commit behind it. Nothing was
fixed. No new findings were added.

How it was checked:

- **Findings with a strict xfail or todo reproduction (29):** the full suite was run (3488 passed, 36 xfailed),
  and each finding's named test was matched to the xfail list. The overlay todo tests for HA-UI-05 and
  REV-TYPE-04 were run with `node --test`. A few were spot-checked by reading the code too (HA-CFG-03 at
  `backend/__main__.py:574`, HA-CFG-05 at `config/paths.py:37`).
- **The others:** the code each one names was read, or probed with the real router, library and redaction
  functions (for example `rules.route`, `library.match`, `owner_intents`, `redact`, `names.said_otherwise`).
- **Not done:** nothing on the real PC; no live runs; the Rust ignored test (REV-TYPE-03) was not run. This
  worktree has no `overlay/node_modules`, so `typing-usability.test.ts`, which needs esbuild, could not run.

## Counts per verdict

| Verdict | Count | What it means |
|---|---|---|
| Still reproduces, proven by a test | 29 | 27 strict xfails in the Python suite and 2 overlay todo tests still fail |
| Still reproduces, from the code | 117 | file:line cited. Some are partly fixed (below) |
| Fixed by a later commit | 8 | status set to fixed, commit named |
| Superseded or no longer applies | 6 | status stale, with what replaced it |
| Can't tell without the real PC or a replay | 41 | status left as it was, with the reason |
| **Total** | **201** | |

So **146 of 201 are still relevant** (the 29 proven by a test plus the 117 read from the code), **14 no longer
are** (8 fixed and 6 superseded), and **41 can't be judged from the code alone**.

**Fixed by a later commit; the register hadn't caught up (8):**

| Finding | Commit | Evidence |
|---|---|---|
| O-03 (text box not retried after a failed open) | 3fd9551 | its seams-audit test now passes (run here) |
| O-08 (a dropped due card marked shown) | 6aadae9 | the overlay acknowledges what it drew; `drawn.py` |
| PLAN-01 (a Change left the earlier plan's grant in force) | 477ee02, 8795922 | `claude_code.py:901, 936, 922, 954, 984`; `test_plan_card.py` |
| PLAN-04 (a plan covered again after "ask me about everything" went off) | 74db3ad | `claude_code.py:843-844`; `test_plan_card.py` |
| PLAN-02 (no "Runs in" on the plan card) | 477ee02 | `main.ts:1774-1775` |
| WL-05 (agent runs not told which workflows exist) | 6c474e4 | `session.py:2918-2919` |
| B-09 (architecture.md described Tk, Piper and Ollama) | 71e82be, 40f59b2 | the file was rewritten |
| LW-02 (verify docs said "Show all") | 43af99a | `03-verify.md` says Expand and Minimize |

PLAN-01 and PLAN-04 are product-rule findings. They are marked fixed because the code ends the grant in the one
place a grant is spent, and a named test covers each path.

**Superseded (6):** X-06 (a duplicate of B-10, which is fixed), QA-02 and QA-04 (superseded by FD-02, which
removed `points_back`), HO-01 (a duplicate of B-05), RV-17 (folded into HA-INT-02), and W-07 (an experiment
warning; there is no such bonus in the code).

**Partly fixed since the last recheck, so status changed from open to partial (6):** RA-02 and RV-18 (the overlay's
`screen` acknowledgement, 6aadae9, is half of review item 9), T-08 (the confirm countdown has one clock,
f0970e6), WL-01 (run records, 093014b), II-07 (cut-off copies count as the same request, 4b9ecd9) and
PLAN-03 (commands per card capped, PLAN-05). X-14 lost its loose "401" match (6038a61) but stays open.

**Asked about specifically:**

- **The 3 marked stale (X-06, QA-02, QA-04):** they are correctly stale. B-10 is fixed, and `points_back` is gone
  (`owner_address.py:8`).
- **O-11:** `src/swift/connectors/calendar.py` never existed under that name; the module now reads
  `workflows/calendar.py`. The finding still reproduces: `lane.py:347` lists four timers with no marker, and
  `workflows/calendar.py:169-170` cut the location and the description without saying so.
- **RV-15 (critical):** its test passes, but it covers only one door: a request said after the lock and before the
  next poll. The finding is about the design. `session.py` still checks the lock in many places (30 "locked"
  references, 15 `_deaf()` calls), and intake's presence step is a label, not the one place the check happens.
  It stays open.
- **FD-09:** the named test *is* the faulty test. The generator (`test_redaction.py:65, 79-80`) can still draw a
  "secret" that is part of the key name (`client_secre`). It passes without an xfail only because Hypothesis seldom
  draws that case. It stays open, as a test defect and not a redaction defect.

## Top 15 still-relevant findings by severity

Items 4, 5, 6 and 12 are open partial fixes whose remainder is real by reading but wasn't re-proven today. They
are counted under "can't tell" above, but are listed here because of their severity.

1. **X-05** (critical, product rule): a bare `sk-ant-` API key passes through `redact()` unchanged, so it could
   reach swift.log (run here).
2. **X-01** (critical, product rule): the contact check reads only the word after the name, so "Chianu Francis"
   is not caught and the wrong Francis can still be picked (run here).
3. **RV-15** (critical, product rule): the lock rule is still checked in many separate places in `session.py`, so
   another missed path is likely.
4. **X-20** (critical, product rule): a shell command can still reach Swift's own data after a `cd` and a
   relative path, or through short 8.3 names. Not re-proven today.
5. **X-07** (critical, product rule): an approved search of a parent folder can still reach Swift's data folder.
   Not re-proven today.
6. **D-01** (critical, product rule): the ways in still differ. An aside during a lane question ends it, and
   system questions behave differently from run questions. Not re-proven today.
7. **IA-01** (high): a system action said in words the grammar doesn't know dead-ends on the agent path (strict
   xfail).
8. **T-04** (high): an answer that asks is parked into the stack while its reply window still runs (strict xfail).
9. **O-04** (high): the Send card shows 3 lines of the email and only offers "Show the whole email" past 8
   newlines, so a long two-paragraph email can't be read before Send.
10. **RA-02** (high): the overlay now says what it drew, but an ordinary answer it declined is still never shown
    again.
11. **RA-01** (high): there is no single record for a request. Local answers still go out as ownerless
    `local-N` ids.
12. **B-01** (high): a Grep over a read folder can still reach a secret-looking file inside it. Not re-proven
    today.
13. **II-01** (high): no single owner of the conversation's state. The session and the overlay's presenter each
    decide.
14. **RA-05** (high): a bare spoken "Mute." still finds no intent (run here).
15. **RV-10** (high): the speech confidence bars (0.5 and 0.2) are still set by hand, with no cause scored on
    saved clips.

## Waiting on an owner decision

| Finding | The decision |
|---|---|
| FD-14 | May "who are you?" or "are you Claude?" name the provider, or does Swift answer only as itself? |
| PLAN-06 | Should a lock, going away or pausing end a plan or step approval given earlier? |
| ASK-02 | Should "undo that" ask while "ask me about everything" is on, or should action-authority.md say it doesn't? |
| RCR-04 | Should a card hidden by a call hold be treated as not there, so a "no", "stop" or change doesn't answer it? |
| RCS-02 | A call longer than 4 h: no limit, a longer limit, or no limit only while the microphone's app is active? |
| RCS-03 | Should a due timer's chime sound during a call hold? |
| RCS-05 | Should result and notice cards be held during a call (in case the screen is shared)? |
| REV-KEPT-2 | Fix the Clear card's wording and its digest, or accept the wording as it is? |
| ANS-01 | Kept answers: encrypt or not, the limits, the Clear card, a spoken forget (owner review and checks answer-retention-cca1ef-1, -2) |
| R-07 | Retarget the light lane or drop it; a config.yaml that says `quick_answers: true` still turns it on |
| B-04 | Should Swift restart a backend that died by itself (owner question 4)? |
| FD-01 | Should speech with the hotkey held answer Swift's question on screen, or start a new request? |
| BUI-02, BUI-03 | Design calls: does an open watch keep its answer card? Should "Open the answer" open the reader or bring the card back? |

These also wait on owner checks on the real PC, not on decisions: VR-03 (checks 228-232), TYPE-06 (check C),
TYPE-07 (check 414), QA-03 (check 372), HO-06 (check 183), OCT-02 (check 50) and HA-SYS-03.

## Can't tell without the real PC (41)

These are mostly wake and speech behaviour (RA-18, OCT-07, RA-13, VR-10, VR-12, II-11, W-05), live model
behaviour (R-10, TOOLMAP-01, HA-REV-03) and real-window checks (O-09, O-14, LL-01, LW-03, HO-06, II-09). Also the
partial product-rule findings whose named test passes and whose open remainder wasn't re-proven today: X-07,
X-20, RA-07, B-01, D-01, D-02 and T-01. For T-01, `_front_for_question` no longer exists, so its remainder needs
a fresh trace. Each one's note gives the reason.
