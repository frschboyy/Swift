"""A2: a follow-up on a card is part of the same run (docs/explorations/a2-followup-same-run.md).

Each guard fails with its piece of ``threadrun.py`` / ``runs.py`` removed (see the note's table)."""

from __future__ import annotations

import asyncio
import contextvars
from typing import Any

from settling import settled
from test_followup import Scripted, ask, make

from swift import recent, runs
from swift.executors.base import ExecResult
from swift.ipc.protocol import Message
from swift.session import Session
from swift.runs import RunRecords


async def follow(session: Session, thread: str, text: str, source: str = "text") -> None:
    await session.handle(Message(source, {"text": text, "thread_id": thread}))
    await settled(session)


def ids(out: Any, kind: str | None = None) -> set[str]:
    return {m.data["run_id"] for m in out.messages if "run_id" in m.data and (kind is None or m.type == kind)}


async def test_a_follow_up_is_drawn_under_the_first_runs_id() -> None:
    session, out, spy, records = make(Scripted(("done", "Football began in 1863."), ("done", "It was England.")))
    await ask(session, "Who invented football?")
    first = ids(out)
    assert first == {"spy-1"}
    await follow(session, records[0]["thread"], "Where?")
    assert len(spy.calls) == 2 and records[1]["thread"] == records[0]["thread"]
    assert ids(out) == first  # the provider's own id (spy-2) never reaches the overlay
    assert out.last("result")["run_id"] == "spy-1" and out.last("result")["summary"] == "It was England."


async def test_a_new_request_is_a_run_of_its_own() -> None:
    session, out, spy, records = make()
    await ask(session, "Who invented football?")
    await ask(session, "Is the tea ready?")  # the hotkey, not a follow-up on the card
    assert ids(out) == {"spy-1", "spy-2"}


async def test_a_retry_or_correction_does_not_join(monkeypatch: Any) -> None:
    session, out, spy, records = make()
    await ask(session, "Who invented football?")
    session._launch({"source": "retry", "continues": records[0]["thread"], "executor": "spy"},
                    lambda r: _words("Who invented football?"), session.executor, session.executor.start)
    await settled(session)
    assert ids(out) == {"spy-1", "spy-2"}


async def _words(text: str) -> str:
    return text


async def test_stop_on_the_shared_id_stops_the_follow_up_only() -> None:
    hold = asyncio.Event()

    class Slow(Scripted):
        async def result(self, run_id: str) -> ExecResult:
            if run_id == "spy-2":
                await hold.wait()
            return await super().result(run_id)

    session, out, spy, records = make(Slow())
    await ask(session, "Who invented football?")
    await session.handle(Message("text", {"text": "Where?", "thread_id": records[0]["thread"]}))
    for _ in range(50):
        await asyncio.sleep(0.01)
        if any(r.alive for r in session._runs):
            break
    live = [r for r in session._runs if r.alive]
    assert len(live) == 1 and live[0].ui_id == "spy-1"
    await session.handle(Message("run.stop", {"run_id": "spy-1"}))
    await settled(session)
    assert records[1]["status"] == "cancelled" and records[0].get("status") != "cancelled"
    assert not any(r.alive for r in session._runs)
    hold.set()


async def test_the_follow_ups_record_names_the_root_and_the_journal_does_too() -> None:
    session, out, spy, records = make()
    await ask(session, "Who invented football?")
    await follow(session, records[0]["thread"], "Where?")
    root = records[0]["id"]
    started = session.runs.events(records[1]["id"])[0]
    assert started["event"] == "started" and started["root"] == root
    names = [e["event"] for e in session.runs.events(root)]
    assert names[-2:] == ["followup", "followup_ended"] and names.count("ended") == 1
    assert session.runs.status(root) == "ended"
    assert "root" not in session.runs.events(root)[0]  # the first run is nobody's follower


def test_a_follow_up_keeps_the_root_running_and_writes_the_root_to_the_journal() -> None:
    records = RunRecords(None)
    records.event("root", "started")
    records.event("root", "ended")
    rec = {"id": "second", "source": "text", "thread": "t"}

    def begin() -> str | None:
        records.begin(rec, root="root")
        assert records.status("root") == "running"
        return runs.current.get()

    assert contextvars.copy_context().run(begin) == "root"  # the journal reads this
    records.end(rec)
    assert records.status("root") == "ended"
    alone = {"id": "other", "source": "text", "thread": "u"}
    assert contextvars.copy_context().run(lambda: (records.begin(alone), runs.current.get())[1]) == "other"


async def test_nothing_is_shared_between_the_two_requests_approvals() -> None:
    session, out, spy, records = make()
    await ask(session, "Who invented football?")
    await follow(session, records[0]["thread"], "Where?")
    # Each request has its own record of what was approved (none carried over), own scope and provider run.
    assert records[1]["approvals"] == [] and records[0]["approvals"] == []
    assert records[1]["id"] != records[0]["id"]
    assert not hasattr(session._roots, "grants")


async def test_history_lists_the_thread_once_and_opens_the_latest_answer() -> None:
    session, out, spy, records = make(Scripted(("done", "A"), ("done", "B")))
    await ask(session, "Who invented football?")
    await follow(session, records[0]["thread"], "Where?")
    await ask(session, "Is the tea ready?")  # the thread's cards leave the front
    mine = [r for r in recent._ended(session) if r.ui_id == "spy-1"]
    assert len(mine) == 1 and mine[0].answer.data["summary"] == "B"  # one entry; opening it shows the latest answer
    assert [i.id for i in recent.history(session)].count("recent:spy-1") == 1


def test_a_shared_id_finds_the_run_still_going_not_the_finished_first_one() -> None:
    from types import SimpleNamespace as NS

    from swift.threadrun import Roots

    def run(alive: bool) -> Any:
        return NS(ui_id="spy-1", alive=alive, row=lambda: {"run_id": "spy-1"})

    done, going = run(False), run(True)
    assert Roots(None).find([done, going], "spy-1") is going
    assert Roots(None).find([going, done], "spy-1") is going
    assert Roots(None).find([done], "spy-1") is done and Roots(None).find([done], "x") is None


class _Fake:  # a Run stand-in that can be weakly referenced (SimpleNamespace can't)
    def __init__(self, ui_id: str, alive: bool, active: Any = None) -> None:
        self.ui_id, self.alive, self.active = ui_id, alive, active

    def row(self) -> dict[str, str]:
        return {"run_id": self.ui_id}


def _roots_with_a_follow_up(alive: bool = False) -> tuple[Any, Any, Any]:
    from types import SimpleNamespace as NS

    from swift.threadrun import Roots

    events = [{"event": "worker"}]
    session = NS(_runs=[], _gone=[], _focus=None, runs=NS(events=lambda _id: events), _current=lambda: None)
    root = _Fake("spy-1", False)
    roots = Roots(session)
    assert roots.join(root, {"thread": "t", "id": "r1"}, False) is None
    follow = _Fake("spy-2", alive, ("exec", "spy-2"))
    assert roots.join(follow, {"thread": "t", "id": "r2", "source": "followup"}, True) == "r1"
    return roots, root, follow


def test_the_provider_id_is_rewritten_whichever_task_sends_the_frame() -> None:
    roots, _root, follow = _roots_with_a_follow_up()
    assert follow.ui_id == "spy-1" and roots.shared("spy-2") == "spy-1"  # _current() is none here: no contextvar needed
    assert roots.shared("spy-9") == "spy-9" and roots.shared(None) is None


def test_a_second_follow_up_does_not_join_while_the_first_is_still_going() -> None:
    roots, _root, _follow = _roots_with_a_follow_up(alive=True)
    again = _Fake("spy-3", True)
    assert roots.join(again, {"thread": "t", "id": "r3", "source": "followup"}, True) is None and again.ui_id == "spy-3"


def test_joined_runs_are_not_kept_alive_by_the_roots() -> None:
    import gc

    roots, _root, follow = _roots_with_a_follow_up()
    assert len(roots._joined) == 1
    del follow
    gc.collect()
    assert len(roots._joined) == 0
