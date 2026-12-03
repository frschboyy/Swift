"""An approval the backend refused because its OK wasn't in front (claude/rule-gaps, gap 1).

CLAUDE.md: nothing approves unless the thing is on screen and in front, and the backend enforces it
(``intake.approves``). A click is on the thing, so a refused click means the screen and the backend disagree:
it approves nothing, and that OK comes to the front with ``STILL_WAITING`` so the next click there approves it.
"""

from __future__ import annotations

from typing import Any

from loguru import logger

from swift import intake, onscreen

STILL_WAITING = "Still waiting: click again to approve."  # a click the backend saw off the front
# Said or pressed while the card wasn't on screen and in front (held, not drawn yet, or another card): saying the
# same words again would be refused again, so the hint says why instead (RCR-07).
NOT_SHOWN = "Not approved: this card wasn't on screen when you answered. Answer it again while you can see it."


def card_hint(reason: str | None, typed_hint: str, hands_free_hint: str) -> str:
    """What a card says when ``intake.approves`` refused an approve on it."""
    return NOT_SHOWN if reason in ("not_in_front", "not_present") else typed_hint if reason == "typed" else hands_free_hint


async def click(session: Any, request_id: str, approve: bool, source: str) -> bool:
    """A click on a card's Approve: True when it was refused (the card is brought forward instead)."""
    if not approve or source != "click":
        return False  # the other doors already asked ``approves`` about the card in front
    in_front = onscreen.card(session, request_id, clicked=True)
    verdict = intake.approves(source, named=False, level=intake.CARD, in_front=in_front, present=onscreen.present(session, source))
    if verdict.allowed:
        return False
    logger.info("approval refused", reason=verdict.reason, source=source)
    await session._open_card(request_id)  # it comes to the front, unanswered
    await session._confirm_phase(request_id)("hint", STILL_WAITING)
    return True


async def question(session: Any, q: Any, verdict: intake.Verdict, typed_hint: str) -> None:
    """Swift's own approval question refused: typed words get the typed hint; off screen, it comes to the front. The
    owner not present (locked before the poll holds it): nothing is said or brought back (REV-RV15-2)."""
    if verdict.reason == "not_present":
        logger.info("approval refused", reason=verdict.reason, kind=q.kind)
        return
    hint = STILL_WAITING if verdict.reason == "not_in_front" else typed_hint
    if hint is typed_hint or (q.owner is not None and await session._bring(q.owner)):
        await session._reask(q, f"{hint} {q.text}")  # typed: never a yes
