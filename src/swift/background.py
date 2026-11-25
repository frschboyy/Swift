"""A problem with a run nobody asked for (ADR-019 §8.4): Failed, with Swift's origin on the card.

Two kinds of run start unasked today: the scheduler's due items (timers, alarms, reminders: this module) and the
weekly improvement pass (``Session.start_own``, source "improve": its failure card carries the same origin, from
``origin_of``). Assumed (halo-b8 README defaults): a due item counts as "scheduled", and its label is the origin's
detail. The cause is one fixed sentence, never the failures table (its causes are about the AI service, wrong for a
timer: review note 5) and never the exception's words (they can carry a path or a name; swift.log keeps no content).

The card is Swift's own: sent outside any request (never the thread of the request in front, review item 2) and
only when a due card could be shown (``Session._due_blocked``), so it never replaces a card or question in front.
With the overlay gone it is dropped (logged): the item was fired but never shown, so it comes back at restart.
"""

from __future__ import annotations

import asyncio
from typing import Any

from loguru import logger

from swift.failures import Failure
from swift.ipc.protocol import outbound

FAILED = Failure(
    "background_failed", "Swift couldn't show it", "Something Swift runs on its own came due, but Swift couldn't show it.",
    "It will come up again when Swift restarts.", retry=False,
)
IMPROVE = {"origin": "scheduled", "origin_detail": "Improve speech recognition"}
WAIT_S = 1.0


def origin_of(record: dict[str, Any] | None) -> dict[str, str | None]:
    """The origin fields of a failure card: Swift's own for the improvement pass, else none (the owner asked).
    Swift's own card carries no ``detail`` (RCS-06): the local log keeps it."""
    return IMPROVE | {"detail": None} if (record or {}).get("source") == "improve" else {}


async def show(session: Any, waiting: dict[int, str]) -> None:
    """The one Failed card for the due items ``waiting`` (id: label), once nothing is in front of it: what fails
    while it waits joins it. It waits as long as it's blocked, like a due card; dropped, it comes back at restart."""
    try:
        while (blocked := session._due_blocked()) is not None:
            if blocked == "overlay":
                logger.info("background failure dropped", why="overlay")
                return
            await asyncio.sleep(WAIT_S)
        first, *more = waiting.values()
        label = f"{first} and {len(more)} more" if more else first
    finally:
        waiting.clear()  # whatever fails from here on is a new card's
    with session._as(session._none):  # Swift's own: no request's thread, never in a request's replay
        await session._send(outbound("error", **FAILED.as_message(), agent=None, origin="scheduled", origin_detail=label))


def guard(session: Any) -> Any:
    """Wire it in (``backend._make_system``): returns the scheduler's ``on_fire``, and covers the later path too
    (a due card shown after the request in front ends: ``_wait_due``, ``ready``, ``screen``)."""
    show_due = session._show_queued_due
    waiting: dict[int, str] = {}  # due items whose Failed card isn't shown yet: one card, one wait

    def failed(items: list[Any], exc: Exception) -> None:
        logger.info("background failure shown", code=FAILED.code, error=type(exc).__name__)
        alone = not waiting
        waiting.update((item.id, item.title) for item in items)
        if alone and waiting:
            session._background(show(session, waiting))

    async def show_queued_due() -> None:
        items = [item for item, _, _ in session._due]
        try:
            await show_due()
        except Exception as exc:  # not raised into a task nobody awaits: shown, and logged by class
            failed(items, exc)

    session._show_queued_due = show_queued_due

    async def fire(item: Any, missed: bool) -> None:
        try:
            await session.notify_due(item, missed)
        except Exception as exc:
            failed([item], exc)
            raise  # the scheduler logs it, as before

    return fire
