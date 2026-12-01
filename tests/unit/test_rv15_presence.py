"""RV-15: the presence rule ("nothing approves unless the owner is present: unlocked, not away") has one owner,
``intake.present``, and every approval door asks it through ``intake.approves``. Before the fix, a confirm card asked
Windows whether the screen was locked (``onscreen.card``) but Swift's own question asked nothing: a hotkey yes in the
moment after the lock, before the 2 s presence poll, turned the Wi-Fi off."""

from __future__ import annotations

import asyncio
import pytest
from test_runs import finish_all
from test_seam_replay import _lane, _wifi

from swift import intake


@pytest.mark.parametrize("locked", [False, True])
async def test_a_hotkey_yes_to_swifts_question_needs_the_screen_unlocked(locked: bool) -> None:
    session, out, agent, stt, control, _ = _lane()
    await _wifi(session, out, stt)
    session.locked_now = lambda: locked  # Windows says locked; the poll hasn't set the flags yet
    await session._take_answer("yes", source="voice")  # said with the hotkey held: a gesture
    await asyncio.sleep(0.1)
    assert control.radio_state.get("wifi", True) is locked  # off only when unlocked
    session.locked_now = None
    await finish_all(session, agent)



@pytest.mark.parametrize("locked", [False, True])
async def test_the_request_said_again_with_the_hotkey_needs_the_screen_unlocked(locked: bool) -> None:
    """REV-RV15-1: saying the request again approves Swift's question (``restated``), a door of its own."""
    session, out, agent, stt, control, _ = _lane()
    await _wifi(session, out, stt)
    session.locked_now = lambda: locked
    await session._take_answer("turn off the wifi", source="voice")
    await asyncio.sleep(0.1)
    assert control.radio_state.get("wifi", True) is locked
    session.locked_now = None
    await finish_all(session, agent)


async def test_a_yes_refused_on_a_locked_screen_says_nothing_and_brings_nothing_back() -> None:
    """REV-RV15-2: refused for the lock, Swift's question isn't re-asked aloud ("Still waiting…") on a locked PC."""
    session, out, agent, stt, control, _ = _lane()
    await _wifi(session, out, stt)
    calls: list[str] = []

    async def spy(*args: object, **kwargs: object) -> bool:
        calls.append("called")
        return True

    session._reask, session._bring = spy, spy
    session.locked_now = lambda: True
    assert await session._take_answer("yes", source="voice")
    await asyncio.sleep(0.1)
    assert calls == [] and control.radio_state["wifi"] is True
    session.locked_now = None
    await finish_all(session, agent)


def test_present_is_the_rule() -> None:
    """CLAUDE.md: unlocked and not away. A click needs no check: it was on the thing."""
    for source in ("voice", "wake", "answer", "beside", "typed", "debug.say"):
        assert intake.present(source, locked=False, away=False)
        assert not intake.present(source, locked=True, away=False)
        assert not intake.present(source, locked=False, away=True)
    assert intake.present("click", locked=True, away=True)


def test_approves_refuses_an_owner_not_present() -> None:
    for level in (1, 2, 3):
        for in_front in (True, False):
            verdict = intake.approves("voice", named=False, level=level, in_front=in_front, present=False)
            assert verdict == intake.Verdict(False, "not_present")  # its own reason, quiet (REV-RV15-2)
        assert intake.approves("voice", named=False, level=level, in_front=True, present=True).allowed


def test_hears_is_the_open_microphone_rule() -> None:
    """No hands-free listening while locked or paused (idle away keeps it: the owner may be across the room)."""
    assert intake.hears(locked=False, paused=False)
    assert not intake.hears(locked=True, paused=False)
    assert not intake.hears(locked=False, paused=True)
