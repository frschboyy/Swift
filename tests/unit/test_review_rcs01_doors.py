"""Independent re-review of the RCS-01 fix (06a897b): what a yes heard, said with the hotkey or typed does to a card
that isn't on screen and in front. Each xfail is a finding in docs/audit/findings.yaml (RCR-01 on); strict, so the fix
turns it into a pass and the mark must go. The plain tests are what the review found already holds."""

from __future__ import annotations

import ast
import asyncio
import time
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import test_runs as runs
from test_card_timing import seen
from test_corrections import make, press_and_say, start

from swift.attention import Attention, wait_answer
from swift.executors.base import ExecEvent, ExecResult
from swift.ipc.protocol import Message
from swift.parked import ParkedThreads
from swift.session import HANDS_FREE_APPROVE_HINT

AUDIO = np.zeros(1600, dtype=np.int16)  # 0.1 s
SRC = Path(__file__).resolve().parents[2] / "src" / "swift"


async def _card(drawn: bool = True) -> tuple[Any, Any, Any, Any, str]:
    """Swift's own card, as the real backend runs it (``require_seen``); ``drawn``: the overlay said so."""
    session, out, _records, calendar, _agent, stt = make(attention=Attention(require_seen=True), parked=ParkedThreads(None))
    await start(session, out, stt)
    rid = out.last("confirm.request")["request_id"]
    if drawn:
        await session.handle(seen(rid))
        await _read()
    return session, out, calendar, stt, rid


async def _worker_cards(agent_cls: Any = runs.Agent) -> tuple[Any, Any, Any, Any]:
    attention = Attention(require_seen=True)
    session, out, _records, agent, stt = runs.make(agent_cls, attention=attention)
    agent.attention = attention
    return session, out, agent, stt


async def _two_workers() -> tuple[Any, Any, Any, Any, str, str]:
    """Two requests' cards: the first on screen and drawn, the second behind it."""
    session, out, agent, stt = await _worker_cards()
    a = await runs.started(session, out, agent, stt, "Hey Swift, tidy the readme with a card")
    b = await runs.started(session, out, agent, stt, "Hey Swift, research the history of tea with a card")
    agent.runs[a]["ask"].set()
    await runs.until(lambda: runs.sent_for(out, a, "confirm.request"))
    agent.runs[b]["ask"].set()
    await runs.until(lambda: len(session._cards) == 2)
    await session.handle(seen(f"{a}:1"))
    await _read()
    return session, out, agent, stt, f"{a}:1", f"{b}:1"


async def _read() -> None:
    """The owner sees the card before answering it: words begun before it was drawn are not for it (RCR-02)."""
    await asyncio.sleep(0.15)


async def _say(session: Any, stt: Any, text: str) -> None:
    stt.text = text
    await session.hear_wake(AUDIO, time.monotonic())
    await asyncio.sleep(0.15)


async def _hotkey(session: Any, stt: Any, text: str, while_held: Any) -> None:
    """The hotkey held on the card; ``while_held`` happens between the press and the release."""
    await session.handle(Message("ptt", {"state": "down"}))
    await asyncio.sleep(0.01)
    await while_held()
    stt.text = text
    await session.handle(Message("ptt", {"state": "up"}))
    await asyncio.sleep(0.2)


async def _door(door: str, session: Any, stt: Any) -> None:
    if door == "hands-free":
        await _say(session, stt, "Swift, yes")
    else:
        await press_and_say(session, stt, "approve")
        await asyncio.sleep(0.1)


async def _heard_while(session: Any, text: str, meanwhile: Any) -> None:
    """``text`` heard; ``meanwhile`` happens while it is being transcribed."""
    stt, began, go = session.transcriber, asyncio.Event(), asyncio.Event()
    real = stt.transcribe

    async def slow(audio: Any) -> Any:
        began.set()
        await go.wait()
        stt.text = text
        return await real(audio)

    stt.transcribe = slow
    hearing = asyncio.create_task(session.hear_wake(AUDIO, time.monotonic()))
    await began.wait()
    await meanwhile()
    go.set()
    await hearing
    await asyncio.sleep(0.15)


async def _end(session: Any) -> None:
    for run in session._live():
        if run.task is not None:
            run.task.cancel()
    await asyncio.sleep(0.02)


# ---- what holds --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("door", ["hands-free", "hotkey"])
async def test_a_yes_on_a_drawn_card_still_approves(door: str) -> None:
    session, _out, calendar, stt, _rid = await _card()
    await _door(door, session, stt)
    assert calendar.created


@pytest.mark.parametrize("door", ["hands-free", "hotkey"])
async def test_a_card_drawn_long_ago_still_takes_a_yes(door: str) -> None:
    """The rule is "on screen and in front now", not "the owner touched it lately": an owner who only read for ten
    minutes, with the card still drawn, is not refused."""
    session, _out, calendar, stt, _rid = await _card()
    session._drawn.seen_at -= 600
    await _door(door, session, stt)
    assert calendar.created


async def test_a_click_on_a_card_not_yet_acknowledged_still_approves() -> None:
    """It was on the thing: a click needs no check of what was drawn."""
    session, _out, calendar, _stt, rid = await _card(drawn=False)
    await session.handle(Message("confirm.reply", {"request_id": rid, "decision": "approve"}))
    await asyncio.sleep(0.1)
    assert calendar.created


@pytest.mark.parametrize("why", ["away", "call"])
@pytest.mark.parametrize("door", ["hands-free", "hotkey", "typed", "debug", "click"])
async def test_a_held_card_takes_no_yes_from_any_door(door: str, why: str) -> None:
    session, _out, calendar, stt, rid = await _card()
    await session.hold_cards(True, why)
    if door == "typed":
        await session.handle(Message("text", {"text": "Swift, approve"}))
    elif door == "debug":
        session.debug_executor = session.executor
        await session.handle(Message("debug.say", {"text": "approve"}))
    elif door == "click":
        await session.handle(Message("confirm.reply", {"request_id": rid, "decision": "approve"}))
    else:
        await _door(door, session, stt)
    await asyncio.sleep(0.1)
    assert calendar.created == []
    await _end(session)


async def test_a_worker_card_is_refused_while_held_and_taken_once_redrawn() -> None:
    """The executor's card (a step or plan card is one too: the same ``_decide``), not Swift's own."""
    session, _out, agent, stt, a, _b = await _two_workers()
    await session.hold_cards(True, "call")
    await session.handle(seen(""))
    await _say(session, stt, "Swift, yes")
    assert agent.answers == {}
    await session.hold_cards(False, "call")
    await session.handle(seen(a))
    await _read()
    await _say(session, stt, "Swift, yes")
    assert agent.answers == {a: True}
    await _end(session)


@pytest.mark.parametrize("door", ["hands-free", "hotkey"])
async def test_a_hold_that_begins_before_the_words_are_known_refuses_them(door: str) -> None:
    session, _out, calendar, stt, _rid = await _card()

    async def hold() -> None:
        await session.hold_cards(True, "away")

    if door == "hands-free":
        await _heard_while(session, "Swift, yes", hold)
    else:
        await _hotkey(session, stt, "approve", hold)
    assert calendar.created == []
    await _end(session)


async def test_a_hands_free_yes_while_locked_approves_nothing() -> None:
    session, _out, calendar, stt, _rid = await _card()
    session.locked_now = lambda: True
    await _say(session, stt, "Swift, yes")
    assert calendar.created == []
    await _end(session)


# ---- what doesn't ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("door", ["hands-free", "hotkey"])
@pytest.mark.parametrize("how", ["never drawn", "drawn, then hidden", "overlay gone", "hold over, not redrawn"])
async def test_a_card_the_overlay_does_not_show_takes_no_yes(how: str, door: str) -> None:
    session, _out, calendar, stt, _rid = await _card(drawn=how != "never drawn")
    if how == "drawn, then hidden":
        await session.handle(seen(""))
    elif how == "overlay gone":
        session.overlay_gone()
    elif how == "hold over, not redrawn":
        await session.hold_cards(True, "call")
        await session.handle(seen(""))
        await session.hold_cards(False, "call")
    await _door(door, session, stt)
    assert calendar.created == [], f"{how}: {door} approved it"


async def test_a_worker_card_the_overlay_does_not_show_takes_no_yes() -> None:
    session, _out, agent, stt, _a, _b = await _two_workers()
    session.overlay_gone()
    await _say(session, stt, "Swift, yes")
    answers = dict(agent.answers)
    await _end(session)
    assert answers == {}


@pytest.mark.parametrize("drawn", [False, True])
async def test_a_yes_said_before_a_card_came_on_screen_is_not_for_it(drawn: bool) -> None:
    """Said while the first card was on screen; it was rejected with a click while the words were transcribed."""
    session, _out, agent, _stt, a, b = await _two_workers()

    async def answered() -> None:
        await session.handle(Message("confirm.reply", {"request_id": a, "decision": "reject"}))
        await asyncio.sleep(0.05)
        if drawn:
            await session.handle(seen(b))

    await _heard_while(session, "Swift, yes", answered)
    answers = dict(agent.answers)
    await _end(session)
    assert answers == {a: False}


async def test_a_yes_heard_while_the_card_was_held_is_not_for_it_after_the_hold() -> None:
    session, _out, calendar, _stt, rid = await _card()
    await session.hold_cards(True, "call")
    await session.handle(seen(""))

    async def back() -> None:
        await asyncio.sleep(0.05)  # the clock ticks in 15 ms steps on Windows; the owner is slower than that
        await session.hold_cards(False, "call")
        await session.handle(seen(rid))

    await _heard_while(session, "Swift, yes", back)
    assert calendar.created == []


class _TwoAtOnce(runs.Agent):
    """A run whose two tool calls each ask at once (Claude Code's parallel calls)."""

    async def _work(self, run_id: str, run: dict[str, Any]) -> ExecResult:
        async def ask(n: int) -> None:
            rid = f"{run_id}:{n}"
            future = run["pending"][rid] = asyncio.get_running_loop().create_future()
            run["queue"].put_nowait(ExecEvent("confirm", f"Edit {n}", request_id=rid, detail="", tool="Edit"))
            self.answers[rid] = await wait_answer(self.attention, rid, future, 120.0)

        try:
            run["queue"].put_nowait(ExecEvent("step", "Reading", activity="reading"))
            await run["ask"].wait()
            await asyncio.gather(ask(1), ask(2))
            return ExecResult("done", "Done.")
        finally:
            run["queue"].put_nowait(None)


async def test_the_hotkey_never_approves_a_card_set_aside_while_it_recorded() -> None:
    session, out, agent, stt = await _worker_cards(_TwoAtOnce)
    run = await runs.started(session, out, agent, stt, "Hey Swift, tidy the readme")
    agent.runs[run]["ask"].set()
    await runs.until(lambda: len(session._cards) == 2)
    first, second = f"{run}:1", f"{run}:2"
    await session.handle(seen(first))

    async def later() -> None:
        await session._skip_card(first)  # "Later", or its countdown ran out
        await session.handle(seen(second))

    await _hotkey(session, stt, "approve", later)
    answers = dict(agent.answers)
    await _end(session)
    assert first not in answers, "a card in the stack was approved"


@pytest.mark.xfail(strict=True, reason="RCR-04: a hidden card is rejected, stopped or changed by what is heard")
@pytest.mark.parametrize("said", ["no", "stop", "Swift, make it Friday at three"])
async def test_what_is_heard_on_a_call_does_not_answer_the_hidden_card(said: str) -> None:
    session, _out, _calendar, stt, rid = await _card()
    await session.hold_cards(True, "call")
    await session.handle(seen(""))
    await _say(session, stt, said)
    front = session._open_confirm()
    await _end(session)
    assert front == rid, f"{said!r} answered a card nobody can see"


@pytest.mark.parametrize("why", ["away", "call"])
async def test_the_correction_offer_takes_no_yes_during_a_hold(why: str) -> None:
    from test_front_rules import _correction_offered

    session, _out, agent, stt, _other = await _correction_offered()
    before = len(agent.requests)
    await session.hold_cards(True, why)
    await _say(session, stt, "yes")
    began = len(agent.requests) - before
    await runs.finish_all(session, agent)
    assert began == 0


async def test_a_hotkey_yes_that_ends_after_the_screen_locked_approves_nothing() -> None:
    session, _out, calendar, stt, _rid = await _card()

    async def lock() -> None:
        session.locked_now = lambda: True  # the monitor hasn't polled yet, so no hold

    await _hotkey(session, stt, "approve", lock)
    assert calendar.created == []


@pytest.mark.parametrize("door", ["hands-free", "hotkey"])
async def test_the_refusal_of_a_held_card_does_not_ask_for_the_words_it_refuses(door: str) -> None:
    session, out, _calendar, stt, _rid = await _card()
    await session.hold_cards(True, "call")
    await _door(door, session, stt)
    hint = out.last("confirm.voice")["text"]
    await _end(session)
    assert hint != HANDS_FREE_APPROVE_HINT


async def test_a_second_confirmation_does_not_carry_over_a_hold() -> None:
    session, _out, calendar, stt, rid = await _card()
    stt.noise_db = -30.0
    await _say(session, stt, "Swift, approve")  # "say approve again"
    await session.hold_cards(True, "away")
    await session.handle(seen(""))
    await _say(session, stt, "Swift, approve")  # refused, as it should be
    await session.hold_cards(False, "away")
    await session.handle(seen(rid))
    await _read()
    await _say(session, stt, "Swift, approve")
    assert calendar.created == [], "one yes in a noisy room approved it"


async def test_a_second_confirmation_does_not_survive_a_hold_with_nothing_said() -> None:
    """The same with no yes during the hold: the card left the screen, so its "say it again" left with it."""
    session, _out, calendar, stt, rid = await _card()
    stt.noise_db = -30.0
    await _say(session, stt, "Swift, approve")  # "say approve again"
    await session.hold_cards(True, "away")
    await session.hold_cards(False, "away")
    await session.handle(seen(rid))
    await _read()
    await _say(session, stt, "Swift, approve")
    assert calendar.created == []


async def test_a_quick_hold_leaves_the_two_records_of_seen_agreeing() -> None:
    """On and off before the overlay answers: ``Drawn`` is the one record, so the next ack counts the card as seen
    again and its countdown runs (before, ``Attention`` kept a copy that never heard it)."""
    session, _out, _calendar, _stt, rid = await _card()
    await session.hold_cards(True, "call")
    assert session._drawn.seen is None  # hidden at once, not at the overlay's next word
    await session.hold_cards(False, "call")
    await session.handle(seen(rid))
    counted, drawn = session.attention._seen(rid), session._drawn.seen
    await _end(session)
    assert counted and drawn == rid


async def test_an_acknowledgement_of_a_frame_older_than_the_hide_does_not_count() -> None:
    session, _out, _calendar, _stt, rid = await _card()
    await session.hold_cards(True, "call")
    older = Message("screen", {"n": session._drawn.n - 1, "stage": "confirm", "run_id": "", "confirm": rid, "ask_id": ""})
    await session.handle(older)
    assert session._drawn.seen is None and not session.attention._seen(rid)
    await _end(session)


def test_every_caller_of_approves_says_whether_the_thing_is_in_front() -> None:
    silent = [
        f"{path.name}:{node.lineno}"
        for path in SRC.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "approves"
        and not any(k.arg == "in_front" for k in node.keywords)
    ]
    assert not silent, silent
