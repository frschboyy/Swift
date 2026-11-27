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
