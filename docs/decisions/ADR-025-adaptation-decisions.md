# ADR-025: What adapting may change (four layers)

- **Status:** Proposed (draft 2026-12-05, rewritten 2026-12-06 before its review). Francis accepted the adaptation
  class on 2026-12-03 ([`vision-v3.md`](../product/vision-v3.md) §10, 4b) and asked on 2026-12-06 for it to cover
  more than presentation. Not in force until a second reviewer passes this ADR. Layer 2 (authority policy).
- **Decided by:** Owner (2026-12-03, 2026-12-06 direction); ADR review pending
- **Design:** [`module-3-presentation-policy.md`](../design/module-3-presentation-policy.md) §2.2a-§2.2b, §6;
  [`v3-architecture-direction.md`](../design/v3-architecture-direction.md) §3-§4
- **Amends:** [`action-authority.md`](../product/action-authority.md) §2-§3 (adds a class beside the action levels).
  Keeps every level, I1-I8, both pinned rules, and the memory rule ("written only from the owner's words or an
  approved card"). Changes no product rule in `CLAUDE.md`.
- **Marks:** [S] specified elsewhere, [P] proposed here, [U] unknown.

## 1. Why

The approval levels classify *actions*. An adaptive Swift also makes many small choices about how it shows things,
how it talks and how it does a task. Asking about each would defeat the point (vision §2); leaving them
unclassified would let adapting quietly weaken approval (hiding a card until it expires, reading an email aloud in
a shared room, a "preferred tool" that reaches further than the owner meant). The first draft covered presentation
only; Francis's line is the right one: *how* a task is done may adapt, *what* is asked, who it reaches and what is
allowed may not.

## 2. Decision

### 2.1 Four layers [P]

| Layer | Examples | Learned from | How it applies |
|---|---|---|---|
| **A. How things are shown** | place (a region), size, density, timing, voice or card | Watching what you do (ADR-026) | **Automatically**, inside the limits of §2.3; the first time a learned preference applies, Swift says so once with Undo; always on the Why page |
| **B. How Swift talks** | short vs detailed, plain vs technical, how often it volunteers, how it asks clarifying questions (options or an open question) | What you say ("shorter", "explain more"), cutting off long answers, plus your words | **After one yes:** "Keep answers short from now on?" Then standing; "in detail" overrides it for one request |
| **C. How Swift does a task** | preferred tool (Gmail or Outlook), the order of steps, default formats, usual folders, templates for recurring tasks | Choices you repeat, plus your words | **As a default shown on the card or plan**, marked as learned ("Saving to D:\Finance\Invoices, where you saved the last 5"); confirm once to make it standing |
| **D. What and who** | the goal, recipients, amounts, permissions, approval levels, who an action reaches | **Never learned** | Fixed |

- **Why B and C need one yes and A doesn't.** B and C change what the model is told, so they go through the existing
  door: memory written only from your words or an approved card [S: `CLAUDE.md`]. A lives in a separate store of
  display preferences that never reaches the model (ADR-026). This widens adapting without changing a product rule.
- **Guards for layer C:**
  - Swift recomputes the action's level after a preference is applied: the level comes from the resulting action,
    which the gateway already does [S: ADR-010, the digest].
  - A preferred method that would reach further (a tool that uploads a file to a cloud service) isn't "how" any
    more: it needs its own card.
  - A learned folder or default is still shown on the card and approved, marked "learned from your saves".
- **Anticipation** ("you usually want the build log when CI fails") comes from B and C as **offers**; module 3
  decides when to show them (R5). Offers never act.

### 2.2 Layer A: adaptation decisions

1. **An adaptation decision** is a choice Swift makes on its own about the mode, weight, timing or place of
   something it shows or says. It never changes what an item says, or what an action does or targets.
2. **It needs no approval**: it is reversible and touches only your screen and speakers. It is always logged
   (module 6) with the rule, factors and preference that made it.
3. **What you started wins over the situation, never over the fixed rules** (design §4.0): presence, a shared
   screen and the approval rules come first.
4. Holds for your absence, a call or presenting (ADR-014, ADR-023) are rules, not adaptations. They freeze an
   approval's countdown, so an approval never expires while held.

### 2.3 Hard limits (all layers)

As Francis accepted them (vision §10, 4b):

1. *never hide, shrink away or delay an approval past its expiry;*
2. *never speak a level-3 action's details where others may hear;*
3. *never add steps for keyboard or Narrator users.*

And: **nothing in modules 1-6 can lower what module A requires** (vision §3, bounded adaptation 6). Adapting can
make Swift ask *more* or show *more*, never approve.

How limit 2 is read [P, design D3 as revised 2026-12-06]: Swift can't know who can hear, so a level-3 card's details
are never spoken by default or by any setting; Swift may say that one is on screen. The one exception is the
owner's own "read it to me" said with the hotkey held (a gesture) while that card is shown, read once.

Proposed additions [P, design D4]: a pin freezes a decision; every decision has a rule id and its factors; one "stop
adapting" switch returns to the plain rules.

### 2.4 Constraints that keep later work open [P]

1. **Every frame carries a stable item id, task id and facet**, so the full task protocol
   ([`v3-architecture-direction.md`](../design/v3-architecture-direction.md) §3) extends today's frames.
2. **The overlay never decides placement.** It draws what module 3 decided and reports your direct moves as
   reactions. Two owners of placement is a bug ([`ownership.md`](../architecture/ownership.md)).
3. **The approval button is one fixed, trusted component.** Screens the agent generates (module 4) can never draw
   an Approve button; Swift inserts the component into the layout.
4. **The approval slot, recorded as the target, not built.** Any Swift surface may later carry an approval only if:
   (1) Swift draws it in its own window; (2) every detail the yes covers is visible in the slot, not scrolled out of
   view; (3) it's in front when you approve, and the overlay confirms it was drawn; (4) it covers one action, apart
   from the existing step-card rules; (5) it's fresh: made for this action, never reused. Under these, a Space or a
   panel Swift draws beside an app could carry one; a pinned item may show "needs you" but opens a fresh slot in
   front; Windows notifications, web pages and other apps never. Paying stays gesture-only [S: decision 9]. Today
   only the Swift card in front qualifies (design §5).

## 3. Where the code enforces it, and its tests

| Part | Code | Test (each fails with its guard removed) |
|---|---|---|
| Every layer-A decision goes through one check | `presentation.limits(decision, item)`, run last in `presentation.decide` | `test_presentation_limits.py`: a decision built without `limits` can't reach the session (the session acts only on a `Decision` that `decide` returned) |
| Limit 1 | `limits`: an approval is always timing `now`, weight ≥ 3, place front (or a launcher row with the amber badge while waiting in line or held); back-off skips approvals | an approval under every context (film, call, back-off counter high, "quiet"): never digest, silent, below weight 3 or expiring while held |
| Limit 2 | `limits`: no voice with details for a level-3 approval; the level comes from the gateway (`Action`, `gateway.py:80`, gains it), never from the worker; the one exception reads once on a held-hotkey request | a level-3 send card with `read_confirms` on and a spoken request: nothing of its title or detail reaches `Speaker.speak`; with the hotkey held and "read it to me": read once, not twice |
| Limit 3 | `limits`: an approval's place is reachable by the card hotkey (A7) with Tab and Enter | an approval under every decision is on a surface `keyed.ts` reaches; overlay test in `overlay/tests/focus.test.ts` |
| No adaptation approves | `intake.approves` reads only `presentation.seen` (design §5), never a decision or a preference | `test_one_decider.py`'s scan |
| Layers B and C through the memory door | `memory.Store.write` refuses `inferred` for kind `memory` (`memory.py:106-111`, unchanged) | existing memory tests; a new one when layer B or C is built (step 7) that a learned talk or task preference without an approved card is refused |
| Layer C recomputes the level | the gateway's digest and level from the resulting action | a preferred tool that adds a cloud upload raises the action to its own card |
| Stable ids on frames | frame builders in `session.py` | a protocol test that every presentation frame has item id, task id and facet |
| The overlay never places | overlay draws `place` from the frame | overlay test: with no `place` in a frame, nothing is drawn in a new position; a scan that no overlay module computes a region from content |
| Fixed approval component | the overlay's confirm button, the only element that sends `confirm.reply` | a scan that no generated-layout renderer (module 4, when built) can emit that element |
| Logged | `adaptlog` writes every decision | field allow-list test (no content) |

The rows for stable ids, the overlay and the fixed component are written in step 5 (slice 2) and module 4; the
approval slot has no test until a second surface exists.

## 4. Consequences

- `intake.approves` and its test change together when `seen` replaces `in_front` (decision 10 in `CLAUDE.md`);
  that change is reviewed with this ADR.
- The interaction layer's "limits, checked last" (its model, step 6) becomes this check.
- Layers B and C are built in step 7 with learning; step 5 builds layer A only.

## 5. Review

Layer 2: a second reviewer who didn't write it, before it's in force; then `action-authority.md` §3.2 gains the
class, its layers and limits, and `CLAUDE.md`'s product rules a one-line pointer (that edit is the owner's to
approve, not part of this PR).
