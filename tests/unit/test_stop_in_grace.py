"""SEND-STOP-01 (owner, 2026-12-07 01:09): Send on the card, then Stop during "Sending in 5 seconds", and the email went
anyway. The worker's tool call runs in the agent SDK's own detached task (its in-process MCP server), not under the
run's task, so cancelling the run never reached the gateway's grace sleep: the countdown ran out and it sent.

These go the real way: the overlay's own message (the working card's Stop and Esc send ``cancel``; the live view's
Stop sends ``run.stop``), through the session, to the gateway, with the fake mail connector."""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

import pytest
from test_runs import Agent, finish_all, make, started, until

from swift.executors.base import ExecEvent, ExecResult
from swift.ipc.protocol import Message


class SdkLike(Agent):
    """Like Claude Code: Swift's tool call runs in a task of its own, which a cancel of the run doesn't reach
    (the SDK cancels it only once its turn and its MCP server close)."""

    async def _work(self, run_id: str, run: dict[str, Any]) -> ExecResult:
        try:
            assert self.tools is not None
            found = await self.tools.call("find_contact", {"query": "lecturer"}, run=run_id)
            address = found.data["candidates"][0]["email"]
            draft = await self.tools.call("draft_email", {"to": [address], "subject": "Thursday", "body": "I'll miss it."},
                                          run=run_id)
            run["tool"] = asyncio.create_task(self.tools.call("send_email", {"draft_id": draft.data["draft_id"]}, run=run_id))
            await asyncio.shield(run["tool"])
            await run["go"].wait()
            return ExecResult("done", f"Done {run_id}.")
        finally:
            run["queue"].put_nowait(None)

    async def cancel(self, run_id: str) -> None:
        self.cancelled.append(run_id)
        self.runs[run_id]["task"].cancel()  # the pump, never the tool call
        with contextlib.suppress(asyncio.CancelledError):
            await self.runs[run_id]["task"]


def _send_states(out: Any) -> list[dict[str, Any]]:
    return [m.data["data"] for m in out.messages if m.type == "artifact" and m.data["kind"] == "send_status"]


@pytest.mark.parametrize("stop", ["cancel", "run.stop"])
async def test_a_stop_during_the_countdown_keeps_the_email(stop: str) -> None:
    session, out, _records, agent, stt = make(SdkLike)
    gateway = session.tools.gateway
    gateway.send_grace_s = 1.0
    await started(session, out, agent, stt, "Hey Swift, email my lecturer about Thursday")
    await until(lambda: out.last("confirm.request")["tool"] == "send_email")
    run_id = out.last("confirm.request")["run_id"]
    await session.handle(Message("confirm.reply", {"request_id": out.last("confirm.request")["request_id"], "decision": "approve"}))
    await until(lambda: any(s["state"] == "sending" and "stop" in s.get("reason", "") for s in _send_states(out)))
    await session.handle(Message(stop, {"run_id": run_id} if stop == "run.stop" else {}))
    await asyncio.wait_for(agent.runs[run_id]["tool"], 3)  # the tool call ends at once, not when the countdown would
    assert session.tools.connector.sent == []
    assert gateway.journal.entries[-1]["state"] == "CANCELLED" and gateway.journal.entries[-1]["reason"] == "stopped_in_time"
    assert _send_states(out)[-1] == {**_send_states(out)[-1], "state": "failed", "reason": "You stopped it in time: it wasn't sent."}
    await asyncio.sleep(1.5)  # past the countdown: still nothing sent
    assert session.tools.connector.sent == []
    await finish_all(session, agent)


@pytest.mark.parametrize("stop", ["cancel", "run.stop"])
async def test_a_stop_once_it_has_gone_says_so_and_isn_t_kept_to_pick_up(stop: str) -> None:
    """SEND-STOP-02: after the send, a Stop said "Cancelled." and parked the run as unfinished; reopened, a new run
    spent 37 s finding the email had gone. It says it was sent and can't be undone, and nothing waits in the stack."""
    from swift.parked import ParkedThreads

    session, out, records, agent, stt = make(SdkLike, parked=ParkedThreads(None))
    session.tools.gateway.send_grace_s = 0.2
    await started(session, out, agent, stt, "Hey Swift, email my lecturer about Thursday")
    await until(lambda: out.last("confirm.request")["tool"] == "send_email")
    run_id = out.last("confirm.request")["run_id"]
    await session.handle(Message("confirm.reply", {"request_id": out.last("confirm.request")["request_id"], "decision": "approve"}))
    await asyncio.wait_for(agent.runs[run_id]["tool"], 3)
    assert len(session.tools.connector.sent) == 1
    await session.handle(Message(stop, {"run_id": run_id} if stop == "run.stop" else {}))
    await until(lambda: out.last("result")["status"] == "done")
    assert out.last("result")["summary"] == "Already sent to Dr Ada Lovelace: stopping can't undo it."
    await until(lambda: records)
    assert "parked" not in records[-1] and session.parked.get(records[-1]["thread"]) is None
    await finish_all(session, agent)


def _parked_run(**kw: Any) -> Any:
    from swift.parked import ParkedThreads

    return make(kw.pop("cls", SdkLike), parked=ParkedThreads(None))


async def _approve(session: Any, out: Any, seen: int = 0) -> str:
    await until(lambda: len([m for m in out.messages if m.type == "confirm.request"]) > seen
                and out.last("confirm.request")["tool"] == "send_email")
    card = out.last("confirm.request")
    await session.handle(Message("confirm.reply", {"request_id": card["request_id"], "decision": "approve"}))
    return card["run_id"]


async def test_a_stop_while_the_email_is_going_says_it_went() -> None:
    """SEND-STOP-04 (review of PR #15): a stop after the countdown, while the service still had the email, said
    "Cancelled." and parked the run, and then the email went: the executor's stop doesn't wait for the SDK's tool task."""
    session, out, records, agent, stt = _parked_run()
    session.tools.gateway.send_grace_s = 0.2
    connector = session.tools.connector
    send = connector.send

    async def slow(email: Any) -> Any:
        await asyncio.sleep(0.6)  # Gmail takes about a second
        return await send(email)

    connector.send = slow
    await started(session, out, agent, stt, "Hey Swift, email my lecturer about Thursday")
    await _approve(session, out)
    await until(lambda: any(s["state"] == "sending" and "stop" not in s.get("reason", "") for s in _send_states(out)), 3)
    assert connector.sent == []
    await session.handle(Message("cancel", {}))
    await until(lambda: records, 5)
    assert len(connector.sent) == 1
    assert (out.last("result")["status"], out.last("result")["summary"]) == ("done", "Already sent to Dr Ada Lovelace: stopping can't undo it.")
    assert "parked" not in records[-1] and session.parked.get(records[-1]["thread"]) is None
    await finish_all(session, agent)


class GoesOn(SdkLike):
    """Sends the email, then goes on: with "and look it up" it works on (a step); with "and another" it sends a second."""

    async def _work(self, run_id: str, run: dict[str, Any]) -> ExecResult:
        try:
            assert self.tools is not None
            found = await self.tools.call("find_contact", {"query": "lecturer"}, run=run_id)
            address = found.data["candidates"][0]["email"]
            for subject in ("Thursday", "Friday") if "another" in run["words"] else ("Thursday",):
                draft = await self.tools.call("draft_email", {"to": [address], "subject": subject, "body": "Hello."}, run=run_id)
                run["tool"] = asyncio.create_task(self.tools.call("send_email", {"draft_id": draft.data["draft_id"]}, run=run_id))
                await asyncio.shield(run["tool"])
            if "look it up" in run["words"]:
                run["queue"].put_nowait(ExecEvent("step", "Searching the web", activity="searching"))
            await run["go"].wait()
            return ExecResult("done", f"Done {run_id}.")
        finally:
            run["queue"].put_nowait(None)


async def test_a_stop_during_later_work_keeps_the_rest_to_pick_up() -> None:
    """SEND-STOP-05 (review of PR #15): any email the run had sent made a later stop say "Already sent" and drop the
    unfinished rest. Only the send the stop came during, or right after, counts."""
    session, out, records, agent, stt = _parked_run(cls=GoesOn)
    session.tools.gateway.send_grace_s = 0.1
    await started(session, out, agent, stt, "Hey Swift, email my lecturer about Thursday and look it up")
    run_id = await _approve(session, out)
    await asyncio.wait_for(agent.runs[run_id]["tool"], 3)
    await until(lambda: any(m.type == "step" and m.data.get("text") == "Searching the web" for m in out.messages))
    await session.handle(Message("cancel", {}))
    await until(lambda: records, 5)
    assert len(session.tools.connector.sent) == 1
    assert (out.last("result")["status"], records[-1].get("parked")) == ("cancelled", "stopped")
    await finish_all(session, agent)


async def test_a_second_send_stopped_in_its_countdown_is_kept_to_pick_up() -> None:
    session, out, records, agent, stt = _parked_run(cls=GoesOn)
    session.tools.gateway.send_grace_s = 1.0
    await started(session, out, agent, stt, "Hey Swift, email my lecturer about Thursday and another")
    run_id = await _approve(session, out)
    await until(lambda: len(session.tools.connector.sent) == 1, 3)
    await _approve(session, out, seen=1)
    await until(lambda: _send_states(out)[-1]["state"] == "sending" and "stop" in _send_states(out)[-1].get("reason", ""))
    await session.handle(Message("cancel", {}))
    await asyncio.wait_for(agent.runs[run_id]["tool"], 3)
    await until(lambda: records, 5)
    assert [e.subject for e in session.tools.connector.sent] == ["Thursday"]
    assert (out.last("result")["status"], records[-1].get("parked")) == ("cancelled", "stopped")
    await finish_all(session, agent)
