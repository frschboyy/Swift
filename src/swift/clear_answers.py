"""The tray's "Clear kept answers" (ADR-022) and "Clear saved recordings" (ANS-03): each one of Swift's own runs,
asking on its own card before it deletes.

Deleting permanently is level 3 (CLAUDE.md), so the click in the tray only asks. The gateway's
card says what goes, and ``intake.approves`` decides what approves it (a click on the card, the hotkey, or Swift's name;
never typed words). The approval covers what the card showed, recomputed before anything is deleted.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from swift import recent
from swift.connectors.base import ConnectorError
from swift.executors.base import SWIFT, ExecEvent, ExecResult, LocalRuns, WorkerTask
from swift.failures import Failure
from swift.security.gateway import Action, call_digest


def _n(count: int, what: str) -> str:
    return f"{count} {what}{'' if count == 1 else 's'}"


class _AsksFirst(LocalRuns):
    """One of Swift's own runs whose only work is a delete approved on its own card."""

    provider = SWIFT
    takes_slot = False  # Swift's own question: it never waits behind three workers (R-03)
    request = ""
    what = ""  # "kept answers": the failure card's words

    def __init__(self, session: Any) -> None:
        super().__init__()
        self._session = session
        self._run: Any = None

    async def ask(self) -> None:
        """The tray's click. A second one while its card waits brings that card forward."""
        if self._run is None or not self._run.alive:
            self._run = self._session.start_own(self, self.request, self.name)
        elif (card := next(iter(self._run.confirm_ids), None)) is not None:
            await self._session._open_card(card)

    async def start(self, task: WorkerTask) -> str:
        run_id = f"{self.name.replace('_', '-')}-{next(self._ids)}"
        self._results[run_id] = None
        return run_id

    async def events(self, run_id: str) -> AsyncIterator[ExecEvent]:
        self._get(run_id)
        self._results[run_id] = await self._clear()
        return
        yield  # an async generator with no events: the card is the gateway's

    async def _clear(self) -> ExecResult:
        raise NotImplementedError

    async def _card(self, title: str, detail: str, state: Any, perform: Any) -> str:
        """The gateway's card; its outcome's status."""
        session = self._session
        if session.tools is None or session._scope is None:
            return "no_card"
        outcome = await session.tools.gateway.execute(session._scope, Action(
            tool=self.name, targets=(), targets_required=False, artifact_id=None, title=title, detail=detail,
            digest=lambda: call_digest(self.name, state()), perform=perform))
        return outcome.status

    def _failed(self, why: str, hint: str) -> ExecResult:
        return ExecResult("error", "", failure=Failure("clear_failed", f"Couldn't delete the {self.what}", why, hint))

    def _not_done(self, status: str) -> ExecResult:
        if status == "failed":
            return self._failed(f"Some {self.what} may still be on this PC.", "Try again.")
        if status == "no_card":
            return ExecResult("rejected", "Swift can't ask you on a card now, so nothing was deleted.")
        if status == "denied":
            return ExecResult("rejected", "They changed while the card was up, so nothing was deleted. Ask again.")
        return ExecResult("rejected", ("I can only delete all of them. " if status == "revise" else "") + "Nothing was deleted.")


class ClearAnswers(_AsksFirst):
    name = "clear_answers"
    request = "Clear kept answers"
    what = "kept answers"

    async def _clear(self) -> ExecResult:
        session = self._session
        await recent.tick(session)  # a file that couldn't be read at start, if it can be now
        if session._gone.store is not None and session._gone.store.unread:
            return self._failed("Another program has the file open, so nothing was deleted.", "Try again in a minute.")
        what = recent.clearable(session)
        if what.nothing:
            return ExecResult("done", "There are no kept answers.")

        async def perform() -> str:
            if not recent.clear(session, what):
                raise ConnectorError("The file couldn't be deleted.", reason="not_deleted")
            return "cleared"

        pins = f", {what.pins} of them pinned," if what.pins else ""
        status = await self._card(
            f"Delete {_n(what.count, 'kept answer')}?" if what.count
            else "Delete answers Swift couldn't read?" if what.set_aside else "Empty History?",
            f"Deletes {_n(what.count, 'answer')}{pins} kept on this PC, and empties History and the pins. "
            + ("It also deletes a file of earlier answers that couldn't be read. " if what.set_aside else "")
            + "It can't be undone. A request still running isn't touched.",
            lambda: recent.state(session, what), perform)
        if status == "done":
            left = len(recent.clearable(session).runs)
            later = f" {_n(left, 'request')} that ended since then stayed." if left else ""
            return ExecResult("done", (f"Cleared {_n(what.count, 'kept answer')}." if what.count else "History is empty.") + later)
        return self._not_done(status)


class ClearRecordings(_AsksFirst):
    """ANS-03 (owner, 2026-11-26): the saved recordings and the test set, the same way."""

    name = "clear_recordings"
    request = "Clear saved recordings"
    what = "saved recordings"

    def __init__(self, session: Any, recordings: Any) -> None:
        super().__init__(session)
        self._recordings = recordings

    def _on_disk(self) -> tuple[int, int]:
        rec = self._recordings
        return tuple(len(list(d.glob("*.wav"))) if d.is_dir() else 0 for d in (rec.audio_dir, rec.test_dir))  # type: ignore[return-value]

    async def _clear(self) -> ExecResult:
        clips, tests = self._on_disk()  # two folder listings: cheap enough on the loop
        if not clips + tests:
            return ExecResult("done", "There are no saved recordings.")

        async def perform() -> str:
            await asyncio.to_thread(self._recordings.clear)
            if sum(self._on_disk()):
                raise ConnectorError("Some recordings couldn't be deleted.", reason="not_deleted")
            return "cleared"

        # Bound to "all of them": the card says every recording, and one saved while it waits is one of them.
        status = await self._card(
            "Delete all saved recordings?",
            f"Deletes every recording Swift saved to learn your voice ({_n(clips, 'clip')} now) and the test set "
            f"({_n(tests, 'clip')}), with what you corrected in them. It can't be undone.",
            lambda: "all", perform)
        if status == "done":
            return ExecResult("done", f"Deleted the saved recordings ({_n(clips, 'clip')}) and the test set ({_n(tests, 'clip')}).")
        return self._not_done(status)
