"""Independent review of A2, A3 and A12 (2026-11-28): probes of each change's key claim, and the faults found."""

from __future__ import annotations

import asyncio

import pytest
from settling import settled
from test_followup import Scripted, make

from swift.executors.base import ExecEvent
from swift.ipc.protocol import Message


class Carding(Scripted):
    """Each run raises one worker card (``c-<run>``) and finishes once it is answered."""

    def __init__(self) -> None:
        super().__init__()
        self.replies: list[tuple[str, bool]] = []
        self._answered: dict[str, asyncio.Event] = {}

    async def events(self, run_id: str):  # type: ignore[override]
        rid = f"c-{run_id}"
        self._answered[rid] = asyncio.Event()
        yield ExecEvent("confirm", "Run a command on your PC", request_id=rid, detail="dir", tool="Bash")
        await self._answered[rid].wait()

    async def reply(self, request_id: str, approve: bool) -> None:
        self.replies.append((request_id, approve))
        if (ev := self._answered.get(request_id)) is not None:
            ev.set()


async def test_a2_the_first_requests_card_id_never_answers_the_follow_ups_card() -> None:
    spy = Carding()
    session, out, _, records = make(spy)
    await session.handle(Message("debug.ask", {"text": "List my notes folder."}))
    for _ in range(100):
        await asyncio.sleep(0.01)
        if out.last("confirm.request") is not None:
            break
    first = out.last("confirm.request")["request_id"]
    await session.handle(Message("confirm.reply", {"request_id": first, "decision": "approve"}))
    await settled(session)
    assert spy.replies == [(first, True)]
    await session.handle(Message("text", {"text": "And the docs folder?", "thread_id": records[0]["thread"]}))
    for _ in range(100):
        await asyncio.sleep(0.01)
        if out.last("confirm.request")["request_id"] != first:
            break
    card = out.last("confirm.request")
    assert card["run_id"] == "spy-1" and card["request_id"] != first  # the shared run id, its own card id
    assert [r.alive for r in session._runs if r.ui_id == "spy-1"] == [True]  # the finished first one left the rows
    # The first request's card id, replayed under the shared run: nothing reaches the worker, the new card waits.
    await session.handle(Message("confirm.reply", {"request_id": first, "decision": "approve"}))
    await asyncio.sleep(0.05)
    assert spy.replies == [(first, True)] and session.state == "confirm"
    await session.handle(Message("confirm.reply", {"request_id": card["request_id"], "decision": "reject"}))
    await settled(session)
    assert spy.replies[-1] == (card["request_id"], False)
    assert records[1]["approvals"][0]["decision"] == "reject" and len(records[0]["approvals"]) == 1


async def _hangs(*_a: object) -> list:
    await asyncio.Event().wait()  # Google slow or offline: the connector's own deadline is 45 s, with retries
    return []


@pytest.mark.xfail(strict=True, reason="REV-A12-01: the glance's calendar read holds up the overlay's ready (and every frame after it)")
async def test_a12_a_slow_calendar_never_holds_up_a_new_overlay() -> None:
    from types import SimpleNamespace

    from swift.lifecycle import Lifecycle

    session, out, _, _ = make()
    life = Lifecycle(session, session._raw_send)
    life.glance = True  # explore.orb_glance on
    session.tools = SimpleNamespace(calendar=SimpleNamespace(list_events=_hangs))  # type: ignore[assignment]
    session.on_ready = life.announce
    # ipc/server.py awaits each frame's handler before reading the next, so Stop, a click on a card or typed words
    # sent after "ready" wait as long as this does.
    await asyncio.wait_for(session.handle(Message("ready", {"startup_ms": 1})), 1.0)
    assert out.last("stack") is not None
