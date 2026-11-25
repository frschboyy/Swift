"""Kept answers on the real ``Session`` (ADR-022): which answers are kept, and what a restart shows. The file itself:
``test_kept_answers.py``. Clearing them: ``test_clear_answers.py``."""

import asyncio
import json
import time
from pathlib import Path
from typing import Any

import pytest
from loguru import logger
from test_runs import finish_all, say, started, until
from test_seam_replay import _lane
from virtual_clock import VIRTUAL, event_loop_policy, one_clock, wall_ms  # noqa: F401 (fixtures)

from swift import memory, recent, shapes
from swift.executors.base import ExecResult, WorkerTask
from swift.kept_answers import DAY_MS, MAX_PINS, MAX_RECENT, KeptAnswers
from swift.ipc.protocol import Message, outbound
from swift.session import Run

pytestmark = VIRTUAL


def boot(path: Path, keep_days: int = 7, **kw: Any) -> Any:
    """Swift started on this file: (session, out, agent, stt)."""
    session, out, agent, stt, *_ = _lane(**kw)
    session.memories = memory.Store(path.parent / "memory")
    recent.attach(session, KeptAnswers(path, keep_days), Run)
    return session, out, agent, stt


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "answers.json"


def saved(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))["answers"] if path.exists() else []


def titles(path: Path) -> list[str]:
    return [e["title"] for e in saved(path)]


async def ask(t: Any, topic: str, details: dict[str, Any] | None = None) -> str:
    """A request a worker answers: "Done a-1."."""
    session, out, agent, stt = t
    agent.details = details
    run = await started(session, out, agent, stt, f"Hey Swift, research the history of {topic}")
    agent.runs[run]["go"].set()
    await until(lambda: out.last("result") and out.last("result")["run_id"] == run)
    await until(lambda: not [r for r in session._runs if r.ui_id == run and r.alive])
    return run


async def type_(t: Any, text: str) -> str:
    """Typed to Swift; the answer it gave itself."""
    session, out, *_ = t
    before = len(out.messages)
    await session.handle(Message("text", {"text": text}))
    await until(lambda: any(m.type == "result" for m in out.messages[before:]))
    await until(lambda: not session._live())
    return out.last("result")["summary"]


async def act(t: Any, item: str, action: str) -> None:
    await t[0].handle(Message("stack.action", {"id": item, "action": action}))


def worked(session: Any, n: int, *, age_days: float = 0, summary: str = "", status: str = "done") -> Run:
    """Many finished worker runs at once, on the real session: the ones asked for one by one are in ``ask``."""
    run = Run(title=f"request {n}", ui_id=f"w-{n}", words=f"words {n}", ended=1.0, state="result", thread=f"t-{n}",
              started_ms=int(time.time() * 1000 - age_days * DAY_MS) - 1000 + n, sent=WorkerTask("x"))
    run.answer = outbound("result", run_id=f"w-{n}", status=status, summary=summary or f"answer {n}", details=None,
                          agent={"id": "agent", "name": "Agent"}, note=None, origin="asked", thread_id=f"t-{n}")
    session._gone.append(run)
    return run


# ---- what is kept (findings 1, 2, 9, 10, 14) ----------------------------------------------------


async def test_the_answer_in_front_is_kept_at_once_and_stays_when_opened_pinned_or_unpinned(path):
    t = boot(path)
    await ask(t, "tea")
    assert t[0]._focus is not None and titles(path) == ["research the history of tea"]
    for action in ("pin", "unpin", "pin", "unpin"):
        await act(t, "recent:a-1", action)
        assert [e["pinned"] for e in saved(path)] == [action == "pin"]
    t = boot(path)
    (item,) = recent.history(t[0])
    await act(t, item.id, "open")
    assert t[0]._focus.ui_id == saved(path)[0]["id"]
    recent.extras(t[0])
    assert titles(path) == ["research the history of tea"]  # in front after a restart, and still kept
    for action in ("pin", "unpin"):
        await act(t, item.id, action)
        assert [e["pinned"] for e in saved(path)] == [action == "pin"]


async def test_swifts_own_answers_are_never_kept_the_workers_is(path):
    t = boot(path)
    said = [await type_(t, q) for q in (
        "what time is it?", "what's 2 plus 2", "remember that my locker code word is marmalade", "what do you know about me",
        "forget my locker code word", "remember that my password is hunter2", "show my history", "help")]
    assert any("marmalade" in s for s in said), said  # Swift said it, so it could have been kept
    await ask(t, "tea")
    await type_(t, "what did you find about tea?")
    await type_(t, "say that again")
    text = path.read_text(encoding="utf-8")
    assert titles(path) == ["research the history of tea"]
    assert not any(w in text for w in ("marmalade", "hunter2", "password", "locker", "It's "))
    await act(t, "recent:local-1", "pin")  # pinned, Swift's own still isn't
    assert titles(path) == ["research the history of tea"]


async def test_which_run_answered_decides_not_the_words(path):
    """The worker says what Swift's own answer would; Swift's own answer carries a worker's words (``found``)."""
    t = boot(path)
    session = t[0]
    worked(session, 1, summary="Okay, I'll remember your locker code word.")
    own = Run(title="own", ui_id="local-9", thread="t-x", ended=1.0, started_ms=int(time.time() * 1000))
    own.answer = outbound("result", run_id="local-9", status="done", summary="answer 1", details=None, agent=None, note=None, origin="asked")
    session._gone.append(own)
    demo = Run(title="demo", ui_id="mock-1", thread="t-x", ended=1.0, started_ms=int(time.time() * 1000))  # never sent to a worker
    demo.answer = outbound("result", run_id="mock-1", status="done", summary="a demo", details=None, agent={"id": "m", "name": "Mock"}, note=None, origin="asked")
    session._gone.append(demo)
    recent.extras(session)
    assert titles(path) == ["request 1"]


@pytest.mark.parametrize("details", [{"kind": "text", "text": "Lunch with Ada, ada@example.edu, Friday 12:00"}])
async def test_calendar_and_contact_details_inside_a_workers_answer_are_kept(path, details):
    """Known and said so in privacy.md: what the worker answered is kept whole, whatever it read to answer."""
    t = boot(path)
    await ask(t, "my week", details)
    assert "ada@example.edu" in path.read_text(encoding="utf-8")


async def test_found_doesnt_keep_its_own_reply_or_make_the_answer_younger(path):
    t = boot(path)
    await ask(t, "tea")
    first = saved(path)
    for _ in range(3):
        t = boot(path)
        assert await type_(t, "what did you find about tea?") == "From before Swift restarted: Done a-1."
        assert await type_(t, "what did you find about tea?") == "From before Swift restarted: Done a-1."
        assert saved(path) == first


async def test_ids_stay_distinct_over_many_restarts_and_a_pin_stays_on_its_answer(path):
    for n, topic in enumerate(("tea", "coffee", "cocoa", "cola")):
        t = boot(path)
        await ask(t, topic)  # every session's first run is a-1
        if topic == "coffee":
            await act(t, "recent:a-1", "pin")
        assert len(saved(path)) == n + 1
        await asyncio.sleep(0.01)
    t = boot(path)
    assert [i.title for i in recent.pins(t[0])] == ["research the history of coffee"]
    items = recent.history(t[0])
    assert len({i.id for i in items}) == 3 and len({e["id"] for e in saved(path)}) == 4
    for i in items:
        await act(t, i.id, "open")
        assert t[0]._focus.title == i.title


async def test_a_changed_answer_is_saved_and_a_reminder_on_its_card_is_not_its_answer(path):
    t = boot(path)
    await ask(t, "tea")
    run = t[0]._focus
    run.answer = Message("result", {**run.answer.data, "summary": "the follow-up's answer"})
    recent.extras(t[0])
    assert [e["answer"]["summary"] for e in saved(path)] == ["the follow-up's answer"]
    await t[0].notice("due-1", "Your timer is done.")  # drawn on the run in front (session._current)
    recent.extras(t[0])
    assert [e["answer"]["summary"] for e in saved(path)] == ["the follow-up's answer"]


async def test_a_follow_up_sharing_its_first_run_id_is_one_entry_the_newest(path):
    """A2 (claude/a2-followup-run-284469): never one run per id."""
    t = boot(path)
    session = t[0]
    first, later = worked(session, 1), worked(session, 2, summary="the follow-up")
    later.ui_id = first.ui_id
    later.answer = Message("result", {**later.answer.data, "run_id": first.ui_id})
    recent.extras(session)
    assert [e["answer"]["summary"] for e in saved(path)] == ["the follow-up"]
    await act(t, f"recent:{first.ui_id}", "pin")
    assert session._gone.pins == [later]
    await act(t, f"recent:{first.ui_id}", "unpin")
    assert session._gone.pins == [] and len(saved(path)) == 1


async def test_pinning_again_after_a_follow_up_or_a_repeat_pins_the_newest_answer_of_a_worker(path):
    t = boot(path)
    session = t[0]
    first = worked(session, 1)
    await act(t, "recent:w-1", "pin")
    later = worked(session, 2)
    later.ui_id = "w-1"  # A2: the follow-up's
    repeat = Run(title="say that again", ui_id="w-1", thread="t-x", ended=1.0, started_ms=later.started_ms + 5)
    repeat.answer = later.answer  # "say that again" carries the run id it repeats
    session._gone.append(repeat)
    await act(t, "recent:w-1", "pin")
    assert session._gone.pins == [later] and first not in session._gone.pins
    assert [(e["title"], e["pinned"]) for e in saved(path)] == [("request 2", True), ("request 1", False)]


async def test_fifty_local_answers_dont_push_out_the_workers(path):
    t = boot(path)
    worked(t[0], 0)
    for n in range(recent.MAX_KEPT + 5):
        own = Run(title="time", ui_id=f"local-{n}", thread="t-x", ended=1.0)
        own.answer = outbound("result", run_id=f"local-{n}", status="done", summary="It's 10:00.", details=None, agent=None, note=None, origin="asked")
        t[0]._gone.append(own)
    recent.extras(t[0])
    assert titles(path) == ["request 0"] and len(t[0]._gone.kept) == recent.MAX_KEPT + 1
    for n in range(1, MAX_RECENT + 5):
        worked(t[0], n)
    recent.extras(t[0])
    assert len(saved(path)) == MAX_RECENT


# ---- pins (finding 13) ------------------------------------------------------------------------------


def hints(out: Any) -> list[str]:
    return [m.data["text"] for m in out.messages if m.type == "run.voice" and m.data["phase"] == "hint"]


async def test_pins_come_back_in_their_order_and_one_too_many_says_so_and_goes_to_history(path):
    t = boot(path)
    session, out = t[0], t[1]
    for n in range(MAX_PINS + 2):
        worked(session, n)
    for n in range(MAX_PINS):
        await act(t, f"recent:w-{n}", "pin")
    assert hints(out) == []
    await act(t, f"recent:w-{MAX_PINS}", "pin")
    assert hints(out) == [f"Swift keeps {MAX_PINS} pins through a restart: this one is pinned until then."]
    shown = [i.title for i in recent.pins(session)]
    t = boot(path)
    assert [i.title for i in recent.pins(t[0])] == shown[1:]  # the pins before it, in their order
    assert [i.title for i in recent.history(t[0])] == [f"request {MAX_PINS + 1}", f"request {MAX_PINS}"]


async def test_a_pin_that_wont_outlast_a_restart_says_so(path):
    t = boot(path)
    await type_(t, "what time is it?")
    await act(t, "recent:local-1", "pin")
    worked(t[0], 5, status="cancelled")
    await act(t, "recent:w-5", "pin")
    assert len(hints(t[1])) == 2 and all("until Swift restarts" in h for h in hints(t[1]))
    assert saved(path) == []


async def test_a_pinned_answer_is_found_even_past_the_last_fifty(path):
    t = boot(path)
    worked(t[0], 999)
    await act(t, "recent:w-999", "pin")
    for n in range(recent.MAX_KEPT + 5):
        worked(t[0], n)
    assert recent.found(t[0], "what did you find about request 999") == ("answer 999", None)


# ---- ageing (finding 6) -------------------------------------------------------------------------------


async def test_old_answers_leave_history_and_the_disk_while_swift_keeps_running(path):
    t = boot(path)
    old = worked(t[0], 1, age_days=6.9, summary="SECRET")
    pinned = worked(t[0], 2, age_days=6.9)
    await act(t, "recent:w-2", "pin")
    await recent.tick(t[0])
    assert len(saved(path)) == 2
    for run in (old, pinned):  # two days pass
        answer, entry, rid = t[0]._gone.worked[run]
        t[0]._gone.worked[run] = (answer, {**entry, "since_ms": entry["since_ms"] - 2 * DAY_MS}, rid)
    await recent.tick(t[0])
    assert titles(path) == ["request 2"] and "SECRET" not in path.read_text(encoding="utf-8")
    assert recent.history(t[0]) == [] and [i.title for i in recent.pins(t[0])] == ["request 2"]


async def test_an_old_answer_still_in_front_leaves_the_disk_too(path, monkeypatch):
    t = boot(path)
    await ask(t, "tea")
    now = recent.now_ms()
    monkeypatch.setattr(recent, "now_ms", lambda: now + 8 * DAY_MS)  # nothing about it changes, only the day
    await recent.tick(t[0])
    assert t[0]._focus.title == "research the history of tea" and not path.exists()


async def test_an_old_answer_unread_behind_the_card_leaves_history_and_found(path):
    t = boot(path)
    run = worked(t[0], 1, age_days=8, summary="SECRET")
    t[0]._runs.append(run)  # an edge not read yet
    await recent.tick(t[0])
    assert recent.history(t[0]) == [] and recent.found(t[0], "what did you find about request 1")[0].startswith("I haven't")


async def test_found_doesnt_answer_with_its_own_earlier_reply(path):
    t = boot(path)
    session, out, agent, stt = t
    cocoa = await started(session, out, agent, stt, "Hey Swift, research the history of cocoa")
    await session.handle(Message("text", {"text": "what did you find about cocoa?"}))
    await until(lambda: out.last("result")["summary"].startswith("I haven't"))
    await until(lambda: len(session._live()) == 1)
    agent.runs[cocoa]["go"].set()
    await until(lambda: not session._live())
    assert await type_(t, "what did you find about cocoa?") == "Done a-1."


async def test_found_says_the_answer_not_a_reminder_drawn_on_its_card(path):
    t = boot(path)
    await ask(t, "tea")
    t = boot(path)
    await act(t, recent.history(t[0])[0].id, "open")
    await t[0].notice("due-1", "Your timer is done.")
    assert recent.found(t[0], "what did you find about tea")[0] == "From before Swift restarted: Done a-1."


async def test_a_reply_to_found_from_before_carries_no_other_conversation(path):
    t = boot(path)
    await ask(t, "tea")
    t = boot(path)
    t[0].followup_s = 300.0
    await ask(t, "coffee")
    await hey(t, "what did you find about tea?")
    await until(lambda: "From before" in t[1].last("result")["summary"] and not t[0]._live())
    request = await sent(t, hey, "research that in more detail")
    assert "coffee" not in request, request


async def test_a_file_another_program_holds_is_never_written_over_and_comes_back_when_free(path):
    """A real exclusive Windows handle at start (a backup or a virus scanner): nothing is lost."""
    import ctypes
    from ctypes import wintypes

    t = boot(path)
    await ask(t, "tea")
    await act(t, "recent:a-1", "pin")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    handle = kernel.CreateFileW(str(path), 0x80000000, 0, None, 3, 0x80, None)  # read, no sharing
    try:
        t = boot(path)
        assert recent.pins(t[0]) == [] and t[0]._gone.store.unread
        await ask(t, "coffee")
        await recent.tick(t[0])
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))
    assert titles(path) == ["research the history of tea"] and not (path.parent / "answers.json.bad").exists()
    await recent.tick(t[0])  # a minute later: free again
    assert [i.title for i in recent.pins(t[0])] == ["research the history of tea"]
    assert titles(path) == ["research the history of tea", "research the history of coffee"]


async def test_an_old_pin_unpinned_by_mistake_has_its_days_again(path):
    t = boot(path)
    worked(t[0], 1, age_days=80)
    await act(t, "recent:w-1", "pin")
    await act(t, "pinned:w-1", "unpin")
    await recent.tick(t[0])
    assert titles(path) == ["request 1"] and [i.title for i in recent.history(t[0])] == ["request 1"]
    t = boot(path)
    assert [i.title for i in recent.history(t[0])] == ["request 1"]


async def test_the_backends_minute_loop_ages_them(path, monkeypatch):
    from swift.backend import __main__ as backend

    t = boot(path)
    worked(t[0], 1, summary="SECRET")
    recent.extras(t[0])
    run = t[0]._gone.kept[0]
    answer, entry, rid = t[0]._gone.worked[run]
    t[0]._gone.worked[run] = (answer, {**entry, "since_ms": entry["since_ms"] - 8 * DAY_MS}, rid)

    class Recordings:
        test_dir = path.parent

        def tick(self) -> None: ...

    task = asyncio.create_task(backend._keep_recordings(Recordings(), t[0], None, every_s=1.0))  # type: ignore[arg-type]
    await asyncio.sleep(1.5)
    task.cancel()
    assert not path.exists()


async def test_keep_days_zero_keeps_nothing_pins_included(path):
    t = boot(path)
    await ask(t, "tea")
    t = boot(path, keep_days=0)
    assert not path.exists() and recent.history(t[0]) == []
    await ask(t, "coffee")
    await act(t, "recent:a-1", "pin")
    assert not path.exists() and hints(t[1])


# ---- after a restart ------------------------------------------------------------------------------


async def test_an_opened_kept_answer_is_drawn_marked_and_nothing_runs(path):
    t = boot(path)
    await ask(t, "tea", {"kind": "text", "text": "the long part"})
    t = boot(path)
    session, out, agent, _ = t
    (item,) = recent.history(session)
    await act(t, item.id, "open")
    shown = out.last("result")
    assert shown["summary"] == "Done a-1." and shown["details"] == {"kind": "text", "text": "the long part"}
    assert shown["note"].startswith("From before Swift restarted · ") and shown["agent"] is None
    assert agent.requests == [] and not session.busy
    assert await type_(t, "what did you find about tea?") == "From before Swift restarted: Done a-1."
    assert agent.requests == []


async def test_a_summary_kept_without_its_details_says_so(path):
    t = boot(path)
    await ask(t, "tea", {"kind": "text", "text": "x" * 20_000})
    t = boot(path)
    await act(t, recent.history(t[0])[0].id, "open")
    assert t[1].last("result")["note"].endswith("only the summary was kept")


async def test_a_worker_shape_survives_a_restart(path):
    shape, _ = shapes.check({"shape": "compare", "items": ["a", "b"], "rows": [{"label": "cost", "values": ["1", "2"]}]})
    assert shape is not None
    details = shapes.details(shape)
    t = boot(path)
    await ask(t, "tea", details)
    t = boot(path)
    await act(t, recent.history(t[0])[0].id, "open")
    assert t[1].last("result")["details"] == details


# ---- a reply to a reopened answer (finding 7) -------------------------------------------------------

KEPT = "KEPT-TEXT-OF-TEA"


async def reopened(path: Path, followup_s: float = 300.0) -> Any:
    """Restarted; a conversation about coffee, then the kept tea answer opened in front of it."""
    t = boot(path)
    await ask(t, "tea", {"kind": "text", "text": KEPT})
    t = boot(path)
    t[0].followup_s = followup_s
    await ask(t, "coffee")
    await act(t, recent.history(t[0])[0].id, "open")
    assert t[0]._focus.title == "research the history of tea"
    return t


async def type_thread(t: Any, text: str) -> None:
    """Typed with the card on screen, as the overlay sends it: it names the card's conversation."""
    await t[0].handle(Message("text", {"text": text, "thread_id": t[1].last("result")["thread_id"]}))


async def type_only(t: Any, text: str) -> None:
    await t[0].handle(Message("text", {"text": text}))


async def hey(t: Any, text: str) -> None:
    await say(t[0], t[3], f"Hey Swift, {text}")


async def mic(t: Any, text: str) -> None:
    """The card's own mic button: a follow-up in the card's conversation."""
    t[3].text = text
    await t[0].handle(Message("listen.card", {}))
    await asyncio.sleep(0.2)
    if t[0]._released is not None:
        t[0]._released.set()


WAYS = [type_thread, type_only, hey, mic]


async def sent(t: Any, way: Any, text: str) -> str:
    session, out, agent, _ = t
    before = len(agent.requests)
    await way(t, text)
    await until(lambda: len(agent.requests) > before and f"a-{before + 1}" in agent.runs)
    agent.runs[f"a-{before + 1}"]["go"].set()
    await until(lambda: out.last("result")["summary"] == f"Done a-{before + 1}.")
    await until(lambda: not session._live())
    await asyncio.sleep(1.0)  # on the virtual clock: the next exchange is later than this one
    return agent.requests[-1]


@pytest.mark.parametrize("way", WAYS)
async def test_a_reply_to_a_kept_answer_carries_no_other_conversation_and_no_kept_text(path, way):
    t = await reopened(path)
    first = await sent(t, way, "research shorter versions of that")
    assert first.rstrip().endswith("research shorter versions of that")
    assert not any(w in first for w in ("coffee", KEPT, "Done a-", "history of tea", "[Context"))
    second = await sent(t, way, "research even shorter versions of that")  # goes on from the first reply only
    assert "research shorter versions of that" in second and "Done a-2." in second
    assert not any(w in second for w in ("coffee", KEPT, "history of tea", "Done a-1."))
    third = await sent(t, way, "research the shortest versions of that")
    assert "even shorter" in third and not any(w in third for w in ("coffee", KEPT, "Done a-1."))


@pytest.mark.parametrize("way", WAYS)
async def test_the_same_reply_to_this_sessions_own_card_does_carry_it(path, way):
    """What the test above would see if the guard did nothing."""
    t = boot(path)
    t[0].followup_s = 300.0
    await ask(t, "coffee")
    assert "coffee" in await sent(t, way, "research shorter versions of that")


async def test_a_request_that_ends_meanwhile_doesnt_get_into_the_replys_context(path):
    t = await reopened(path)
    session, out, agent, stt = t
    kept = session._focus.ui_id
    agent_run = await started(session, out, agent, stt, "Hey Swift, research the history of cocoa")
    await act(t, f"recent:{kept}", "open")
    agent.runs[agent_run]["go"].set()
    await until(lambda: not session._live())
    await act(t, f"recent:{kept}", "open")
    first = await sent(t, type_thread, "research shorter versions of that")
    assert not any(w in first for w in ("cocoa", "coffee", KEPT))


async def test_a_request_that_ends_while_the_first_reply_runs_doesnt_get_into_the_second(path):
    t = await reopened(path)
    session, out, agent, stt = t
    cocoa = await started(session, out, agent, stt, "Hey Swift, research the history of cocoa")
    await act(t, next(f"recent:{r.ui_id}" for r in session._gone.kept if recent._restored(r)), "open")
    thread = out.last("result")["thread_id"]
    await session.handle(Message("text", {"text": "research shorter versions of that", "thread_id": thread}))
    await until(lambda: "a-3" in agent.runs)
    agent.runs[cocoa]["go"].set()
    await until(lambda: len(session._live()) == 1)
    await asyncio.sleep(1.0)
    agent.runs["a-3"]["go"].set()
    await until(lambda: not session._live())
    await session.handle(Message("text", {"text": "research even shorter versions", "thread_id": thread}))
    await until(lambda: len(agent.requests) == 4)
    assert "research shorter versions of that" in agent.requests[-1]
    assert not any(w in agent.requests[-1] for w in ("cocoa", "coffee", KEPT))
    await finish_all(session, agent)


def clean(request: str) -> bool:
    return not any(w in request for w in ("coffee", "cocoa", KEPT, "history of tea", "Done a-1."))


async def misheard(t: Any) -> None:
    """A reply Swift can't be sure of, so it asks for it again; the next one is said clearly."""
    t[3].probs = dict.fromkeys(["research", "shorter", "versions", "of", "that"], 0.2)
    await hey(t, "research shorter versions of that")
    await asyncio.sleep(0.2)
    t[3].probs = None


async def tap(t: Any) -> None:
    """The hotkey tapped, then nothing heard on it."""
    for text in ("", ""):
        t[3].text = text
        await t[0].handle(Message("ptt", {"state": "down"}))
        await asyncio.sleep(0.05)
        await t[0].handle(Message("ptt", {"state": "up"}))
        await asyncio.sleep(0.3)


async def local(t: Any) -> None:
    await hey(t, "what time is it?")
    await asyncio.sleep(0.3)


async def light(t: Any) -> None:
    class Quick:
        async def answer(self, text: str) -> str:
            return "Paris."

    t[0].quick = Quick()
    await hey(t, "what is the capital of France?")
    await asyncio.sleep(0.3)
    t[0].quick = None


@pytest.mark.parametrize("way", [type_only, hey, mic])
@pytest.mark.parametrize("first", [misheard, tap, local, light])
async def test_whatever_became_of_the_first_reply_the_next_one_carries_no_other_conversation(path, first, way):
    t = await reopened(path)
    await first(t)
    await until(lambda: not t[0]._live())
    request = await sent(t, way, "research shorter versions of that")
    assert clean(request), request


@pytest.mark.parametrize("way", WAYS)
async def test_another_request_ending_while_a_reply_runs_never_gets_into_the_next(path, way):
    t = await reopened(path)
    session, out, agent, stt = t
    cocoa = await started(session, out, agent, stt, "Hey Swift, research the history of cocoa")
    await act(t, next(f"recent:{r.ui_id}" for r in session._gone.kept if recent._restored(r)), "open")
    await way(t, "research shorter versions of that")
    await until(lambda: "a-3" in agent.runs)
    agent.runs[cocoa]["go"].set()
    await until(lambda: len(session._live()) == 1)
    await asyncio.sleep(1.0)
    agent.runs["a-3"]["go"].set()
    await until(lambda: not session._live())
    await until(lambda: session._focus.ui_id == "a-3")
    second = await sent(t, way, "research even shorter versions of that")
    assert "research shorter versions of that" in second and clean(second), second


async def test_try_again_after_a_failed_reply_carries_no_other_conversation(path):
    t = await reopened(path)
    session, out, agent, stt = t
    cocoa = await started(session, out, agent, stt, "Hey Swift, research the history of cocoa")
    await act(t, next(f"recent:{r.ui_id}" for r in session._gone.kept if recent._restored(r)), "open")
    result = agent.result
    agent.result = lambda run_id: _failing(run_id, result)  # type: ignore[method-assign]
    await hey(t, "research shorter versions of that")
    await until(lambda: "a-3" in agent.runs)
    agent.runs[cocoa]["go"].set()
    await until(lambda: len(session._live()) == 1)
    agent.runs["a-3"]["go"].set()
    await until(lambda: not session._live())
    agent.result = result  # type: ignore[method-assign]
    await session.handle(Message("retry", {}))
    await until(lambda: len(agent.requests) == 4)
    assert clean(agent.requests[-1]), agent.requests[-1]
    await finish_all(session, agent)


async def _failing(run_id: str, result: Any) -> Any:
    return ExecResult("error", "the service timed out") if run_id == "a-3" else await result(run_id)


async def test_a_resumed_conversation_is_not_part_of_the_kept_answers(path):
    """"Continue" with a kept answer in front picks up the unfinished task; a later reply to the answer doesn't carry it."""
    t = await reopened(path)
    session, out, agent, stt = t
    kept = session._focus.ui_id
    cocoa = await started(session, out, agent, stt, "Hey Swift, research the history of cocoa")
    await session.handle(Message("cancel", {}))
    await until(lambda: not session._live())
    assert cocoa in agent.cancelled and session.parked.newest() is not None
    await act(t, f"recent:{kept}", "open")
    await hey(t, "continue")
    await until(lambda: len(agent.requests) == 3 and session.dialogue.pending is not None)  # ("task": this agent asks)
    assert "cocoa" in agent.requests[-1]
    session._settle(session.dialogue.pending, None)
    agent.runs["a-3"]["go"].set()
    await until(lambda: not session._live())
    await act(t, f"recent:{kept}", "open")
    request = await sent(t, hey, "research shorter versions of that")
    assert clean(request), request


async def test_typed_into_another_card_with_a_kept_answer_in_front_goes_on_with_that_card(path):
    t = await reopened(path)
    coffee = next(r for r in [*t[0]._runs, *t[0]._gone.kept] if r.title.endswith("coffee"))
    await t[0].handle(Message("text", {"text": "research more of that", "thread_id": coffee.thread}))
    await until(lambda: len(t[2].requests) == 2)
    assert "coffee" in t[2].requests[-1]
    await finish_all(t[0], t[2])


async def test_swifts_own_last_answer_is_not_the_context_of_a_kept_ones_reply(path):
    t = await reopened(path)
    kept = t[0]._focus
    assert (await type_(t, "what day is it a week from today?")).strip()
    await act(t, f"recent:{kept.ui_id}", "open")
    request = await sent(t, hey, "and what is that day known for in France?")
    assert "a week from today" not in request and "[Context" not in request


async def test_found_then_a_reply_sends_no_kept_text(path):
    t = boot(path)
    await ask(t, "tea")
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["answers"][0]["answer"]["summary"] = KEPT
    path.write_text(json.dumps(raw), encoding="utf-8")
    t = boot(path)
    assert KEPT in await type_(t, "what did you find about tea?")
    assert KEPT not in await sent(t, type_only, "research that in more detail")


# ---- nothing escapes ------------------------------------------------------------------------------


async def test_a_disk_that_cant_be_written_never_breaks_a_request(path, monkeypatch):
    t = boot(path)
    monkeypatch.setattr("os.replace", lambda *a: (_ for _ in ()).throw(PermissionError("SECRET")))
    monkeypatch.setattr(Path, "unlink", lambda *a, **k: (_ for _ in ()).throw(PermissionError("SECRET")))
    await ask(t, "tea")
    await act(t, "recent:a-1", "pin")
    assert [i.title for i in recent.pins(t[0])] == ["research the history of tea"]
    monkeypatch.undo()
    recent.extras(t[0])
    assert titles(path) == ["research the history of tea"]  # written as soon as it can be


async def test_swift_log_gets_counts_and_codes_never_content(path, monkeypatch):
    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), format="{message} {extra} {exception}", level="TRACE", filter=lambda r: r["name"] in ("swift.kept_answers", "swift.recent"))
    try:
        t = boot(path)
        worked(t[0], 1, summary="SECRET-ANSWER")
        await act(t, "recent:w-1", "pin")
        boot(path)
        for target in ("os.replace",):
            with monkeypatch.context() as m:
                m.setattr(target, lambda *a: (_ for _ in ()).throw(PermissionError("SECRET-PATH")))
                worked(t[0], 2, summary="SECRET-ANSWER")
                recent.extras(t[0])
        path.write_text("{SECRET-FILE", encoding="utf-8")
        boot(path)
    finally:
        logger.remove(sink)
    log = "\n".join(lines)
    assert "kept answers loaded" in log and "not written" in log and "set aside" in log
    assert not any(w in log for w in ("SECRET", "request 1", "words 1", "request 2"))
    await finish_all(t[0], t[2])


async def test_new_topic_ends_a_kept_answers_line(path):
    t = await reopened(path)
    await sent(t, hey, "research shorter versions of that")
    await type_(t, "new topic")
    request = await sent(t, hey, "research that further")
    assert "shorter" not in request and "[Context" not in request, request
