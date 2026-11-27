"""The tray's "Clear kept answers" (ADR-022): one of Swift's own runs, asking on its own card before it deletes.

Deleting permanently is level 3 (CLAUDE.md), so the click in the tray only asks. The gateway's card says how many, and
``intake.approves`` decides what approves it (a click on the card, the hotkey, or Swift's name; never typed words).
The approval covers exactly the answers there were when the card was made: what ends later, or still runs, stays.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from swift import recent
from swift.connectors.base import ConnectorError
from swift.executors.base import SWIFT, ExecEvent, ExecResult, LocalRuns, WorkerTask
from swift.failures import Failure
from swift.security.gateway import Action, call_digest

REQUEST = "Clear kept answers"


def _n(count: int, what: str) -> str:
    return f"{count} {what}{'' if count == 1 else 's'}"


def _failed(why: str) -> ExecResult:
    return ExecResult("error", "", failure=Failure(
        "clear_failed", "Couldn't delete the kept answers", why,
        "Try again. If it keeps happening, quit Swift and delete answers.json in its data folder."))


class ClearAnswers(LocalRuns):
    name = "clear_answers"
    provider = SWIFT
    takes_slot = False  # Swift's own question: it never waits behind three workers (R-03)

    def __init__(self, session: Any) -> None:
        super().__init__()
        self._session = session
        self._run: Any = None

    async def ask(self) -> None:
        """The tray's click. A second one while its card waits brings that card forward."""
        if self._run is None or not self._run.alive:
            self._run = self._session.start_own(self, REQUEST, "clear_answers")
        elif (card := next(iter(self._run.confirm_ids), None)) is not None:
            await self._session._open_card(card)

    async def start(self, task: WorkerTask) -> str:
        run_id = f"clear-{next(self._ids)}"
        self._results[run_id] = None
        return run_id

    async def events(self, run_id: str) -> AsyncIterator[ExecEvent]:
        self._get(run_id)
        self._results[run_id] = await self._clear()
        return
        yield  # an async generator with no events: the card is the gateway's

    async def _clear(self) -> ExecResult:
        session = self._session
        await recent.tick(session)  # a file that couldn't be read at start, if it can be now
        if session._gone.store is not None and session._gone.store.unread:
            return _failed("Another program has the file open, so nothing was deleted.")
        what = recent.clearable(session)
        if what.nothing:
            return ExecResult("done", "There are no kept answers.")
        if session.tools is None or session._scope is None:
            return ExecResult("rejected", "Swift can't ask you on a card now, so nothing was deleted.")

        async def perform() -> str:
            if not recent.clear(session, what):
                raise ConnectorError("The file couldn't be deleted.", reason="not_deleted")
            return "cleared"

        pins = f", {what.pins} of them pinned," if what.pins else ""
        outcome = await session.tools.gateway.execute(session._scope, Action(
            tool="clear_answers", targets=(), targets_required=False, artifact_id=None,
            title=f"Delete {_n(what.count, 'kept answer')}?" if what.count else "Empty History?",
            detail=(f"Deletes {_n(what.count, 'answer')}{pins} kept on this PC, and empties History and the pins. "
                    "It can't be undone. A request still running isn't touched."),
            digest=lambda: call_digest("clear_answers", recent.state(session, what)), perform=perform,
        ))
        if outcome.status == "done":
            left = len(recent.clearable(session).runs)
            later = f" {_n(left, 'request')} that ended since then stayed." if left else ""
            return ExecResult("done", (f"Cleared {_n(what.count, 'kept answer')}." if what.count else "History is empty.") + later)
        if outcome.status == "failed":
            return _failed("They may still be on this PC.")
        if outcome.status == "denied":
            return ExecResult("rejected", "They changed while the card was up, so nothing was deleted. Ask again.")
        return ExecResult("rejected", ("I can only delete all of them. " if outcome.status == "revise" else "") + "Nothing was deleted.")
