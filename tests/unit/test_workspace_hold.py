"""ADR-023 stage 2: watching a film or a game holds what Swift would show, like a call (``workspace.py``,
``Lifecycle.set_watching``). Product rule: nothing held is on screen, so nothing held approves, by any door; a hold
other than away keeps what the owner said (owner, 2026-11-29). Each rule test fails with its guard removed: the hold's
``_away`` for watching (``Session.hold_cards``), and the said-before-drawn check (``onscreen.card``) for a summon."""

from __future__ import annotations

import asyncio
import types

import pytest
from test_card_timing import seen
from test_corrections import make
from test_review_rcs01_doors import _card, _door, _end, _hotkey, _say

from swift import calls
from swift.calls import CallWatch
from swift.attention import Attention
from swift.ipc.protocol import Message
from swift.lifecycle import Lifecycle
from swift.parked import ParkedThreads


# ---- the product rule: a held card takes no yes ----------------------------------------------------------------


@pytest.mark.parametrize("door", ["hands-free", "hotkey", "typed", "click"])
async def test_while_watching_a_held_card_takes_no_yes_from_any_door(door: str) -> None:
    session, _out, calendar, stt, rid = await _card()
    await session.hold_cards(True, "watching")
    if door == "typed":
        await session.handle(Message("text", {"text": "Swift, approve"}))
    elif door == "click":
        await session.handle(Message("confirm.reply", {"request_id": rid, "decision": "approve"}))
    else:
        await _door(door, session, stt)
    await asyncio.sleep(0.1)
    assert calendar.created == []
    await _end(session)


async def test_a_hotkey_summon_shows_the_held_card_but_its_own_yes_is_not_for_it() -> None:
    """The hotkey lifts the watching hold (``on_owner``: ``Lifecycle.owner_here``); the card comes back and is drawn
    while the key is held.
    "approve" in that same press began before the card was on screen, so it approves nothing (``said_at``)."""
    session, _out, calendar, stt, rid = await _card()
    await session.hold_cards(True, "watching")
    await session.handle(seen(""))

    async def lift() -> None:
        await session.hold_cards(False, "watching")

    lifts: list[asyncio.Task[None]] = []
    session.on_owner = lambda: lifts.append(asyncio.get_running_loop().create_task(lift()))

    async def drawn() -> None:
        await asyncio.sleep(0.05)  # the clock ticks in 15 ms steps on Windows
        await session.handle(seen(rid))

    await _hotkey(session, stt, "approve", drawn)
    assert session._open_confirm() == rid and not session._away  # summoned: it's back on screen
    assert calendar.created == []
    await _say(session, stt, "Swift, yes")  # now said to the card on screen
    assert calendar.created


async def test_a_card_arriving_while_watching_is_held_not_drawn() -> None:
    from test_corrections import start

    session, out, records, calendar, _agent, stt = make(attention=Attention(), parked=ParkedThreads(None))
    await session.hold_cards(True, "watching")
    await start(session, out, stt)
    card = out.last("confirm.request")
    assert out.last("confirm.hold") == {"request_id": card["request_id"], "held": True}
    assert any(i["id"] == f"card:{card['request_id']}" and i["reason"] == "held" for i in out.last("stack")["items"])
    assert records == [] and calendar.created == []
    await session.hold_cards(False, "watching")
    assert out.last("confirm.hold") == {"request_id": card["request_id"], "held": False}
    await _end(session)


# ---- the owner is still here: what they said is kept (Q8) --------------------------------------------------------


@pytest.mark.parametrize(("whys", "forgets"), [
    (["watching"], 0),
    (["call"], 0),
    (["away"], 1),
    (["call", "away"], 1),  # the screen locks during a call: away begins, so it forgets
    (["away", "away"], 1),  # an idle/here flip while away: nothing new to forget (review 7ab2b70 finding 7)
])
async def test_only_away_forgets_what_was_said(whys: list[str], forgets: int) -> None:
    session, *_ = make(attention=Attention(), parked=ParkedThreads(None))
    forgot: list[bool] = []
    session.dialogue.forget = lambda: forgot.append(True)  # type: ignore[method-assign]
    for why in whys:
        await session.hold_cards(True, why)
    assert len(forgot) == forgets


# ---- the lifecycle -----------------------------------------------------------------------------------------------


def _life() -> tuple[Lifecycle, list[tuple[bool, str]], list[Message]]:
    holds: list[tuple[bool, str]] = []
    sent: list[Message] = []

    async def hold_cards(h: bool, why: str = "away") -> None:
        holds.append((h, why))

    async def send(msg: Message) -> None:
        sent.append(msg)

    life = Lifecycle(types.SimpleNamespace(listening_paused=False, hold_cards=hold_cards), send)
    life.monitor = types.SimpleNamespace(state="here", listening_allowed=True, reason="input")  # type: ignore[assignment]
    return life, holds, sent


async def test_watching_holds_says_so_and_ends_with_its_digest() -> None:
    life, holds, sent = _life()
    await life.set_watching(True, 0)
    assert holds[-1] == (True, "watching")
    assert sent[-1].type == "presence" and sent[-1].data["watching"] is True
    await life.set_watching(False, 1800)
    assert holds[-1] == (False, "watching")
    assert sent[-2].type == "presence" and "watching" not in sent[-2].data
    assert sent[-1].type == "call.end" and sent[-1].data == {"seconds": 1800, "why": "watching"}


async def test_asking_swift_something_lifts_watching_until_the_next_film() -> None:
    life, holds, _ = _life()
    await life.set_watching(True, 0)
    await life.summoned()
    assert holds[-1] == (False, "watching")
    await life.set_watching(False, 60)
    await life.set_watching(True, 0)
    assert holds[-1] == (True, "watching")


async def test_talking_to_swift_while_watching_touches_presence_and_lifts_the_hold() -> None:
    life, holds, _ = _life()
    touched: list[bool] = []
    life.monitor.touch = lambda: touched.append(True)  # type: ignore[union-attr]
    life.owner_here()  # not watching: presence only
    await life.set_watching(True, 0)
    life.owner_here()
    await asyncio.sleep(0.01)
    assert touched == [True, True] and holds[-1] == (False, "watching")


async def test_asking_swift_something_does_not_lift_a_call() -> None:
    life, holds, _ = _life()
    await life.set_call(True, 0)
    await life.summoned()
    assert holds[-1] == (True, "call")


async def test_a_call_wins_over_watching_and_away_over_both() -> None:
    life, holds, sent = _life()
    await life.set_watching(True, 0)
    await life.set_call(True, 0)
    assert holds[-1] == (True, "call")
    assert sent[-1].data.get("call") is True and "watching" not in sent[-1].data
    life.monitor.state = "away"  # type: ignore[union-attr]
    await life.set_call(False, 60)
    assert holds[-1] == (True, "away")


def test_busy_and_d3d_are_not_presenting() -> None:
    """Workspace spike finding 1: every full-screen film read BUSY, so the call hold held through films."""
    assert calls._PRESENTING == {4}


# ---- the screen (seam): frames through the overlay's own reducers (overlay/tests/seam/replay.ts) ----------------


async def test_an_ok_arriving_while_watching_is_a_pill_not_a_card_and_comes_back_after() -> None:
    from test_calls_screen import finish
    from test_corrections import start
    from test_seam_replay import _screen

    session, out, records, calendar, _agent, stt = make(attention=Attention(), parked=ParkedThreads(None))
    life = Lifecycle(session, out)
    life.monitor = types.SimpleNamespace(state="here", listening_allowed=True, reason="input")  # type: ignore[assignment]
    await life.set_watching(True, 0)
    await start(session, out, stt)  # the OK comes due during the film
    await asyncio.sleep(0.01)
    screen = _screen(out)
    assert screen["holdPill"] == "Holding 1 while you watch" and screen["holdOk"] is True, screen
    assert screen["stackShown"] is False and screen["confirm"] is None  # nothing over the film
    assert records == [] and calendar.created == []
    await life.set_watching(False, 1800)
    screen = _screen(out)
    assert screen["holdPill"] is None and screen["confirm"] == out.last("confirm.request")["request_id"], screen
    await session.handle(Message("confirm.reply", {"request_id": out.last("confirm.request")["request_id"], "decision": "reject"}))
    await finish(session)
    assert calendar.created == []


# ---- review 695cdfbb ------------------------------------------------------------------------------------------


async def test_one_watching_poll_does_not_hold_it_takes_five_seconds() -> None:
    """#2: a single Immersive reading (alt-tab through a game) mustn't hold, or Swift's open question goes to the stack."""
    from test_calls import Clock, FakeProbe

    probe, clock, changes = FakeProbe(), Clock(), []

    async def on_change(on: bool, seconds: float) -> None:
        changes.append(on)

    watch = CallWatch(probe, on_change, clock=clock, in_s=5.0, out_s=10.0, what="workspace")
    probe.on = True
    await watch.poll()
    clock.t += 2
    probe.on = False
    await watch.poll()  # one poll: nothing
    probe.on = True
    for _ in range(3):
        await watch.poll()
        clock.t += 2
    assert changes == []  # 4 s on so far
    await watch.poll()
    assert changes == [True]


async def test_watching_is_not_said_while_the_screen_is_locked() -> None:
    """#9: locked during a film, the tray says locked, not watching."""
    life, _holds, sent = _life()
    await life.set_watching(True, 0)
    life.monitor.state = "away"  # type: ignore[union-attr]
    await life.announce()
    assert "watching" not in sent[-1].data
