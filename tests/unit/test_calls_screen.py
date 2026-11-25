"""Halo A3, the screen side (seam): frames the real session and Lifecycle send during a call go through the overlay's own
reducers (overlay/tests/seam/replay.ts). Held: a moon pill with an OK badge, no card, no stack. After: one digest."""

from __future__ import annotations

import asyncio
import types

from swift.attention import Attention
from swift.ipc.protocol import Message
from swift.lifecycle import Lifecycle
from swift.parked import ParkedThreads
from test_corrections import finish, make, start
from test_seam_replay import _screen


async def test_a_held_ok_shows_as_a_pill_with_an_ok_badge_and_the_digest_comes_after_the_call() -> None:
    session, out, records, calendar, _agent, stt = make(attention=Attention(), parked=ParkedThreads(None))
    life = Lifecycle(session, out)
    life.monitor = types.SimpleNamespace(state="here", listening_allowed=True, reason="input")  # type: ignore[assignment]
    await life.set_call(True, 0)
    await start(session, out, stt)  # the OK arrives during the call
    await asyncio.sleep(0.01)
    screen = _screen(out)
    assert screen["holdPill"] == "Holding 1 till your call ends" and screen["holdOk"] is True, screen
    assert screen["stackShown"] is False and screen["confirm"] is None  # no card, no stack over the shared screen
    assert screen["digest"] is None and records == [] and calendar.created == []  # nothing approved, nothing drawn yet
    await life.set_call(False, 2520)
    screen = _screen(out)
    # Released: the OK is the card in front again, for the owner to answer; nothing else waited, so no digest.
    assert screen["holdPill"] is None and screen["confirm"] == out.last("confirm.request")["request_id"], screen
    assert screen["digest"] is None
    await session.handle(Message("confirm.reply", {"request_id": out.last("confirm.request")["request_id"], "decision": "reject"}))
    await finish(session)
    assert calendar.created == []


def _frames(*pairs: tuple[str, dict]) -> types.SimpleNamespace:
    return types.SimpleNamespace(messages=[Message(t, d, n=i + 1) for i, (t, d) in enumerate(pairs)])


_HERE = {"state": "here", "reason": "input", "listening": True, "wake": True}
_LATER = {"id": "card:x:1", "kind": "later", "title": "Add Sam to Friday", "reason": "later", "since_ms": 1, "thread_id": "t1"}
_DUE = {"id": "due:7", "kind": "due", "title": "Tea research", "reason": "due", "since_ms": 2, "thread_id": None}


def test_what_waited_through_a_call_is_one_digest_with_the_ok_first_and_the_stack_stays_hidden_until_then() -> None:
    during = _screen(_frames(("presence", {**_HERE, "call": True}), ("stack", {"items": [_DUE, _LATER]})))
    assert during["holdPill"] == "Holding 2 till your call ends" and during["holdOk"] is True and during["stackShown"] is False
    after = _screen(_frames(("presence", {**_HERE, "call": True}), ("stack", {"items": [_DUE, _LATER]}), ("presence", _HERE),
                            ("call.end", {"seconds": 2520})))
    assert after["holdPill"] is None and after["stackShown"] is True
    digest = after["digest"]
    assert digest["origin"] == "While you were in your call · 42 min" and [r["ok"] for r in digest["rows"]] == [False, True]
    assert digest["first"] == "card:x:1"  # "Go through them" opens the OK, which then asks as any card does
    away = _screen(_frames(("presence", {**_HERE, "call": True}), ("stack", {"items": [_LATER]}),
                           ("presence", {**_HERE, "state": "away", "reason": "locked"}), ("call.end", {"seconds": 60})))
    assert away["digest"] is None  # not drawn to an empty room; it waits in the stack
