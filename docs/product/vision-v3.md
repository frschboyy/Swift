# Swift: Vision v3 (draft, 2026-12-01)

**Status: draft for Francis to cut and correct. Not adopted.** Written from the audit of 2026-12-01. Once adopted,
it replaces the order in [`product-direction.md`](../explorations/product-direction.md) §8 (operator first) as the
agreed order in the handoff (§4). Where this page and an older direction document disagree, this page wins.

## Why a v3

- **Swift isn't being used.** About 56 requests in the last 14 days, against 236 on one test day in October. The
  October test ("after six weeks, does the owner still reach for Copilot?") is being answered by not using Swift.
- **November went into proving, not into the experience.** 1,026 commits: about 290 fixes, reviews or audits, 200
  docs or design and 120 owner-check bookkeeping. There are 354 findings (127 open), and about 330 owner checks, of
  which 1 has passed on the current code.
- **The direction keeps getting wider.** Every direction document so far has added things. This one takes them away.

## What Swift is

**An adaptive layer over Windows that decides how, when and where your work is shown, and what to do, under rules
you control. The agent sits behind it; it isn't the product.**

- **Voice first** stays: speech is how you actually use Swift. Typing is the quiet fallback.
- **The rules are the foundation.** The eight invariants (I1-I8, `action-authority.md` §0.1) and the authority table
  don't move.
- **What adapts is the presentation**: where a card goes, how big it is, when it interrupts, when it waits. That is
  layer 3 (interaction policy). You decided on 29 Nov that layer 3 changes by design review, not by the product-rule
  process, as long as every invariant holds.

## What leads

**Adaptive presentation leads.** The operator roadmap (watchers, recipes, scheduled workflows, file tools) comes back
later as *content* that the adaptive layer shows, not as the product.

*Recommended, and yours to decide.* If you'd rather Swift do your recurring work first, the operator roadmap leads
and the rest of this page changes.

## The one measure

**Swift is used on at least 5 days out of 7, for 4 weeks running.** Two guard rails, so that "used" means "useful":

- **Unwanted interruptions per day**: a card or voice that came forward and you dismissed, moved or ignored.
- **Manual overrides per day**: you changed where, when or how something showed up.

All three are counted on the PC, without content. Days used can be counted today from `interactions.jsonl`. The other
two need the adaptation log (step 5 below). One report a week replaces most owner checks.

## Fixed

- The invariants I1-I8, the authority levels, `intake.approves` as the one decider, and digest-bound approvals.
- A change to layer 1 or 2 still needs a failing test first and a second reviewer.
- A layer-3 change needs a design review, a seam scenario and one owner check, not the product-rule process.

## Out for three months (to 2026-03-01)

- Watchers, recipes, the workflow scheduler, file tools (W2), and the authorised-scope ADR that follows W2.
- C9 screen awareness (the design stays on its branch), the phone, voice ID, offline, other providers, parity polish,
  cross-platform.
- More calls work beyond the merged design. Both parked `agents/` branches stay parked until the presentation owner
  (step 5) decides how call holds work.
- New explorations and new direction documents.
- New owner checks, except the core path (appendix) and one per layer-3 change.
- Findings below high, unless they stop daily use.
- Learned adaptation (any model, bandit or ML) until there's a month of log data.

## The order

1. **Adopt this page** (you).
2. **Core-path campaign**: the 21 checks in the appendix, in one or two sittings, with `/campaign`.
3. **Fix what it finds**: critical and high only, one finding per commit.
4. **Separate approval from presentation in the code.** The decision was made on 29 Nov; what's left is building
   it:
   - `intake.approves` asks one question through an interface the presentation layer answers: "was this shown to
     the owner, and are they here?". It doesn't take `in_front=`.
   - `CLAUDE.md`'s product rules get the same layers as `action-authority.md`.

   This is a product-rule change: a failing test first, and a second reviewer.
5. **One presentation-policy owner, plus the adaptation log** (2 to 3 weeks):
   - A backend module, outside `session.py`. Input: an item's kind (question, result, progress, due, notice), its
     urgency and the context Swift already has. Output: weight, timing (now, at a break, in a digest, silent) and
     placement.
   - `TAKES_FRONT`, the working-card shrink, due-card timing, the call and immersive holds, and the anchor choice
     all move into it. It should delete more code than it adds.
   - Each decision is logged, with what you did next. A weekly report comes from that log.
6. **Use it every day** alongside step 5, and watch the measure. If you aren't reaching for Swift, finding out why
   comes before anything else.
7. **Learn within bounds**, after about a month of log data: start with simple counts per context, never touching
   authority, always explainable ("Why here?") and reversible.

## Decisions for you

1. **Which leads**: adaptive presentation (recommended) or the operator roadmap?
2. **The measure**: 5 days out of 7 for 4 weeks, with the two guard rails? Or a different target?
3. **The out list**: anything you want back in?
4. **The freeze**: until step 4 is merged, no findings work below high, no new owner checks except the core path, no
   new explorations.
5. **The push rule (T10)**: `CLAUDE.md` says never push, but `origin/main` was up to date. Either allow pushing to
   your own remote as a backup, or stop and rely on bundles.

## Appendix: the core-path campaign

Only what you'd use every day. Setup for each is at its section in
[`owner-checks.md`](../testing/owner-checks.md).

| Area | Checks | What it proves |
|---|---|---|
| Ways in | [1](../testing/owner-checks.md#check-1), [2](../testing/owner-checks.md#check-2), [44](../testing/owner-checks.md#check-44), [16b](../testing/owner-checks.md#check-16b), [112](../testing/owner-checks.md#check-112) | Wake phrase, a follow-up without it, the hotkey, typing, a mumble |
| Swift's own lanes | [71](../testing/owner-checks.md#check-71), [100](../testing/owner-checks.md#check-100), [393](../testing/owner-checks.md#check-393) | A timer, a missing detail asked for, Wi-Fi off asks and a held "yes" approves |
| Answers from the agent | [19](../testing/owner-checks.md#check-19), [17](../testing/owner-checks.md#check-17) | A quick answer, a long run |
| Calendar | [29](../testing/owner-checks.md#check-29), [4](../testing/owner-checks.md#check-4), [34](../testing/owner-checks.md#check-34), [36](../testing/owner-checks.md#check-36) | Look, add, undo, reject |
| Email | [37](../testing/owner-checks.md#check-37), [395](../testing/owner-checks.md#check-395) | A send card to a contact; an address that isn't a contact asks |
| You're away | [12](../testing/owner-checks.md#check-12), [13](../testing/owner-checks.md#check-13), [61](../testing/owner-checks.md#check-61), [485](../testing/owner-checks.md#check-485) | Locking, coming back, a timer due while locked, a yes said as the screen locks (RV-15) |
| Just merged | [484](../testing/owner-checks.md#check-484) | Clearing kept answers (REV-KEPT-1, REV-KEPT-2) |

The other ~310 checks are archived, not deleted. One comes back only when step 5 touches its path.
