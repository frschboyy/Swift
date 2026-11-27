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


async def test_a_failed_batch_of_due_items_names_the_count() -> None:
    """RCS-06: two items due together that fail to show are one card; it names the first and how many more."""
    from swift import background
    from test_seam_replay import _broken_due_text, _lane, _scheduled_errors, _timer

    session, out, agent, stt, control, sched = _lane()
    session.speech_replies = "never"
    background.guard(session)
    _broken_due_text(session)
    session._due.extend([(_timer(session, sched), False, False), (sched.add("timer", sched.clock(), "bread"), False, False)])
    await session._show_queued_due()
    await asyncio.sleep(0.2)
    assert [e["origin_detail"] for e in _scheduled_errors(out)] == ["tea and 1 more"]


async def test_failures_while_the_card_waits_join_one_card_and_one_wait() -> None:
    """RCS-06: blocked, two more failures (one of them the same item again) start no second wait and no second card;
    once shown, the next failure is a new card."""
    from swift import background
    from test_seam_replay import _lane, _scheduled_errors, _shows, _timer

    session, out, agent, stt, control, sched = _lane()
    fire = background.guard(session)

    async def broken(item, missed) -> None:  # type: ignore[no-untyped-def]
        raise OSError("no")

    session.notify_due = broken
    tea, bread = _timer(session, sched), sched.add("timer", sched.clock(), "bread")
    await session.hold_cards(True, "call")
    before = len(session._tasks_bg)
    for item in (tea, bread, tea):
        with pytest.raises(OSError):
            await fire(item, False)
    assert len(session._tasks_bg) == before + 1, "each failure polls on its own"
    await asyncio.sleep(0.1)
    assert _scheduled_errors(out) == []  # held with the call
    await session.hold_cards(False, "call")
    await _shows(out, lambda s: s["stage"] == "error")
    assert [e["origin_detail"] for e in _scheduled_errors(out)] == ["tea and 1 more"]
    with pytest.raises(OSError):
        await fire(bread, False)
    for _ in range(40):
        if len(_scheduled_errors(out)) == 2:
            break
        await asyncio.sleep(0.05)
    assert _scheduled_errors(out)[-1]["origin_detail"] == "bread"


async def test_the_improvement_passs_failed_card_carries_no_detail() -> None:
    """RCS-06: the card is Swift's own, so the failure's raw text stays in the local log; a request's card keeps it."""
    from swift.failures import Failure
    from test_seam_replay import _lane

    session, out, agent, stt, control, sched = _lane()
    raw = Failure("offline", "Can't reach", "m", "h", detail="OSError: D:/tea notes")
    record = {"source": "improve"}
    await session._send_failure(raw, record)
    assert out.last("error")["detail"] is None and "tea notes" in record["error_detail"]
    await session._send_failure(raw, {"source": "voice"})
    assert "tea notes" in out.last("error")["detail"]


@pytest.mark.xfail(strict=True, reason="RCS-07: a probe that raises TimeoutError is never run again")
def test_a_probe_that_raises_timeout_is_run_again():
    from swift.calls import CallWatch

    class Probe:
        runs = 0

        def in_call(self):
            Probe.runs += 1
            if Probe.runs == 1:
                raise TimeoutError("from the OS")
            return False

    async def main():
        async def change(*_):
            pass

        watch = CallWatch(Probe(), change)
        for _ in range(3):
            await watch.poll()

    asyncio.run(main())
    assert Probe.runs > 1  # FINDING RCS-07: the finished future is kept and re-raised for ever
