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


def wire(session: Any, recordings: Any = None) -> None:
    """As the backend wires the tray (``_serve``)."""
    if session.on_recordings is None:
        session.on_recordings = _recordings_action(recordings, session, None)  # type: ignore[arg-type]


async def tray(t: Any, action: str = "clear_answers", recordings: Any = None) -> str | None:
    """The tray's click, as the overlay sends it; the card's request id, if one came."""
    session, out = t[0], t[1]
    wire(session, recordings)
    cards = [m for m in out.messages if m.type == "confirm.request"]
    msg = decode(json.dumps({"v": 1, "type": "recordings", "data": {"action": action}}))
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


async def test_nothing_clears_while_its_card_is_set_aside(path):  # noqa: F811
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
    t[0]._gone.append(front)  # as _set_focus or _forget_row move it off screen later
    assert front not in t[0]._gone  # so "stop the tea one" can't name it (REV-KEPT-1)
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
    assert rid and t[1].last("confirm.request")["title"] == "Delete answers Swift couldn't read?"  # REVKF-2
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


# ---- the independent review's cases -------------------------------------------------------------


async def test_a_pin_moved_while_the_card_is_up_voids_it(path):  # noqa: F811
    t = await two(path)
    rid = await tray(t)
    await act(t, "recent:a-2", "pin")
    assert await reply(t, rid, "approve") == "They changed while the card was up, so nothing was deleted. Ask again."
    assert len(saved(path)) == 2 and len(recent.pins(t[0])) == 2


async def test_the_card_counts_what_the_file_holds(path):  # noqa: F811
    t = boot(path)
    for i in range(50):
        run = worked(t[0], i, summary="\U0001f600" * 4000)
        run.answer.data["details"] = {"kind": "text", "text": "\U0001f600" * 3900}
    recent.extras(t[0])
    n = len(saved(path))
    assert n < 50
    rid = await tray(t)
    assert t[1].last("confirm.request")["title"] == f"Delete {n} kept answers?"
    assert await reply(t, rid, "approve") == f"Cleared {n} kept answers."


async def test_it_never_waits_behind_three_workers(path):  # noqa: F811
    t = await two(path)
    session, out, agent, stt = t
    for topic in ("cocoa", "cola", "milk"):
        await started(session, out, agent, stt, f"Hey Swift, research the history of {topic}")
    rid = await tray(t)
    assert rid and await reply(t, rid, "approve") == "Cleared 2 kept answers."
    await finish_all(session, agent)


async def test_a_second_click_brings_its_card_back(path):  # noqa: F811
    t = await two(path)
    session = t[0]
    rid = await tray(t)
    await session.handle(Message("stack.action", {"id": f"card:{rid}", "action": "skip"}))
    assert session._open_confirm() is None
    await tray(t)
    assert session._open_confirm() == rid


async def test_after_a_clear_nothing_of_it_is_on_screen_reopened_or_sent(path):  # noqa: F811
    t = boot(path)
    session, out, agent, stt = t
    session.followup_s = 300.0
    tea = await started(session, out, agent, stt, "Hey Swift, research the history of tea")
    coffee = await started(session, out, agent, stt, "Hey Swift, research the history of coffee")
    await act(t, f"recent:{tea}", "open")
    agent.runs[coffee]["go"].set()  # ends behind: an unread row
    await until(lambda: len(session._live()) == 1)
    agent.runs[tea]["go"].set()
    await until(lambda: not session._live())
    assert any("history of" in r["title"] for r in out.last("runs")["rows"])  # one is still an edge
    assert await reply(t, await tray(t), "approve") == "Cleared 2 kept answers."
    await asyncio.sleep(0.1)
    assert all("history of" not in r["title"] for r in out.last("runs")["rows"])
    before = len(out.messages)
    await act(t, f"recent:{coffee}", "open")
    await say(session, stt, "Swift, show me the tea one")
    await asyncio.sleep(0.3)
    assert not [m for m in out.messages[before:] if m.type == "result" and m.data["summary"] in ("Done a-1.", "Done a-2.")]
    await session.handle(Message("text", {"text": "research shorter versions of that", "thread_id": out.last("result")["thread_id"]}))
    await until(lambda: len(agent.requests) == 3)
    assert "Done a-" not in agent.requests[-1] and "history of" not in agent.requests[-1], agent.requests[-1]
    await finish_all(session, agent)


async def test_what_ended_while_the_card_was_up_stays_in_the_file_at_once(path, monkeypatch):  # noqa: F811
    t = await two(path)
    session, out, agent, stt = t
    run = await started(session, out, agent, stt, "Hey Swift, research the history of cocoa")
    rid = await tray(t)
    agent.runs[run]["go"].set()
    await until(lambda: len(saved(path)) == 3)
    monkeypatch.setattr(session, "_send_rows", lambda **k: asyncio.sleep(0))  # nothing saves after the clear itself
    await reply(t, rid, "approve")
    assert titles(path) == ["research the history of cocoa"]


async def test_clear_logs_no_content(path):  # noqa: F811
    from loguru import logger

    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), format="{message} {extra} {exception}", level="TRACE")
    try:
        t = await two(path)
        await reply(t, await tray(t), "approve")
        await reply(t, await tray(t), "approve")
    finally:
        logger.remove(sink)
    log = "\n".join(lines)
    assert "kept answers cleared by the owner" in log
    assert not any(w in log for w in ("history of tea", "history of coffee", "Done a-1", "Done a-2", "Delete 2 kept"))


async def test_a_cleared_request_is_not_in_kept_or_the_gone_list(path):  # noqa: F811
    t = await two(path)
    runs = [r for r in [*t[0]._runs, *t[0]._gone.kept, t[0]._focus] if r is not None and r.title.startswith("research")]
    await reply(t, await tray(t), "approve")
    assert not [r for r in runs if r in t[0]._gone.kept or r in t[0]._gone or r in t[0]._gone.pins]


async def test_a_reply_naming_the_cleared_card_carries_nothing_and_it_is_gone(path):  # noqa: F811
    t = boot(path)
    session, out, agent, stt = t
    session.followup_s = 300.0
    await ask(t, "tea")
    tea = session._focus
    await reply(t, await tray(t), "approve")
    await session.handle(Message("text", {"text": "research shorter versions of that", "thread_id": tea.thread}))
    await until(lambda: len(agent.requests) == 2)
    assert "Done a-1" not in agent.requests[-1] and "history of tea" not in agent.requests[-1], agent.requests[-1]
    agent.runs["a-2"]["go"].set()
    await until(lambda: not session._live())
    await asyncio.sleep(60)  # the tea card has left the screen by now
    assert tea not in session._gone and tea not in session._gone.kept
    before = len(out.messages)
    await say(session, stt, "Swift, show me the tea one")
    await asyncio.sleep(0.3)
    assert not [m for m in out.messages[before:] if m.type == "result" and m.data["summary"] == "Done a-1."]
    await finish_all(session, agent)


async def test_a_file_that_cant_be_read_isnt_cleared_blind(path, monkeypatch):  # noqa: F811
    t = await two(path)
    t[0]._gone.store.unread = True
    monkeypatch.setattr(Path, "read_text", lambda *a, **k: (_ for _ in ()).throw(PermissionError("SECRET")))
    assert await tray(t) is None
    await until(lambda: t[1].last("error")["title"] == "Couldn't delete the kept answers")
    monkeypatch.undo()
    assert len(saved(path)) == 2


async def test_a_clear_brings_back_no_context_the_owner_dropped(path):  # noqa: F811
    t = boot(path)
    session, out, agent, stt = t
    session.followup_s = 300.0
    cocoa = await started(session, out, agent, stt, "Hey Swift, research the history of cocoa")
    await ask(t, "tea")
    rid = await tray(t)
    agent.runs[cocoa]["go"].set()
    await until(lambda: not [r for r in session._live() if "cocoa" in r.title])
    session._last_exchange = None  # as "new topic" leaves it (typed now, it would be a change to the card)
    await reply(t, rid, "approve")
    assert session._last_exchange is None
    await say(session, stt, "Hey Swift, research that further")
    await until(lambda: len(agent.requests) == 3)
    assert "cocoa" not in agent.requests[-1] and "[Context" not in agent.requests[-1], agent.requests[-1]
    await finish_all(session, agent)


# ---- Clear saved recordings (ANS-03, owner 2026-11-26) ----------------------------------------------


@pytest.fixture
def recordings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    from swift.stt.recordings import Recordings

    async def inline(f: Any, *a: Any) -> Any:
        return f(*a)

    # A real thread races the virtual clock (time jumps while it runs); where the delete runs isn't what's tested.
    monkeypatch.setattr("swift.clear_answers.asyncio.to_thread", inline)

    rec = Recordings(tmp_path / "audio", tmp_path / "tests", keep_days=7, test_max=200)
    for folder, n in ((rec.audio_dir, 2), (rec.test_dir, 1)):
        folder.mkdir(parents=True)
        for i in range(n):
            (folder / f"c{i}.wav").write_bytes(b"RIFF")
    return rec


def wavs(rec: Any) -> int:
    return len([*rec.audio_dir.glob("*.wav"), *rec.test_dir.glob("*.wav")])


async def test_clear_saved_recordings_asks_first_and_only_what_approves_level_3_deletes(path, recordings):  # noqa: F811
    t = boot(path)
    session, out, _, stt = t
    rid = await tray(t, "clear", recordings)
    card = out.last("confirm.request")
    assert rid and (card["title"], card["tool"]) == ("Delete all saved recordings?", "clear_recordings")
    assert "2 clips now" in card["detail"] and "(1 clip)" in card["detail"] and wavs(recordings) == 3
    await session.handle(Message("text", {"text": "Swift, approve"}))
    await say(session, stt, "approve")
    await asyncio.sleep(0.1)
    assert wavs(recordings) == 3
    assert await reply(t, rid, "approve") == "Deleted the saved recordings (2 clips) and the test set (1 clip)."
    assert wavs(recordings) == 0


async def test_clear_saved_recordings_rejected_keeps_them_and_a_failed_delete_is_said(path, recordings, monkeypatch):  # noqa: F811
    t = boot(path)
    assert await reply(t, await tray(t, "clear", recordings), "reject") == "Nothing was deleted."
    assert wavs(recordings) == 3
    rid = await tray(t, "clear", recordings)
    with monkeypatch.context() as m:
        real = Path.unlink

        def held(self: Path, *a: Any, **k: Any) -> None:  # a clip another program has open; the index goes
            if self.suffix == ".wav":
                raise PermissionError("SECRET")
            real(self, *a, **k)

        m.setattr(Path, "unlink", held)
        await t[0].handle(Message("confirm.reply", {"request_id": rid, "decision": "approve"}))
        await until(lambda: t[1].last("error")["title"] == "Couldn't delete the saved recordings")
    assert wavs(recordings) == 3


async def test_with_no_recordings_it_says_so(path, recordings):  # noqa: F811
    recordings.clear()
    t = boot(path)
    assert await tray(t, "clear", recordings) is None
    await until(lambda: any(m.type == "result" and m.data["summary"] == "There are no saved recordings." for m in t[1].messages))

