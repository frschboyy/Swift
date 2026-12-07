"""The state Swift's tools keep for one run (ADR-010 §3.4).

Every request has its own ``RunScope`` (several can run at once, ADR-013 §5.4). The
session opens it before the provider starts and closes it when the run ends; it supplies how artifacts reach the overlay (``publish``), how the
gateway asks the owner (``confirm``) and how Swift's own steps reach the working
card (``step``, e.g. "Swift is writing in Word").

A workflow run (ADR-011 W1) also carries a ``Grant``: the Swift tools and provider
capabilities its manifest declares. The tool host refuses every other tool.
"""

from __future__ import annotations

import asyncio
import hashlib
import itertools
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from loguru import logger

from swift.connectors.base import Contact, StoredEvent
from swift.workflows.artifacts import Artifact, ArtifactStore, Kind, Phase

# "revise": the owner asked for a change on the card; their words are in ``RunScope.feedback``.
# "compose": "Open in Gmail" on a send card: not sent; the owner sends it from Gmail's compose window (ADR-012 Q3).
# "edited": the owner edited the draft on its send card (CAMP2-02): a new version, shown on a new card; nothing sent.
Decision = Literal["approve", "reject", "no_answer", "revise", "compose", "edited"]
# What a send card's "Open in Gmail" click resolves its wait with (``Session._revise``): neither a yes, a no nor words.
COMPOSE = object()
# What a send card's Done after Edit resolves its wait with, once ``tools.edit_draft`` made the new version (CAMP2-02).
EDITED = object()
# (title, detail, tool, artifact_id) -> the owner's answer on the confirm card. The gateway adds ``because=`` (Swift's
# line on why it asks) on a card it shows only because the owner said "ask me about everything" (asking.py).
Confirmer = Callable[..., Awaitable[Decision]]
Publisher = Callable[[Artifact], Awaitable[None]]
# (text, activity, app) -> a step on the working card, from Swift itself.
Stepper = Callable[[str, str, str | None], Awaitable[None]]
# (question, kind, options[, approval=True]) -> the owner's answer (``swift.dialogue.Answer``), or None: no answer
# (ADR-016 §5.1). ``approval``: a yes or a pick does something, so it is Swift's level 1 question (``intake.approves``).
Asker = Callable[..., Awaitable[Any]]
# An item for the live view (ADR-017 §7): {"kind": "text", "text", "app"}, what Swift just wrote.
Liver = Callable[[dict[str, Any]], Awaitable[None]]


@dataclass(frozen=True)
class Grant:
    """What a workflow run may use: its manifest's ``needs`` (ADR-011 §4.2)."""

    workflow: str
    tools: frozenset[str]
    capabilities: frozenset[str]


def with_system(grant: Grant | None, said: str) -> Grant | None:
    """A workflow run's grant, plus ``system_action`` when the owner's own words name a system intent the grammar
    knows (never a guess, never text a worker read; ADR-011 §4.2, R3). The tool still does only what they named."""
    from swift.workflows.system_tools import owner_intents  # here, not above: that module imports this one

    if grant is None or "system_action" in grant.tools or not owner_intents(said):
        return grant
    return replace(grant, tools=grant.tools | {"system_action"})


@dataclass(frozen=True)
class Draft:
    id: str
    to: tuple[Contact, ...]
    subject: str
    body: str
    version: int = 1
    # The owner wrote this body on the send card (CAMP2-02): a revision keeps it verbatim unless it gives a new message.
    by_owner: bool = False

    def digest(self) -> str:
        """What an approval is bound to: recipients, subject and body (threat model T3)."""
        payload = json.dumps([[c.email.lower() for c in self.to], self.subject, self.body], ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass
class Sending:
    """A send the owner approved, past its countdown (SEND-STOP-04, -05)."""

    title: str
    work: asyncio.Future[Any] | None = None
    sent_at: float | None = None


@dataclass
class RunScope:
    publish_fn: Publisher
    confirm: Confirmer
    artifacts: ArtifactStore = field(default_factory=ArtifactStore)
    # Addresses find_contact returned in this run (lower-cased) -> the contact.
    resolved: dict[str, Contact] = field(default_factory=dict)
    drafts: dict[str, Draft] = field(default_factory=dict)
    # Calendar events this run looked up or added (event id -> the event): the only ones it may
    # change or remove, besides those the journal says Swift added.
    events: dict[str, StoredEvent] = field(default_factory=dict)
    # Digests already sent: an approval is used once (T10).
    sent: set[str] = field(default_factory=set)
    ids: itertools.count[int] = field(default_factory=lambda: itertools.count(1))
    closed: bool = False
    # Set the moment the owner stops this run (any Stop, Esc, a spoken "stop"): the gateway's send countdown waits
    # on it, because a cancel of the run doesn't reach a tool call the agent SDK runs in its own task (SEND-STOP-01).
    stopped: asyncio.Event = field(default_factory=asyncio.Event, repr=False)
    # The run's latest send past its card, while it goes (the gateway's task for it) and once it has gone (clock.now()):
    # a stop waits for it, and says it went only if the stop came during it or right after (stops.worker).
    sending: Sending | None = None
    # What the owner said to change on the last confirm card answered "revise".
    feedback: str = ""
    # The digests of draft versions the owner chose to open in Gmail's compose window ("Open in Gmail" on the send
    # card, which showed that version): only these, or a request whose own words ask for Gmail, are filled in there
    # (ADR-012 Q3, amended 2026-12-04). A revision is a new digest, so the choice doesn't carry over.
    compose_chosen: set[str] = field(default_factory=set)
    # The draft on Swift's latest send card for this request (send_email): Save to contacts saves only its recipients
    # from the owner's words, and only while the session has that card open (swift/saved_contacts.py, CAMP2-03).
    send_card: str = ""
    # The request id of the send card on screen for ``send_card`` (set by the session as it shows it): an edit on the
    # card counts only for that card (``tools.edit_draft``, CAMP2-02).
    send_request: str = ""
    # None: not a workflow run, every tool is available (ADR-010 behaviour).
    grant: Grant | None = None
    step_fn: Stepper | None = None
    live_fn: Liver | None = None
    # time.monotonic() until which the owner is talking to Swift (push-to-talk held): their
    # key presses then aren't "typing in the window" (ADR-012 §6).
    talking_until: float = 0.0
    # Actions the gateway did in this run that needed the owner's approval, as (tool, title):
    # a sent email can't be taken back, so a change of mind afterwards is told so (ADR-014 §7).
    done: list[tuple[str, str]] = field(default_factory=list)
    # The owner's own words for this request (the transcript): ``system_action`` does only what they asked.
    said: str = ""
    # The owner's own answers to this run's questions (``Answer.said``): their words too, so "I meant
    # Wi-Fi" after "turn off the wafer" asks for Wi-Fi. Nothing a worker read or wrote gets in here.
    answers: list[str] = field(default_factory=list)
    # The owner's own words earlier in this conversation (the exchanges this request goes on from, as
    # Swift heard them), each with when (clock.now()): a web address they gave there may be opened if
    # it's recent (C3, 2026-11-14). Never what the agent wrote or a tool read.
    earlier: tuple[tuple[float, str], ...] = ()
    # How a tool asks the owner something mid-run (``ask_owner``, ``find_contact``); None: it can't.
    ask_fn: Asker | None = None
    # The run record of the request it works for (``runs.py``): its journal entries name it.
    run: str = ""
    # Where a tool's refusal is noted on the run's record (``note_refusal``); None: logged only.
    on_refusal: Callable[[dict[str, Any]], None] | None = None

    def refused(self, tool: str, reason: str, intents: tuple[str, ...] | list[str] = ()) -> None:
        """A tool didn't do what it was asked, and why: a reason code and intent names, never words (IA-01: a refusal
        the agent then explains in its own words left no trace, and the run ended "done")."""
        entry = {"tool": tool, "code": reason, **({"intents": list(intents)} if intents else {})}
        logger.info("tool refused", **entry)
        if self.on_refusal is not None:
            self.on_refusal(entry)

    def allows(self, tool: str) -> bool:
        # Asking the owner is never outside what a workflow may do: it does nothing by itself.
        return self.grant is None or tool in self.grant.tools or tool == "ask_owner"

    async def ask(self, question: str, kind: str, options: tuple[str, ...] = (), *, approval: bool = False,
                  quote: str = "") -> Any:
        """Ask the owner (ADR-016 §5.1): their answer, or None (away, no answer, or no way to ask). ``approval``:
        the answer does something by itself, so only what approves level 1 answers it (typing never does).
        ``quote``: the worker's text the answer acts on, shown whole on the question and marked as the worker's."""
        if self.ask_fn is None:
            return None
        extra = {**({"approval": True} if approval else {}), **({"quote": quote} if quote else {})}
        return await self.ask_fn(question, kind, options, **extra)

    def carry_from(self, before: RunScope) -> None:
        """Go on from the request before in the same thread: its contacts, drafts and events, so
        "send it" sends that draft and "actually say …" revises it (owner checks, 2026-10-27)."""
        self.resolved.update(before.resolved)
        self.drafts.update(before.drafts)
        self.events.update(before.events)
        self.sent |= before.sent
        self.ids = itertools.count(next(before.ids))  # its ids stay its own: draft-1 is still that draft

    async def step(self, text: str, activity: str = "working", app: str | None = None) -> None:
        if self.step_fn is not None:
            await self.step_fn(text, activity, app)

    async def live(self, item: dict[str, Any]) -> None:
        """For the live view only: shown in the overlay, never logged."""
        if self.live_fn is not None:
            await self.live_fn(item)

    async def publish(self, id: str, kind: Kind, phase: Phase, title: str, data: dict[str, Any]) -> Artifact:
        artifact = self.artifacts.put(id, kind, phase, title, data)
        await self.publish_fn(artifact)
        return artifact


def note_refusal(record: dict[str, Any], entry: dict[str, Any]) -> None:
    """``RunScope.on_refusal`` for a run record: its ``tool_refusals``."""
    record.setdefault("tool_refusals", []).append(entry)
