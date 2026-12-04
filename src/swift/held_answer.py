"""The hotkey held on Swift's own question (FD-01, check 393).

CLAUDE.md: speech with the hotkey held is a gesture (foundation decision 3), and a gesture approves Swift's own
question (level 1). So what is said with the hotkey on that question goes to ``Session._take_answer`` as
``source="voice"``, where ``intake.approves`` decides, never to a new request that would hide the question.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from swift import intake
from swift.ipc.protocol import outbound


def heard_phase(session: Any, q: Any) -> tuple[Any, Callable[..., Awaitable[None]]]:
    """The run ``q`` belongs to, and the phase a recording of its answer reports: "heard" on the question."""
    run = q.owner if q.owner is not None else session._focus or session._none

    async def phase(name: str, text: str = "") -> None:
        if name == "transcribing":
            with session._as(run):
                await session._send(outbound("ask", **q.as_message(), run_id=session._run_id(), open=True,
                                             phase="heard", seconds=0))

    return run, phase


async def answer(session: Any, q: Any, shown: type[Exception]) -> None:
    """Record while the hotkey is held; the words answer ``q`` as a gesture ("voice"). ``shown``: session's
    UserFacingError (passed in: importing session here would be a two-way import)."""
    run, phase = heard_phase(session, q)
    try:
        with session._as(run):
            said = await session._capture_voice({"id": f"answer-{q.id}-ptt"}, phase)
    except shown:
        return
    if said is None or not intake.has_words(said):
        return
    if not await session._take_answer(said, source="voice"):
        session._start_beside(said, source="voice")  # the question went meanwhile: a request, as before
