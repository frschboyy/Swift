# ADR-023: Cards that make room

- **Status:** Proposed (draft, 2026-11-29). Francis answered its open questions on 2026-11-29 (§5); not built. Accepted once he agrees to start stage 0. **Amended** 2026-12-01 (§6: calls in Sharing).
- **Decided by:** Owner (pending)
- **Date:** 2026-11-29
- **Exploration:** [`2026-11-29-workspace-aware-cards.md`](../explorations/2026-11-29-workspace-aware-cards.md). It holds the evidence, the tables and the build plan; this ADR holds only the decisions.
- **Amends:** ADR-014 §3 (the Busy state becomes the Sharing context; contexts are added); ADR-015 §3.3 (the working card's 30 s collapse) and §9 (the stack becomes the launcher); ADR-018 §2 (places), §4.1 (`TAKES_FRONT` for requests behind) and §5 (Step 2's amber edge); ADR-019 §11 (the pins shelf joins the launcher); Halo A3 (`explore.hold_during_calls` becomes the Sharing context and stops counting as away).
- **Keeps:** every rule in `CLAUDE.md`'s product rules, unchanged. ADR-017: the capsule (orb) is Swift's body. ADR-018: one card in front; the card in front never moves because of something else.

## 1. Why

Cards block a film, Francis's work and normal use of the PC. A background answer comes to the front when it finishes. A due card shows whatever he's doing. A working card stays full size for 30 s. The default anchor covers subtitles. The stack and pins take space all the time. The call hold catches only OK cards, and "presenting" misses a windowed film.

## 2. Decision

1. **Four states for every card: Active, Minimized, Parked, Hidden** (exploration §4). Only Active takes a yes. Changing state never loses a card or its progress, because the backend replays the card when it becomes Active again.
2. **The backend owns the workspace context: Free, Working, Immersive, Sharing,** per monitor (§5). It reads only window geometry, the desktop's class name, input time, whether the front window's process plays audio, the call apps holding the microphone, and Windows' notification state. It never reads titles, content, URLs, screenshots or media titles. The context goes to the overlay in `presence`.
3. **Anything that can take a yes changes state only on the backend's say,** through the existing hold (`Attention.set_held`, `drawn.hide`, `confirm.hold`). The overlay may minimize, move or hide only things that can't take a yes.
4. **Three notification tiers:** indicator, notice, card (§7). An OK card is never a notice; an Approve button appears only on the Active card.
5. **One launcher** replaces the compressed stack, the pins shelf and the 20 s Ready edges: a pill in the corner, collapsed by default, opened only on purpose, listing Needs you, Running, Ready, Pinned and History (§8.1).
6. **Placement steps aside:** never over an Immersive window's middle third or bottom 20 %; the other monitor first; a default home in the bottom right.
7. **A visibility setting:** Adaptive (the default), Minimal, Visible. Visible still steps aside for a full-screen window. No context or setting changes an approval level.
8. **The workspace hold is not "away":** Francis is present, so what he said is kept and listening stays on (except in Sharing). `onscreen.card` must refuse a held card by reading the hold itself, not `_away`.

## 3. Relationship with ADR-018 Step 2 and review item g

A held card here is not drawn as a card; it is a launcher row, an indicator and, while Immersive, a 7 s notice with no Approve, so the overlay and the backend can't disagree about whether it is in front. Stages 0 to 5 can be built before g. Only "nothing swaps under the pointer" for approvable cards, and the silent refusals at `presenter.ts:273–277`, still need g. Step 2's amber edge is superseded by the launcher's amber row (Francis, 2026-11-29).

## 4. Product-rule review

Stage 2 (the workspace hold, separated from away) and stage 3 (`TAKES_FRONT` for requests behind) touch the code paths of the on-screen rule. Each is reviewed by someone other than its author, and each has a rule test that fails with its guard removed.

## 5. Owner's decisions

2026-11-29, the exploration's §11a: bottom-right home; Visible steps aside for full screen only; a timer while watching chimes with a one-line notice in the film's top corner; an OK from a request behind while watching is held, with a soft chime and a top-right notice pill that goes within 7 s (no Approve on it); the launcher opens with a single click; Step 2's amber edge is replaced; "Got it" stays 3 s; the call hold stops counting as away.

## 6. Amendment, 2026-12-01: calls in Sharing

Francis, 2026-12-01 (the design [`calls-cards-and-typing.md`](../design/calls-cards-and-typing.md), decisions D1-D7):
during a call Swift keeps showing its cards and the owner can answer by typing.

1. **Sharing because of a call reads like Working** in §6 of the exploration (the full table: the design's §2a), since every Swift window is excluded from screen capture. Speech and hands-free listening stay off; push-to-talk works. A due timer's chime is off and its notice shows.
2. **Presenting keeps Sharing as written** (held), because a projector or mirrored display shows excluded windows.
3. **If the overlay reports that capture exclusion failed,** a call falls back to the hold.
4. **Typed words still never approve.** A card or Swift's question is approved by a click or Tab+Enter on its own button (foundation decisions 1 and 2).
5. Built behind `explore.during_calls` (`off`, `hold`, `type`), default `off` until its owner checks pass, then `type`. Not built.
