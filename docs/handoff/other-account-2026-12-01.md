# Handoff to another Claude account (2026-12-01)

Written from the session that paused `campaign-2`. Read `CLAUDE.md` and `docs/handoff/README.md` first; this page only lists
what is **left open** and where it lives. Specified is not implemented is not verified: every line below says which it is.
Nothing here was run on the real PC. Facts marked *(checked)* were checked against git and the files on 2026-12-01;
the rest is the owner's own list, copied as given and **not re-verified**.

## Branches to bring over (git bundle)

| Branch | What | State |
|---|---|---|
| `agents/c9-design-privacy-scope-swift` | C9 screen-awareness design, `3fa5c2eb`: `docs/design/c9-screen-awareness.md` plus two handoff edits (`README.md`, `workstreams.md`). Docs only. | Not merged, not reviewed. Written against `main` of 2026-11-15, so its two handoff edits may need redoing. *(checked: the only unmerged work branch)* |
| `backup/wake-porcupine-trial-pre-rebase` | Backup of the wake trial before its rebase (ADR-021), last commit 2026-11-11 | Kept on purpose (handoff §6). Not merged. Only keep it if ADR-021's wake trial is still wanted. |
| `claude/handoff-2026-12-01` | This page and `saved-wip/` | Docs only |

## Ideas kept from the old `stale-wip` folder (`saved-wip/`)

These patches do not apply to today's `main` *(checked)*. They are reading material, not something to `git apply`.

- `serene-sanderson-27dd51.patch`: next `session.py` split step, `Run` into `run.py`. Against an older `session.py`.
- `sharp-mirzakhani-696281.patch`: early learned-trust module keeping trusts in the memory store's settings. OWN-07 removed
  that store, so the modes build must first decide where trust settings live.
- `festive-colden-b068a2.patch` on top of `festive-colden-b068a2-base-8fe61d5.patch`: the A10 WIP (FD-12). Holds the test
  `a_raise_judges_from_the_home_smart_placement_chose_not_the_owners_anchor`. Never run on `main`; not reproduced on the real PC.

## Two ideas from the owner (not written down anywhere else)

1. **Calls: show cards, type instead of talk.** During a call, Swift should still show its cards, and the owner should be
   able to answer by typing. Today ADR-014 L3 (call detection, quiet modes) is **not built**; call detection exists only as
   the off-by-default `explore.hold_during_calls` (`calls.py`). Related: RCS-05 (cards are drawn during a call hold, so a
   shared screen can show them). Design tension to settle first: typed words never approve (foundation decision 1), so
   "type instead of talk" can answer questions and give requests but not approve.
2. **Keep answers and pins across restarts.** ADR-022 (kept answers). The branch `claude/answer-retention-cca1ef` **is
   merged into `main`** *(checked)*, but ADR-022's header still says "not merged and not verified". The header is stale;
   verification on the real PC is the open part. B12 "Open the answer" after a restart may now be unblocked by it; nobody
   has checked. It is a product-rule change: a review by someone other than its author is on record only for the second
   version (`cf37b27`, REV-KEPT-1 and -2 open).

## Merged and finished: worktrees under `.claude/worktrees/` *(checked: every one is merged into `main`, clean, 0 commits ahead)*

campaign-1, workspace-stage1, workspace-stage2, workspace-aware-cards, p2-tool-suggestion (branch `workspace-spike-3dde03`),
integration-1126 (detached), recheck-backlog, jovial-einstein (branch `hopeful-shaw-047b69`), and `fix-follow-warnings`.
Nothing in them is left to bring over. They can be removed with the owner's OK. Also merged and safe to drop:
`claude/answer-retention-cca1ef`.

## The owner's open list (copied; not re-verified except where marked)

**Open product-rule and safety findings**
- RV-15 (critical): the lock rule is checked in about four places. *(register: open, critical)*
- RCR-04: a hidden card can still be rejected, stopped or changed by what you say or type. *(register: medium)*
- RCS-05: result and notice cards are drawn during a call hold, so a shared screen can show them. A3 review's top finding, now rated low. *(register: open, low)*
- IA-01 (high): *register still says open* *(checked)*, though the handoff says phases 0 to 4 merged. The register may just be behind.
- NV-01 and OV-01: both `partial` *(checked)*.
- Low severity: RCS-02, RCS-03, RCS-07 (call-hold edge cases), A7-02: all open *(checked)*. REV-A12-01 is open at **medium**, not low *(checked)*.

**Halo B8 leftovers**
- Blocked or unbuilt: the tether between the watch and the card; A2 replacing an answer in place (needs a backend redesign; `halo-b8/PROGRESS.md` shows a backend root-run version built on `claude/a2-followup-run-284469`, needing review); the "Removes" row on command cards (waits on file tools, decision 7).
- Unverified: B12 "Open the answer" after a restart (see above).
- Partly done: the CSS cull was one batch; the per-state real-window, grayscale, reduced-motion, forced-colours and 150% checks never ran. Live-loop findings LL-01 and LL-02 are open.

**Workspace-aware cards (ADR-023):** stages 0 to 2 merged. Stage 3 (`TAKES_FRONT` for requests behind) and the launcher not built; the ADR still says "Proposed".

**Roadmap items still open**
- Groundwork: the `session.py` split, settings in Swift's own store, quiet modes, the slow first request (B-05).
- Product steps: notifications at rest, watchers, recipes, the Swift window, file tools.
- Agent autonomy: C1 to C9.
- Waiting on the owner: keep or drop the Deck, choose a voice, decide a credentials vault, the interaction layer's nine decisions, the first two watchers.

**Backlog:** the 2026-11-28 recheck found 146 of 201 findings still relevant and 41 it could not judge without the real PC.

## Stale text found on the way (fixed 2026-12-01 on this branch, in the commit after the page)

- `docs/decisions/ADR-022-kept-answers.md` header says not merged; it is.
- `docs/handoff/README.md` §6 table lists branches that no longer exist locally (tree-and-tool-mapping, shape-02,
  phase3-review, intent-phases-3-4, dazzling-curie, sweet-wu, typing-fixes) and says "Checked 2026-11-25". Only the two
  branches above are unmerged today. Its references to `.claude/stale-wip/` (§3 line 175, §6 line 317) now point at
  nothing; `saved-wip/` replaces it. `docs/audit/findings.yaml` FD-12's note does the same.
- The handoff says `campaign-1` was waited on by the typing and tree branches; `campaign-1` is closed.

## Paused campaign

`campaign-2` was opened and closed on 2026-12-01 with **no checks run**. To resume: restart Swift on the new `main`, then
`/campaign` (`begin campaign-2 --commit main`). 354 checks to go; first up is check 310 (Gmail's To when it opens as
"Recipients").
