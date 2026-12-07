"""The action gateway: the only path from a tool to a side effect (ADR-010 §4).

``execute`` runs every step in order and stops at the first that fails:

1. validate   the action's own checks (draft exists, fields filled in, not done already)
2. resolve    every target came from the owner's contacts in this run (T1)
3. policy     external side effects always need the owner's approval; reversible ones in
              the owner's own apps (a draft filled in, text written into Word) run
              without a card but are journalled like the rest (ADR-012 §7)
4. confirm    the overlay's confirm card, bound to the payload digest (confirm only)
5. journal    PENDING, metadata only
6. execute    after recomputing the digest: a change voids the approval (T3)
7. verify     the service must return an id; no id is a failure, never "sent"
8. journal    DONE or FAILED
9. audit      one log line through the redaction patcher

Policy fails closed: a tool the table doesn't know is denied.

Undo ("undo that", "that wasn't approved"): an action can say how to reverse itself
(``Action.undo``: a new ``Action`` built from the receipt, e.g. removing the event just
added). The gateway remembers the approved actions it did (``approved``), newest last.
``undo_last`` reverses the newest one, if it can be undone, through this same
``execute``: a confirm card, journalled with ``undoes`` naming the action it reverses.
A sent email has no undo, and the owner is told so.

A worker's own tools (a command, a file edit, a read outside the read folders) are run by the worker,
not here, but their approval is bound the same way (OWN-05): ``bind`` digests the exact tool and
arguments the card was built from, before it is shown; ``allow`` recomputes it from the arguments about
to be handed back, refuses a change, spends the approval so it never covers a second call, and journals
it (``ALLOWED``, metadata only). The worker reports how the call went; Swift doesn't journal that.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import time

import anyio
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from loguru import logger

from swift.connectors.base import Contact, ConnectorError
from swift.security.journal import Journal
from swift import asking, clock
from swift.workflows.scope import RunScope, Sending

# "revise": the owner wants a change first; ``reason`` holds their words (nothing was done).
# "unknown": the service may have done it; Swift couldn't tell (a dropped connection). Never "failed".
OutcomeStatus = Literal["done", "rejected", "denied", "failed", "revise", "unknown", "compose", "edited"]
Status = Literal["waiting_approval", "sending", "sent", "failed", "rejected"]

# Tool -> what it needs. Swift's table, never a connector's claim (ADR-005). There is no "auto":
# "reversible" is for the owner's own apps, in front of them, with the app's undo.
POLICY: dict[str, Literal["confirm", "reversible"]] = {
    "send_email": "confirm",
    "create_calendar_event": "confirm",
    "update_calendar_event": "confirm",
    "delete_calendar_event": "confirm",
    # "Open this" on a program or script: running it is not reversible.
    "desktop_open_program": "confirm",
    "fill_in_email": "reversible",
    "desktop_write": "reversible",
    "desktop_write_terminal": "confirm",  # a line typed into a terminal runs: its own card (foundation decision 6)
    "desktop_open": "reversible",
    # ADR-016 §3: a system action the owner asked for, done by the agent. Turning a radio off asks.
    "system_action": "reversible",
    "system_action_disruptive": "confirm",
    "clear_answers": "confirm",  # the tray's Clear kept answers: a permanent delete, its own card (ADR-022)
    "clear_recordings": "confirm",  # and Clear saved recordings (ANS-03)
}


@dataclass(frozen=True)
class Action:
    tool: str
    targets: tuple[Contact, ...]
    # The confirm card: what will happen, and the artifact it shows.
    title: str
    detail: str
    artifact_id: str | None
    # Recomputed just before executing; must match what was approved.
    digest: Callable[[], str]
    # Returns the service's id for what it did ("" if it gave none).
    perform: Callable[[], Awaitable[str]]
    # The action's own validation: an error message, or None.
    validate: Callable[[], str | None] = lambda: None
    # Progress for the overlay: (status, extra fields).
    on_status: Callable[[Status, dict[str, str]], Awaitable[None]] | None = None
    # False for actions with nobody on the other end (a calendar event for the owner, a write).
    targets_required: bool = True
    # How to reverse it once done: (scope, receipt) -> the reversing action (its own card).
    # None: it can't be undone (an email, once sent).
    undo: Callable[[RunScope, str], Action] | None = None
    # The journal id of the action this one reverses (set by ``undo_last``).
    undoes: str = ""
    # What kind of change it is, Swift's own name for it (a system action's intent: "timer.set").
    kind: str = ""


@dataclass
class Approved:
    """An action the owner approved and the gateway did: what "undo that" refers to."""

    action_id: str
    tool: str
    title: str
    receipt: str
    undo: Callable[[RunScope, str], Action] | None
    at: float = field(default_factory=time.monotonic)

    @property
    def undoable(self) -> bool:
        return self.undo is not None


@dataclass(frozen=True)
class Outcome:
    status: OutcomeStatus
    reason: str = ""
    receipt: str = ""


# How many approved actions are remembered for "undo that" (in memory, this Swift run only),
# and for how long after it was done "undo that" still means one.
KEEP_APPROVED = 20
# Sends that can't be called back once they go: a stop in the first seconds keeps them (X-08).
GRACE_TOOLS = frozenset({"send_email"})
SEND_GRACE_S = 5.0
# After a stop that came too late, how long the run waits for the service before calling the outcome unknown.
LATE_STOP_WAIT_S = 20.0
UNDO_WINDOW_S = 15 * 60.0


def call_digest(tool: str, args: Any) -> str:
    """A worker's tool call, exactly: the tool and every argument, as canonical JSON."""
    text = json.dumps([tool, args], sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=repr)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Bound:
    """One approval of one worker call: the call's digest when its card was made."""

    id: str
    tool: str
    digest: str


class ActionGateway:
    def __init__(self, journal: Journal | None = None, send_grace_s: float = 0.0) -> None:
        # "Ask me about everything" (asking.py): while it says yes, reversible asks too (volume excepted).
        self.ask_everything: Callable[[], bool] = lambda: False
        self.journal = journal or Journal(None)
        # How long an approved send waits for a "stop" before it goes (X-08); the app sets SEND_GRACE_S.
        self.send_grace_s = send_grace_s
        # Approved and done, newest last; an undone one is removed.
        self.approved: list[Approved] = []
        # Worker approvals already used (``allow``): an approval covers one call, once.
        self._spent: set[str] = set()

    def bind(self, tool: str, args: Any) -> Bound:
        """Bind an approval to exactly this call, before its card is shown."""
        return Bound(uuid.uuid4().hex[:12], tool, call_digest(tool, args))

    def allow(self, bound: Bound, tool: str, args: Any, *, how: str = "card") -> bool:
        """Just before a worker's approved call is handed back: True only if it is the call that was approved,
        and this approval hasn't covered another. Journalled either way; the log gets codes, never content."""
        if bound.id in self._spent:
            code = "approval_reused"
        elif tool != bound.tool or call_digest(tool, args) != bound.digest:
            code = "changed_after_approval"
        else:
            self._spent.add(bound.id)
            self.journal.write(bound.id, "ALLOWED", tool=tool, digest=bound.digest[:16], how=how)
            logger.info("worker call allowed", tool=tool, action=bound.id, how=how)
            return True
        self.journal.write(bound.id, "FAILED", tool=tool, digest=bound.digest[:16], reason=code)
        logger.warning("worker call refused", tool=tool, action=bound.id, code=code)
        return False

    def last_approved(self, within_s: float | None = None) -> Approved | None:
        """The newest action the owner approved that's still in place (done less than ``within_s`` ago)."""
        if not self.approved:
            return None
        last = self.approved[-1]
        if within_s is not None and time.monotonic() - last.at > within_s:
            return None
        return last

    async def undo_last(self, scope: RunScope, within_s: float | None = None) -> tuple[Approved | None, Outcome]:
        """Reverse the newest approved action, with its own confirm card. Denied if it can't be undone."""
        last = self.last_approved(within_s)
        if last is None:
            return None, Outcome("denied", "Swift hasn't done anything on the owner's approval recently.")
        if last.undo is None:
            return last, Outcome("denied", f"“{last.title}” can't be undone.")
        reverse = last.undo(scope, last.receipt)
        outcome = await self.execute(scope, replace(reverse, undoes=last.action_id))
        if outcome.status == "done" and last in self.approved:
            self.approved.remove(last)
        return last, outcome

    async def execute(self, scope: RunScope, action: Action) -> Outcome:
        async def status(state: Status, **extra: str) -> None:
            if action.on_status is not None:
                await action.on_status(state, extra)

        # 1. validate
        if scope.closed:
            return self._deny(action, "The run this action belonged to has ended.", "run_ended")
        if (problem := action.validate()) is not None:
            return self._deny(action, problem, "invalid")
        if action.digest() in scope.sent:
            return self._deny(action, "This exact action was already done in this run; it won't be done twice.", "already_done")
        # 2. resolve
        if action.targets_required and not action.targets:
            return self._deny(action, "There is no recipient.", "no_recipient")
        for target in action.targets:
            if target.email.lower() not in scope.resolved:
                return self._deny(
                    action, f"{target.email} isn't one of the owner's contacts. Look the person up with find_contact.",
                    "not_a_contact",
                )
        # 3. policy
        policy = POLICY.get(action.tool)
        if policy is None:
            return self._deny(action, f"No policy allows {action.tool}.", "no_policy")
        # 4. confirm
        approved_digest = action.digest()
        # "Ask me about everything" (asking.py) only ever adds a card; what's done afterwards follows ``policy``.
        if policy == "confirm" or (action.kind not in asking.EXEMPT and self.ask_everything()):
            await status("waiting_approval")
            # A card that asks only because of it says so (board 9 §6): Swift's line, never the worker's.
            because = {"because": asking.NOTE} if policy != "confirm" else {}
            decision = await scope.confirm(action.title, action.detail, action.tool, action.artifact_id, **because)
            if decision == "revise":
                logger.info("owner asked for a change", tool=action.tool)
                return Outcome("revise", scope.feedback)
            if decision == "compose" and action.tool == "send_email":
                # Not an approval: nothing is sent; the owner sends it themselves from Gmail (ADR-012 Q3).
                logger.info("owner chose the compose window", tool=action.tool)
                return Outcome("compose", "The owner chose to open it in Gmail", approved_digest)  # the version shown
            if decision == "edited" and action.tool == "send_email":
                # Not an approval: the owner edited the draft on the card; its new version needs its own card (CAMP2-02).
                logger.info("owner edited it on the card", tool=action.tool)
                return Outcome("edited", "The owner edited it on the card")
            if decision != "approve":
                await status("rejected")
                why = "The owner didn't answer in time" if decision == "no_answer" else "The owner rejected it"
                logger.info("action not approved", tool=action.tool, decision=decision)
                return Outcome("rejected", why)
            if scope.closed:  # stopped (Esc, "stop") while the card was up
                await status("rejected")
                return Outcome("denied", "The run ended before it could be done.")
        # 5. journal
        action_id = uuid.uuid4().hex[:12]
        domains = sorted({t.email.rsplit("@", 1)[-1].lower() for t in action.targets})
        extra = {"undoes": action.undoes} if action.undoes else {}
        self.journal.write(action_id, "PENDING", run=scope.run or None, tool=action.tool, digest=approved_digest[:16],
                           domains=domains, **extra)
        # 6. execute
        if action.digest() != approved_digest:
            self.journal.write(action_id, "FAILED", reason="changed_after_approval")
            await status("failed", reason="It changed after you approved it, so it wasn't done.")
            return Outcome("denied", "The content changed after the owner approved it; nothing was sent.")
        if action.tool not in GRACE_TOOLS:
            # A stop reaches the action itself: a write into an app stops between paragraphs.
            return await self._perform(scope, action, action_id, policy, approved_digest, status)
        # A stop reaches the countdown as the run's ``scope.stopped`` (the session sets it at once), or as a cancel when
        # the call runs under the run's task. The SDK's anyio cancel scope cancels again at every await: what a stop
        # must still write and show runs in a shielded scope (X-08 review).
        scope.sending = sending = Sending(action.title)  # the send a stop from now on is about (SEND-STOP-05)
        if self.send_grace_s:
            # X-08 (owner, 2026-11-10): a few seconds to say "stop" before it goes; after that it goes.
            try:
                await status("sending", reason=f"Sending in {self.send_grace_s:g} seconds. Say “stop” to keep it.")
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(scope.stopped.wait(), self.send_grace_s)
            except asyncio.CancelledError:
                with anyio.CancelScope(shield=True):
                    await self._stopped_in_time(action, action_id, status)
                raise
            if scope.stopped.is_set():  # SEND-STOP-01: the tool call runs in the SDK's own task, which no cancel reaches
                await self._stopped_in_time(action, action_id, status)
                return Outcome("rejected", "The owner stopped it before it went")
        # Too late to stop it now: a stop lets it finish, journaled and shown as it ends, then ends the run.
        work = asyncio.ensure_future(self._perform(scope, action, action_id, policy, approved_digest, status))
        sending.work = work  # a stop now waits for it (stops.worker)
        try:
            return await asyncio.shield(work)
        except asyncio.CancelledError as stop:
            if work.cancelled():
                raise
            stopped = stop  # raised again at the end: the canceller knows its own stop
        with anyio.CancelScope(shield=True):
            # Wait for it, but never for ever: a service that hangs mustn't keep the run.
            deadline = asyncio.get_running_loop().time() + LATE_STOP_WAIT_S
            while not work.done() and (left := deadline - asyncio.get_running_loop().time()) > 0:
                try:
                    await asyncio.wait({work}, timeout=left)
                except asyncio.CancelledError:
                    pass  # another plain cancel: still waiting
            if work.done():
                logger.info("stop came while sending: it finished first", tool=action.tool)
            else:
                self.journal.write(action_id, "UNKNOWN", reason="stopped_while_sending")  # DONE follows if it goes
                await status("failed", reason="It may have been sent: look in your Sent folder.")
                logger.warning("stop came while sending: no answer yet", tool=action.tool, action=action_id)
        raise stopped

    async def _perform(
        self, scope: RunScope, action: Action, action_id: str, policy: str, approved_digest: str,
        status: Callable[..., Awaitable[None]],
    ) -> Outcome:
        try:
            await status("sending")
            receipt = await action.perform()
        except ConnectorError as exc:
            if exc.code == "unknown":  # it may have been done: say so, never "failed" (audit 2026-10, A-05)
                self.journal.write(action_id, "UNKNOWN", reason=exc.code)
                await status("failed", reason=str(exc)[:200])
                logger.warning("action outcome unknown", tool=action.tool, action=action_id, reason=exc.reason)
                return Outcome("unknown", str(exc))
            return await self._failed(action, action_id, str(exc), exc.code, status, exc.reason)
        except asyncio.CancelledError:
            self.journal.write(action_id, "FAILED", reason="interrupted")
            raise
        except Exception as exc:  # noqa: BLE001 - any connector bug is a failed action, not a crash
            logger.exception("connector failed")
            return await self._failed(action, action_id, f"{type(exc).__name__}: {exc}", type(exc).__name__, status)
        # 7. verify
        if not receipt:
            return await self._failed(action, action_id, "The service didn't confirm it.", "no_receipt", status)
        # 8. journal, 9. audit
        self.journal.write(action_id, "DONE", receipt=receipt, undoable=action.undo is not None)
        if action.tool in GRACE_TOOLS and scope.sending is not None:
            scope.sending.sent_at = clock.now()
        scope.sent.add(approved_digest)
        if policy == "confirm":
            scope.done.append((action.tool, action.title))
            if not action.undoes:  # undoing an undo isn't offered
                self.approved = [*self.approved, Approved(action_id, action.tool, action.title, receipt,
                                                          action.undo)][-KEEP_APPROVED:]
        await status("sent", message_id=receipt)
        logger.info("action done", tool=action.tool, action=action_id)  # a domain can identify a person: the journal only
        return Outcome("done", receipt=receipt)

    async def _stopped_in_time(self, action: Action, action_id: str, status: Callable[..., Awaitable[None]]) -> None:
        self.journal.write(action_id, "CANCELLED", reason="stopped_in_time")
        await status("failed", reason="You stopped it in time: it wasn't sent.")
        logger.info("action stopped before it went", tool=action.tool)

    @staticmethod
    def _deny(action: Action, reason: str, code: str) -> Outcome:
        """``reason`` is for the agent, and can name an address or a draft. The log gets ``code``."""
        logger.info("action denied", tool=action.tool, code=code)
        return Outcome("denied", reason)

    async def _failed(
        self, action: Action, action_id: str, reason: str, code: str,
        status: Callable[..., Awaitable[None]], why: str = "",
    ) -> Outcome:
        """``reason`` is for the owner and the agent, and can quote the service. The journal gets ``code``;
        the log ``code`` and ``why`` (``ConnectorError.reason``, content-free)."""
        self.journal.write(action_id, "FAILED", reason=code)
        await status("failed", reason=reason[:200])
        logger.warning("action failed", tool=action.tool, action=action_id, code=code, reason=why or code)
        return Outcome("failed", reason)
