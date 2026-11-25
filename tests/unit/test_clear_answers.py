"""The tray's "Clear kept answers" (ADR-022) on the real ``Session``: level 3, so its own card; exactly what it showed."""

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from test_kept_session import act, ask, boot, path, saved, titles, type_, worked  # noqa: F401 (path is a fixture)
from test_runs import finish_all, say, started, until
from virtual_clock import VIRTUAL, event_loop_policy, one_clock, wall_ms  # noqa: F401 (fixtures)

from swift import intake, recent
from swift.backend.__main__ import _recordings_action
from swift.ipc.protocol import Message, decode
from swift.security.gateway import POLICY

pytestmark = VIRTUAL


async def tray(t: Any) -> str | None:
    """The tray's click, as the overlay sends it; the card's request id, if one came."""
    session, out = t[0], t[1]
    if session.on_recordings is None:
        session.on_recordings = _recordings_action(None, session, None)  # type: ignore[arg-type]
    cards = [m for m in out.messages if m.type == "confirm.request"]
    msg = decode(json.dumps({"v": 1, "type": "recordings", "data": {"action": "clear_answers"}}))
    await session.handle(msg)
    await asyncio.sleep(0.05)
    now = [m for m in out.messages if m.type == "confirm.request"]
    return now[-1].data["request_id"] if len(now) > len(cards) else None


async def reply(t: Any, request_id: str, decision: str) -> str:
    await t[0].handle(Message("confirm.reply", {"request_id": request_id, "decision": decision}))
    return await _said(t)


async def _said(t: Any) -> str:
    def of_clear() -> list[dict[str, Any]]:
        return [m.data for m in t[1].messages if m.type == "result" and str(m.data["run_id"]).startswith("clear-")]

    await until(lambda: of_clear() and not [r for r in t[0]._live() if r.title.startswith("Clear")])
    return of_clear()[-1]["summary"]


async def two(path: Path) -> Any:  # noqa: F811
    t = boot(path)
    await ask(t, "tea")
    await act(t, "recent:a-1", "pin")
    await ask(t, "coffee")
    return t


async def test_the_click_only_asks_and_the_card_says_what_goes(path):  # noqa: F811
    t = await two(path)
    before = path.read_text(encoding="utf-8")
    rid = await tray(t)
    card = t[1].last("confirm.request")
    assert rid and (card["title"], card["tool"]) == ("Delete 2 kept answers?", "clear_answers")
    assert "2 answers, 1 of them pinned," in card["detail"] and "can't be undone" in card["detail"]
    assert path.read_text(encoding="utf-8") == before and len(recent.pins(t[0])) == 1  # nothing yet
    assert await tray(t) is None  # a second click doesn't ask twice
    assert await reply(t, rid, "approve") == "Cleared 2 kept answers."
    assert not path.exists() and recent.pins(t[0]) == []
    assert [i.title for i in recent.history(t[0])] == []
    t = boot(path)
    assert recent.history(t[0]) == [] and recent.pins(t[0]) == []


async def test_reject_and_no_answer_delete_nothing(path):  # noqa: F811
    t = await two(path)
    before = saved(path)
    assert await reply(t, await tray(t), "reject") == "Nothing was deleted."
    assert saved(path) == before
    t[0].confirm_timeout_s = 2.0
    await tray(t)
    assert await _said(t) == "Nothing was deleted."
    assert saved(path) == before and len(recent.pins(t[0])) == 1


async def test_only_what_approves_level_3_clears(path):  # noqa: F811
    """Typed words never do, with or without the name; a plain spoken yes doesn't; Swift's name does."""
    t = await two(path)
    session, out, _, stt = t
    before = saved(path)
    await tray(t)
    for text in ("yes", "approve", "Swift, approve", "Swift, yes"):
        await session.handle(Message("text", {"text": text}))
        await asyncio.sleep(0.1)
        assert saved(path) == before, text
    for text in ("yes", "approve"):
        await say(session, stt, text)
        await asyncio.sleep(0.1)
        assert saved(path) == before, text
    await say(session, stt, "Swift, approve")
    assert await _said(t) == "Cleared 2 kept answers." and not path.exists()
    assert POLICY["clear_answers"] == "confirm" and intake.APPROVES[3] == {"gesture", "named_voice"}


async def test_nothing_clears_while_the_owner_is_away_or_its_card_is_set_aside(path):  # noqa: F811
    t = await two(path)
    session = t[0]
    rid = await tray(t)
    await session.handle(Message("stack.action", {"id": f"card:{rid}", "action": "skip"}))  # Later
    await session.handle(Message("confirm.reply", {"request_id": rid, "decision": "approve"}))
    await asyncio.sleep(0.1)
    assert len(saved(path)) == 2  # refused: it comes to the front instead
    assert await reply(t, rid, "approve") == "Cleared 2 kept answers."


async def test_a_request_still_running_is_kept_when_it_ends(path):  # noqa: F811
    t = await two(path)
    session, out, agent, stt = t
    run = await started(session, out, agent, stt, "Hey Swift, research the history of cocoa")
    assert await reply(t, await tray(t), "approve") == "Cleared 2 kept answers."
    agent.runs[run]["go"].set()
    await until(lambda: titles(path) == ["research the history of cocoa"])
    await ask(t, "cola")
    assert [i.title for i in recent.history(session) if i.title.startswith("research")] == ["research the history of cocoa"]
    assert recent.found(session, "what did you find about cocoa")[0] == "Done a-3."
    assert recent.found(session, "what did you find about tea")[0].startswith("I haven't kept")


async def test_an_answer_that_ended_behind_the_card_was_not_on_it_and_stays(path):  # noqa: F811
    t = await two(path)
    session, out, agent, stt = t
    run = await started(session, out, agent, stt, "Hey Swift, research the history of cocoa")
    rid = await tray(t)
    assert out.last("confirm.request")["title"] == "Delete 2 kept answers?"
    agent.runs[run]["go"].set()
    await until(lambda: len(saved(path)) == 3)
    assert await reply(t, rid, "approve") == "Cleared 2 kept answers. 1 request that ended since then stayed."
    assert titles(path) == ["research the history of cocoa"]


async def test_the_answer_in_front_is_forgotten_and_comes_back_only_if_the_owner_pins_it(path):  # noqa: F811
    t = boot(path)
    await ask(t, "tea")
    front = t[0]._focus
    assert await reply(t, await tray(t), "approve") == "Cleared 1 kept answer."
    await ask(t, "coffee")
    assert titles(path) == ["research the history of coffee"]
    assert "tea" not in json.dumps([i.as_message() for i in recent.history(t[0])])
    if front in t[0]._runs:
        await act(t, "recent:a-1", "pin")
        assert len(saved(path)) == 2


async def test_repeat_and_found_dont_bring_back_what_was_cleared(path):  # noqa: F811
    t = await two(path)
    await reply(t, await tray(t), "approve")
    assert "Done a-" not in await type_(t, "say that again")
    assert (await type_(t, "what did you find about tea?")).startswith("I haven't kept")


async def test_a_failed_delete_is_said_and_nothing_is_forgotten(path, monkeypatch):  # noqa: F811
    t = await two(path)
    rid = await tray(t)
    with monkeypatch.context() as m:
        m.setattr(Path, "unlink", lambda *a, **k: (_ for _ in ()).throw(PermissionError("SECRET")))
        await t[0].handle(Message("confirm.reply", {"request_id": rid, "decision": "approve"}))
        await until(lambda: t[1].last("error")["title"] == "Couldn't delete the kept answers")
        await until(lambda: not t[0]._live())
    assert not any("Cleared" in m.data["summary"] for m in t[1].messages if m.type == "result")
    assert len(saved(path)) == 2 and len(recent.pins(t[0])) == 1
    assert await reply(t, await tray(t), "approve") == "Cleared 2 kept answers."  # and again, it works
    assert not path.exists()


async def test_with_nothing_kept_it_says_so_and_a_set_aside_file_can_be_cleared(path):  # noqa: F811
    t = boot(path)
    assert await tray(t) is None
    assert await _said(t) == "There are no kept answers."
    bad = path.parent / "answers.json.bad"
    bad.write_text("SECRET")
    t = boot(path)
    rid = await tray(t)
    assert rid and t[1].last("confirm.request")["title"] == "Empty History?"
    await reply(t, rid, "approve")
    assert not bad.exists()


async def test_it_is_journalled_without_content(path):  # noqa: F811
    t = await two(path)
    await reply(t, await tray(t), "approve")
    lines = [e for e in t[0].tools.gateway.journal.entries if e.get("tool") == "clear_answers" or e.get("receipt") == "cleared"]
    assert [e["state"] for e in lines] == ["PENDING", "DONE"]
    assert "tea" not in json.dumps(lines)


async def test_a_change_asked_for_on_the_card_deletes_nothing(path):  # noqa: F811
    t = await two(path)
    await tray(t)
    await say(t[0], t[3], "Swift, make it only the pins")
    assert await _said(t) == "I can only delete all of them. Nothing was deleted."
    assert len(saved(path)) == 2
    await finish_all(t[0], t[2])


async def test_keep_days_zero_clears_history_only(path):  # noqa: F811
    t = boot(path, keep_days=0)
    await ask(t, "tea")
    rid = await tray(t)
    assert t[1].last("confirm.request")["title"] == "Empty History?"
    assert await reply(t, rid, "approve") == "History is empty."


@pytest.mark.parametrize("n", [1, 3])
async def test_many_answers_go_at_once(path, n):  # noqa: F811
    t = boot(path)
    for i in range(n):
        worked(t[0], i)
    assert await reply(t, await tray(t), "approve") == f"Cleared {n} kept answer{'s' if n > 1 else ''}."
    assert not path.exists() and not [i for i in recent.history(t[0]) if i.title.startswith("request")]
