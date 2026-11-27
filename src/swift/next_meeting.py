"""A12: the orb glance's "next meeting" line. Read only: the next timed event in the next day from the calendar
connector, sent to the overlay as time and title alone (no attendees, no body). Nothing, empty, when not signed in,
no event or any failure: it never breaks the glance. The title is the owner's calendar data, shown and never acted on;
the log gets no title (reason codes only)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from swift.connectors.base import ConnectorError
from swift.ipc.protocol import outbound

TITLE_MAX = 80


def _clean(title: str) -> str:
    return " ".join(title.split())[:TITLE_MAX]  # one line, control characters gone


async def rows(calendar: Any) -> list[dict[str, Any]]:
    """The next meeting as one row, or none."""
    if calendar is None:
        return []
    now = datetime.now().astimezone()
    try:
        found = await calendar.list_events(now, now + timedelta(days=1), "", 10)
    except (ConnectorError, OSError) as exc:  # not signed in, offline: no line
        logger.info("next meeting not read", error=type(exc).__name__)
        return []
    for e in found:
        start = e.event.start
        if isinstance(start, datetime) and start > now and _clean(e.event.title):  # an all-day event is not a meeting
            return [{"title": _clean(e.event.title), "start_ms": int(start.timestamp() * 1000)}]
    return []


async def send(session: Any, send_frame: Any) -> None:
    """Called each lifecycle announce (a minute, and each new overlay), only while ``explore.orb_glance`` is on.
    Any failure sends none (clearing an old line) and logs the error class alone: a traceback would carry titles."""
    try:
        items = await rows(getattr(getattr(session, "tools", None), "calendar", None))
    except Exception as exc:  # the glance must never fail the lifecycle (BLE001 allowed in pyproject.toml)
        logger.info("next meeting failed", error=type(exc).__name__)
        items = []
    await send_frame(outbound("next_meeting", items=items))
