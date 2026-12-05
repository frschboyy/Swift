# ADR-025: Adaptation decisions are their own class

- **Status:** Proposed (draft, 2026-12-05). Francis accepted the decision on 2026-12-03 ([`vision-v3.md`](../product/vision-v3.md)
  §10, 4b); not in force until a second reviewer passes this ADR. Layer 2 (authority policy).
- **Decided by:** Owner (2026-12-03); ADR review pending
- **Design:** [`module-3-presentation-policy.md`](../design/module-3-presentation-policy.md) §6
- **Amends:** [`action-authority.md`](../product/action-authority.md) §2-§3 (adds a class beside the action levels).
  Keeps every level, I1-I8 and both pinned rules.

## 1. Why

The approval levels classify *actions*. Module 3 makes many small choices about *presentation*: a card smaller,
a sound instead of speech, waiting for a break. Asking about each would defeat the point (vision §2); leaving them
unclassified would let presentation quietly weaken approval (hiding a card until it expires, reading an email aloud
in a shared room).

## 2. Decision

1. **An adaptation decision** is a choice Swift makes on its own about the mode, weight, timing or place of
   something it shows or says. It never changes what an item says, or what an action does or targets.
2. **It needs no approval**: it is reversible and touches only your screen and speakers. It is always logged
   (module 6) with the rule that made it.
3. **Hard limits**, as Francis accepted them (vision §10, 4b):
   1. *never hide, shrink away or delay an approval past its expiry;*
   2. *never speak a level-3 action's details where others may hear;*
   3. *never add steps for keyboard or Narrator users.*
4. **Nothing in modules 1-6 can lower what module A requires** (vision §3, bounded adaptation 6). An adaptation can
   make Swift ask *more* or show *more*, never approve.
5. Holds for your absence, a call or presenting (ADR-014, ADR-023) are rules, not adaptations. They freeze an
   approval's countdown, so an approval never expires while held.

How limit 2 is read [proposed, owner decision D3 of the design]: Swift can't know who can hear, so a level-3
card's details are never spoken, whatever the setting; Swift may say that one is on screen.

## 3. Where the code enforces it, and its tests

| Part | Code | Test (each fails with its guard removed) |
|---|---|---|
| Every decision goes through one check | `presentation.limits(decision, item)`, run last in `presentation.decide` | `test_presentation_limits.py`: a decision built without `limits` can't reach the session (the session acts only on a `Decision` that `decide` returned) |
| Limit 1 | `limits`: an approval is always timing `now`, weight ≥ 3, place front (or a launcher row with the amber badge while waiting in line or held); back-off skips approvals | an approval under every context (film, call, back-off counter high, "quiet"): never digest, silent, below weight 3 or expiring while held |
| Limit 2 | `limits`: no voice with details for a level-3 approval; the level comes from the gateway (`Action`, `gateway.py:80`, gains it), never from the worker | a level-3 send card with `read_confirms` on and a spoken request: nothing of its title or detail reaches `Speaker.speak` |
| Limit 3 | `limits`: an approval's place is reachable by the card hotkey (A7) with Tab and Enter | an approval under every decision is on a surface `keyed.ts` reaches; overlay test in `overlay/tests/focus.test.ts` |
| No adaptation approves | `intake.approves` reads only `presentation.seen` (design §5), never a decision | `test_one_decider.py`'s scan |
| Logged | `adaptlog` writes every decision | field allow-list test (no content) |

## 4. Consequences

- `intake.approves` and its test change together when `seen` replaces `in_front` (decision 10 in `CLAUDE.md`);
  that change is reviewed with this ADR.
- The interaction layer's "limits, checked last" (its model, step 6) becomes this check.

## 5. Review

Layer 2: a second reviewer who didn't write it, before it's in force; then `action-authority.md` §3.2 gains the
class and its limits, and `CLAUDE.md`'s product rules a one-line pointer.
