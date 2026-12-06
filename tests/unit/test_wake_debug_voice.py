"""WAKE-DEBUG-01 (owner, 2026-12-07): after a bare "hey Swift", Swift kept listening after he stopped.

Debug mode's voice records what it would say instead of saying it. It said "Hello" to the bare wake
phrase and then never finished, so the capture took every level for Swift's own voice still in the
room, never heard the owner start, and ran until he pressed the hotkey or the 60 s limit. The test
goes through the backend's own wiring (``_make_speaker``) in debug mode.
"""

from __future__ import annotations

import asyncio
import time

from settling import settled
from test_wake import AUDIO
from test_wake import make as make_wake

from swift.backend.__main__ import _make_speaker
from swift.settings import Settings


async def test_a_bare_wake_phrase_in_debug_mode_ends_when_the_owner_stops() -> None:
    session, out, records, rec, stt = make_wake("Hey Swift")
    _make_speaker(Settings(debug=True), session, asyncio.get_running_loop())
    await session.hear_wake(AUDIO, time.monotonic())
    await asyncio.sleep(0)
    assert session.speaker.said == ["Hello"]  # type: ignore[attr-defined]
    stt.text = "Hey Swift. Hello. What time is it?"
    await asyncio.sleep(0.65)  # its hello is over, and the room has stopped ringing with it
    assert rec.on_level is not None
    rec.on_level(0.8)  # the owner talking...
    await asyncio.sleep(0.15)
    rec.on_level(0.0)  # ...and stops
    await settled(session)
    assert not rec.recording
    assert out.last("transcript")["text"] == "What time is it?"
    assert not session.speaker.speaking
