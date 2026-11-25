"""Independent review of A3 (hold during calls) and §8.4 (the sender): reproductions. Each xfail is a finding in
docs/audit/findings.yaml; strict, so the fix turns it into a pass and the mark must go."""

from __future__ import annotations

import asyncio
import time

import numpy as np
import pytest
from test_corrections import make, start

from swift.attention import Attention
from swift.parked import ParkedThreads
SAMPLE_RATE = 16000


async def _held_card(attention: Attention | None = None):
    session, out, records, calendar, agent, stt = make(attention=attention or Attention(), parked=ParkedThreads(None))
    await start(session, out, stt)
    card = out.last("confirm.request")
    await session.hold_cards(True, "call")  # a call began with the card on screen
    assert session.attention.held
    return session, out, calendar, stt, card["request_id"]


@pytest.mark.parametrize("said", ["Hey Swift, approve", "Swift, yes", "Hey Swift, yes"])
async def test_a_named_yes_heard_on_a_call_does_not_approve_the_held_card(said: str) -> None:
    session, out, calendar, stt, rid = await _held_card()
    stt.text = said
    await session.hear_wake(np.zeros(SAMPLE_RATE // 10, dtype=np.int16), time.monotonic())
    await asyncio.sleep(0.2)
    assert calendar.created == [], f"{said!r} heard while the card was hidden approved it"
    session._task and session._task.cancel()


@pytest.mark.xfail(strict=True, reason="RCS-03: the chime is not held")
async def test_a_due_chime_is_held_during_a_call() -> None:
    from test_seam_replay import _lane, _timer

    session, out, agent, stt, control, sched = _lane()
    session.system_chime = True
    await session.hold_cards(True, "call")
    await session.notify_due(_timer(session, sched), False)
    await asyncio.sleep(0.05)
    assert not [c for c in getattr(control, "calls", []) if "chime" in str(c)], "a chime sounded on the call"


async def test_a_request_and_a_yes_heard_on_a_call_do_not_change_the_pc() -> None:
    from test_runs import finish_all, say
    from test_seam_replay import _lane

    session, out, agent, stt, control, sched = _lane()
    await session.hold_cards(True, "call")
    await say(session, stt, "Hey Swift, turn off the wifi")
    await asyncio.sleep(0.2)
    await say(session, stt, "Swift, yes")
    await asyncio.sleep(0.3)
    assert control.radio_state["wifi"] is True, "Wi-Fi went off from speech on a call, behind a hidden question"
    await finish_all(session, agent)


@pytest.mark.xfail(strict=True, reason="RCS-02: a call over 4 h stops holding")
def test_a_call_longer_than_the_stale_limit_still_holds() -> None:
    from swift.calls import STALE_S, opened_recently

    now = 2_000_000_000.0
    start = int((now - STALE_S - 3600 + 11644473600) * 10_000_000)  # the stream opened 5 h ago and is still open
    assert opened_recently(start, now), "a stream still open after 4 h counts as left behind: the hold ends mid-call"


async def test_a_hung_call_probe_keeps_the_state_and_is_not_started_again() -> None:
    """RCS-04: poll gives up on a hung probe, keeps the last state, and starts no second probe on top of it."""
    import threading

    from swift.calls import CallWatch

    release, started, seen = threading.Event(), [], []

    class Hung:
        def in_call(self) -> bool:
            started.append(1)
            release.wait(5)
            return True

    async def change(on: bool, seconds: float) -> None:
        seen.append(on)

    watch = CallWatch(Hung(), change, probe_s=0.05)
    await watch.poll()
    await watch.poll()
    assert not watch.in_call and seen == [] and len(started) == 1
    release.set()
    await asyncio.sleep(0.05)
    await watch.poll()
    assert watch.in_call and seen == [True]
