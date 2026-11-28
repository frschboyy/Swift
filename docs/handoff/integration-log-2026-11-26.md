# Integration log, 2026-11-26

Branch `claude/integration-1126-ba401a`, cut from `main` at 2ab947d. This is not a merge into `main`: `main` moves
only when the owner says so, and nothing is pushed. Each branch was merged with `git merge --no-ff`, one at a time,
and verified before the next one.

**Verification** (from this worktree, per [`docs/testing/strategy.md`](../testing/strategy.md) §3): the Python suite with
the main checkout's venv, `ruff check src tests`, routing parity (`eval/parity/score.py`), overlay `tsc --noEmit` and
`npm test` (node_modules linked by a junction), `cargo test` when Rust changed. The findings register, structure ratchet
and owner-plan tests are part of the Python suite.

**Nothing here ran on the real PC.** No owner check was run; the dev harness was not used.

## Baseline: `main` at 2ab947d

| Suite | Result |
|---|---|
| pytest | 2909 passed, **1 failed**, 1 skipped, 27 xfailed (8 min 37 s) |
| ruff | clean |
| parity | 413/423 (the 10 misses are the web lane) |
| tsc | clean |
| npm test | 192 tests: 191 pass, 0 fail (1 todo) |
| cargo test | 49 passed |

The one failure is on `main` itself: `tests/unit/test_claude_executor.py::test_kill_tree_also_kills_grandchildren`
fails on this PC alone too (the grandchild survives `_kill_tree`). It is not caused by any merge below; it is
recorded as INT-01 in `docs/audit/findings.yaml`. Every later "1 failed" below is this test.

## Merges

| # | Branch | Merge commit | Conflicts | pytest (passed / failed / xfailed) | Other suites |
|---|---|---|---|---|---|
| 1 | `claude/live-window-pass-a824e5` | 8d4c21d | none | not recorded | not recorded |
| 2 | `claude/fix-a7-01-1876d9` | c899e1f | none | not recorded | not recorded |
| 3 | `claude/fix-rcr-onscreen-53714a` (with `claude/fix-rcs-calls-44cb48`) | 6356797 | `findings.yaml`: both sides only added entries; kept both | see the row below | see the row below |
| 4 | `claude/fix-ask-01-987e41` (with `claude/review-plan-asking-4e40d3`) | 742f8c0 | `findings.yaml`: git interleaved two new entries; rebuilt entry by entry, none changed on both sides, no duplicate ids | 3010 / 0 / 41 (1 skipped), 3 min 17 s | ruff clean; parity 413/423 (the web lane, as on `main`); tsc clean; npm test 196: 195 pass, 0 fail (1 todo); cargo not run (no Rust changed) |

Rows 1 and 2 were merged by the first integration session, which left no results; row 4's run covers all four
merges. Merges 2 to 4 are the three safety fixes that passed the independent review of 2026-11-28 (A7-01, RCS-01
with RCR-01..10, ASK-01). INT-01's test passed in this run, so it may be flaky rather than always failing. PLAN-07
(open here) and PLAN-08 are fixed on `claude/fix-plan-08-quoting`, which is not merged: it needs its own review.
Still nothing here ran on the real PC; owner check 429 (hold the card hotkey) is the first to run on this build.

## Second batch, 2026-11-28 (every finished branch)

| # | Branch | Merge commit | Conflicts, and how they were resolved |
|---|---|---|---|
| 5 | `claude/a12-next-meeting-c62ba0` | 95ec299 | none |
| 6 | `claude/a3-overlay-8654b0` | f1f84e5 | `protocol.py`: both frame names kept (`call.end`, `next_meeting`); `owner-checks.md`, ledger: both checks and areas kept; `PROGRESS.md` A3 row: the overlay side's "built" text, then the RCS/RCR review history |
| 7 | `claude/zen-tharp-d37ea0` | 136e9d1 | `styles.css`: both blocks kept, each `@media (forced-colors)` closed (braces 930/930) |
| 8 | `claude/a2-followup-run-284469` | 5168afb | none |
| 9 | `claude/determined-feistel-808db2` | ddb1b4a | none |
| 10 | `claude/review-callwatch-timeout` | 0e19d3e, b988e98 | the first merge lost RCS-07 (my commit had joined it to RCR-10's note); fixed on the branch and merged again |
| 11 | `claude/p2-tool-suggestion-b753aa` | 80961d1 | `session.py`: one import line with both `folders` and `threadrun` |
| 12 | `claude/jovial-einstein-7ec745` | 12691b2 | `replay.ts`: both imports kept |
| 13 | `claude/answer-retention-cca1ef` | a8babc6 | `recent.py` `_ended`: kept answers' list and forgotten filter with A2's one entry per conversation and its front-request rule (A2's test holds it); `backend/__main__.py`: both lines; checks both kept; `PROGRESS.md` A4 row from kept answers, A12 row from A12 |
| 14 | `claude/fix-plan-08-quoting` (with `fix-plan-07-dbd9b3`) | 9d099f0 | `PROGRESS.md`: the ASK row, the plan card row with PLAN-07, A2's row |
| 15 | `claude/a12-next-meeting-c62ba0` (fix cf1e7dd) | e86b56e | none. A12 failed two tests on its own branch: a 79th `noqa` (gate: 78) and a tray test's hand-built Lifecycle without `glance`. Fixed on the branch (root) |

`findings.yaml` was rebuilt entry by entry in every merge (`merge-base`, ours, theirs): no entry changed on both
sides except RCR-10 in row 10, and no id appears twice (324 entries).

**Suites after row 15:** pytest 3450 passed, 0 failed, 33 xfailed, 1 skipped (3 min 28 s); ruff clean; parity 413/423
(unchanged); tsc clean; npm test 222: 221 pass, 0 fail (1 todo); cargo test 52 passed.

**Not merged:** uncommitted work in `answer-retention-cca1ef` (saved recordings, a spoken forget), `p2-tool-suggestion`
(`suggest.py`), `jovial-einstein` (two review todo tests); duplicates of reviews already in (`review-a7-focus`,
`review-calls-sender`, `elegant-lederberg`); branches older than this batch (`backup/*`, `dazzling-curie`,
`intent-phases-3-4`, `phase3-review` scratch, `plan01-fixes`, `frosty-rhodes`, `magical-antonelli`).

**Still needs review by someone other than its author before `main`:** PLAN-07/05 and PLAN-08 (plan card), the typing
focus rule change (TYPE-07, `open_pane` focusing a live box), kept answers (ADR-022, its level 3 Clear card).
A12 and A3's overlay side also say "needs review" in their rows. The SHAPE and folder fixes are not product rules.

## Third batch, 2026-11-28 (finished sessions and reviews)

| # | Branch | Merge commit | Conflicts, and how they were resolved |
|---|---|---|---|
| 16 | `claude/jovial-einstein-7ec745` (REV-TYPE-01 fix, REV-TYPE-02 unproven) | f282b3f | none |
| 17 | `claude/p2-tool-suggestion-b753aa` (P2 suggestion note) | 21eb645 | `session.py`: both import lines kept |
| 18 | `claude/review-plan-card-fixes-8e9a02` (PLAN-09, 10, 11 open: the plan card fixes fail review) | 5b26185 | none |
| 19 | `claude/review-a3-a12-a2-c8a9f3` (A3 and A2 pass; A12 passes with REV-A12-01 open) | fb62d44 | none |
| 20 | integration fix | a9ef89e | P2 x kept answers: `test_a_resumed_conversation_is_not_part_of_the_kept_answers` waited for a question the old test double asked only because "task" contains "ask"; P2 fixed the double. The test's own claim is unchanged |

**Suites after row 20:** pytest 3473 passed, 0 failed, 45 xfailed, 1 skipped; ruff clean; parity 413/423; tsc clean;
npm test 224: 223 pass (1 todo); no Rust changed since row 15 (cargo 52 passed there).

## Fourth batch, 2026-11-28 (the last fixes and reviews)

| # | Branch | Merge commit | Conflicts, and how they were resolved |
|---|---|---|---|
| 21 | `claude/review-typing-focus-79da19` (typing focus change passes; REV-TYPE-03 and 04 open, low) | 8d09824 | none |
| 22 | `claude/fix-plan-09-11` (PLAN-09 PowerShell drives, PLAN-11 `gh` host: fixed; PLAN-10 partial, `git -C` refused) | 5952a73 | none |
| 23 | `claude/review-plan-card-fixes-8e9a02` (re-review of rows 22: no new fault) | fc9c550 | none |
| 24 | `claude/answer-retention-cca1ef` (ANS-03: Clear saved recordings asks on its own card; native tray Clear kept answers) | 15414ad | none. The spoken forget is not in it (ADR-022 question 4 is the owner's) |
| 25 | `claude/review-kept-answers-89e208` (kept answers pass with REV-KEPT-1 and 2 open, low) | 81ca44a | none |
| 26 | `claude/recheck-backlog-cbe078` (findings recheck: 146 of 201 still relevant, 8 fixed, 6 stale, 41 need the real PC; [summary](../audit/2026-11-28-backlog-recheck.md)) | 2e6837f | none. Register and summary only |

**Suites after row 24:** pytest 3488 passed, 0 failed, 1 skipped; ruff clean; parity 413/423; tsc clean; npm test
225: 223 pass (2 todo); cargo test 52 passed, 1 ignored.
**After rows 25 and 26** (tests and `findings.yaml` only): pytest 3488 passed, 36 xfailed, 1 skipped (3 min 13 s); `ruff check
src tests` clean; 354 findings, no id twice.

**Reviews before `main`:** every product-rule change above has now been reviewed by someone other than its author
(plan card, typing focus, A3, A12, A2, kept answers). What is left open from them is low or waits on the owner:
PLAN-10's remainder (a repository's own hooks), REV-A12-01, REV-TYPE-03 and 04, REV-KEPT-1 and 2.
**Test campaign `campaign-1`** was ended by the owner on 2026-11-28 with no checks run, so `main` is open for this merge.
**Left before `main`:** owner check 429 on this build, then the owner's go-ahead (fast-forward, then `plan.py
--renumber` and `--write`).
