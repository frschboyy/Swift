"""A12: the glance's next meeting. Fake calendar only; no real account."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from types import SimpleNamespace

from loguru import logger

from swift import next_meeting
from swift.connectors.base import CalendarEvent, Contact, StoredEvent
from swift.connectors.fake import FakeCalendarConnector
from swift.lifecycle import Lifecycle


def ev(i: str, title: str, start: datetime | date, **kw: object) -> StoredEvent:
    end = start + timedelta(hours=1) if isinstance(start, datetime) else start + timedelta(days=1)
    return StoredEvent(i, CalendarEvent(title, start, end, **kw))  # type: ignore[arg-type]


def soon(m: int) -> datetime:
    return datetime.now().astimezone() + timedelta(minutes=m)


def test_the_next_timed_event_alone_with_title_and_time_only() -> None:
    cal = FakeCalendarConnector(events=(
        ev("a", "Later", soon(300)),
        ev("b", "  Design\nreview ", soon(30), location="Room 4", description="secret notes",
           attendees=(Contact("Ada", "ada@example.com"),)),
        ev("c", "Holiday", date.today() + timedelta(days=0)),
    ))
    [row] = asyncio.run(next_meeting.rows(cal))
    assert set(row) == {"title", "start_ms"} and row["title"] == "Design review"


def test_empty_when_no_calendar_no_event_or_the_calendar_fails() -> None:
    assert asyncio.run(next_meeting.rows(None)) == []
    assert asyncio.run(next_meeting.rows(FakeCalendarConnector())) == []
    assert asyncio.run(next_meeting.rows(FakeCalendarConnector(fail="not signed in"))) == []
    assert asyncio.run(next_meeting.rows(FakeCalendarConnector(events=(ev("h", "Holiday", date.today()),)))) == []


def test_a_long_title_is_cut() -> None:
    cal = FakeCalendarConnector(events=(ev("a", "x" * 500, soon(10)),))
    assert len(asyncio.run(next_meeting.rows(cal))[0]["title"]) == next_meeting.TITLE_MAX


def test_the_log_never_holds_a_title() -> None:
    lines: list[str] = []
    sink = logger.add(lines.append)
    try:
        asyncio.run(next_meeting.rows(FakeCalendarConnector(events=(ev("a", "SecretTitle", soon(5)),))))
        asyncio.run(next_meeting.rows(FakeCalendarConnector(fail="SecretTitle")))
    finally:
        logger.remove(sink)
    assert not any("SecretTitle" in str(x) for x in lines)


def test_send_never_raises_and_the_lifecycle_sends_only_with_the_glance_on() -> None:
    sent: list = []

    async def send(msg) -> None:  # noqa: ANN001
        sent.append(msg)

    class Boom:
        async def list_events(self, *a: object) -> list:
            raise RuntimeError("boom")

    asyncio.run(next_meeting.send(SimpleNamespace(tools=SimpleNamespace(calendar=Boom())), send))
    assert sent[-1].type == "next_meeting" and sent[-1].data == {"items": []}

    cal = FakeCalendarConnector(events=(ev("a", "Standup", soon(5)),))
    session = SimpleNamespace(tools=SimpleNamespace(calendar=cal), system=None)
    for on, expected in ((False, 0), (True, 1)):
        sent.clear()
        life = Lifecycle(session, send)
        life.glance = on
        asyncio.run(life.announce())
        assert sum(m.type == "next_meeting" for m in sent) == expected
