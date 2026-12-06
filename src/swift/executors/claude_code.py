"""Runs Claude Code headless through the Python Agent SDK (PLAN.md §4, §7 option B).

- **Tools.** ``allowed_tools`` (read-only by default) run without asking.
  ``confirm_tools`` exist but each call goes to ``can_use_tool``, which shows the
  overlay's confirm card and waits for Approve / Reject. No other tool exists.
- **Settings files are ignored** (``setting_sources=[]``): an "allow" rule in the
  owner's Claude settings must not bypass the overlay. ``--strict-mcp-config``
  keeps project MCP servers out; sessions are not persisted.
- **Reject or no answer** within ``confirm_timeout`` denies the call with
  ``interrupt=True``: the run stops and reports ``rejected``. With ``attention`` set, the
  countdown stops while the owner is away (ADR-014 §4, swift/attention.py).
- ``AskUserQuestion`` is denied (no way to answer it by voice yet).
- **Cancel** stops the SDK query and kills the CLI's process tree: ``claude``
  ignores CTRL_BREAK on Windows (measured), and nothing is persisted anyway.
- **Pre-warming.** Starting ``claude`` takes 5-13 s on the development laptop
  (spikes/latency/claude_startup.py) before the model is even called. With
  ``prewarm`` on, one CLI is connected ahead of time and waits; a request is sent
  to it, and a fresh one is connected after every run, so requests stay as
  independent as before. If the spare isn't usable, the run starts cold.
- **Models (ADR-007).** A run starts on the model for its demand (light: Haiku,
  standard: Sonnet, or an explicit override) and can move up mid-run, keeping
  its context: Claude calls ``request_stronger_model``, or Swift notices it
  struggling (too many steps on one model, tool calls failing). Haiku -> Sonnet
  -> Opus, never down. A Swift tool result that is ``expected`` (the owner rejected a card or
  asked for a change, nobody matched) isn't a failure. A run that uses Swift's tools (email,
  calendar, cards) is short work: Swift moves it to Opus only when its tool calls really keep
  failing, never for its number of steps.
- **Swift's tools (ADR-010).** With a ``ToolHost``, Swift's workflow tools
  (``find_contact``, ``draft_email``, ``send_email``, ``present``) join the in-process
  ``swift`` MCP server and ``allowed_tools``: Claude Code doesn't ask about them,
  because anything with a side effect goes through Swift's gateway and its confirm card.
- **Workflows (ADR-011 W1).** Swift picks the workflow and puts its playbook in the request;
  Claude Code never loads skills itself (``setting_sources=[]``). In a workflow run the tool
  host refuses Swift tools the manifest doesn't declare, and ``can_use_tool`` refuses Claude
  Code's own tools that go through it (Edit, Write, Bash) without a card. Web search and
  fetch are allowed without a card in runs whose workflow declares ``web.search`` /
  ``web.fetch``, and in ordinary requests (no workflow) when ``web`` is on: they only read.
  A workflow that doesn't declare them never gets them.
- **Several runs at once (ADR-013 phase B).** Each run has its own CLI; Swift's tools are
  called with the run's id, so the tool host uses that run's scope.
- **Changing course (ADR-014 §7).** ``redirect`` hands the owner's "actually, …" to a running
  run: an open card takes it as a change; otherwise the current turn is interrupted and the
  change goes in as the next turn of the same session, so what was read so far is kept.
"""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import os
import re
import shutil
import subprocess
import threading
import time
import warnings
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import asdict, dataclass, field, is_dataclass, replace
from pathlib import Path
from typing import Any

import psutil
from loguru import logger

from swift import asking, clock, files, previews, shapes
from swift.attention import Attention, wait_answer
from swift.executors import plan_card
from swift.executors.base import ExecEvent, ExecResult, ExecutorUnavailable, Grant, UnknownRun, WorkerTask
from swift.executors.claude_mapping import (
    COMMAND_MAX,
    FILE_CHANGE_TOOLS,
    WRITE_MAX,
    LiveMapper,
    Outcome,
    command_purpose,
    confirm_card,
    outcome_for,
    steps_for,
)
from swift.executors.providers import CLAUDE_CODE
from swift.executors.read_scope import READ_TOOLS, ReadScope, names_secret, target_path
from swift.executors.step_grant import reversible
from swift.security.gateway import ActionGateway, Bound
from swift.failures import classify, clean_detail, exception_words, failure_text
from swift.security.web_scope import DENIED_MESSAGE as NOT_GIVEN_URL_MESSAGE
from swift.security.web_scope import WebScope, result_text
from swift.workflows.tools import ToolHost, ToolSpec

_DONE = object()

# Read-only tools are pre-approved on purpose, so can_use_tool never sees them. The SDK
# warns about that when the query starts; match by message so the SDK needn't be imported.
warnings.filterwarnings("ignore", message=r"can_use_tool will not be invoked")

LEVELS = ("light", "standard", "strong")
DEFAULT_MODELS = {"light": "claude-haiku-5-5", "standard": "claude-sonnet-5-5", "strong": "claude-opus-5-5"}
OVERRIDE_LEVEL = {"haiku": "light", "sonnet": "standard", "opus": "strong"}
# Steps (assistant messages that use a tool) on one model before Swift moves the run up.
DEFAULT_TURN_LIMITS = {"light": 8, "standard": 25}
WORKFLOW_PROMPT = (
    " Swift has its own tools for the user's accounts and apps (mcp__swift__*). For email, use only them: "
    "find_contact to get an address (never type one yourself; one the user said or typed is theirs), draft_email to write it, then send_email; "
    "Swift shows the user the draft and sends only if they approve. To work in the app the user is in "
    "(write here, open this), use the desktop_* tools. For a timer, reminder, volume, music, dark mode, "
    "Wi-Fi or other PC action the user asked for, use system_action with their words. If a word looks misheard or "
    "mistyped, call system_action with what you think they meant, without asking first: Swift asks them itself. If you need a detail you can't "
    "safely guess (which file, what time, which of two people), ask with ask_owner: one short question. If a Swift "
    "tool says something wasn't done, don't try another way: say so in your answer, unless the tool says to ask "
    "the owner first. Requests are spoken, so a word may be misheard: offer your best guess as a question rather "
    "than a dead end (once; a yes to your own question isn't the user asking), and never explain Swift's internals or "
    "tell the user to rephrase."
)
# Claude Code's own tools a workflow can declare: tool -> capability (ADR-011 §7.1).
PROVIDER_TOOLS = {"WebSearch": "web.search", "WebFetch": "web.fetch"}
NOT_IN_WORKFLOW_MESSAGE = (
    "This workflow doesn't allow {tool}, so Swift refused it. Continue with the workflow's own tools."
)
NO_WEB_MESSAGE = "Web access isn't available for this request. Answer without it."
# C1 (2026-11-13, 15:02): asked how far CBD was "from my current location", the agent took the weather's
# area (placed from the PC's internet connection) for the owner's location and answered 4 km; it was 10-11.
LOCATION_PROMPT = (
    " Swift doesn't know where the user is. Never assume a starting place, and never take the weather's area "
    "for their location: it is only placed roughly from the internet connection. For a distance, a route, a "
    "travel time or anything near them, ask where they're starting from (with ask_owner if you have it, or "
    "end your turn with that one question). Give a distance or time only from a source you found, and say it "
    "is approximate; don't state one from memory as if it were measured."
)
SYSTEM_PROMPT = (
    "You are working for Swift, the user's voice assistant: the user talks to Swift, Swift handed you this "
    "request, and Swift shows your final answer to the user. Answer the request directly; don't introduce "
    "yourself or sign the answer. "
    "The user spoke this request and it was transcribed, so it may contain "
    "recognition errors: read it for what was meant. Keep the final answer short; it is shown on a small card. "
    "The user isn't expected to know what a terminal is. To find something out, use the weather tool if you have "
    "one and web search or fetch, never the shell: every shell command stops and asks the user on a card. Use the "
    "shell only when the request needs it. Give every shell command a description the user can read on that "
    "card: one plain sentence saying what it does, why the request needs it, and what will change, with no "
    "jargon (e.g. \"Creates a repository called notes on your GitHub, so it can be copied to this PC\"). "
    "Don't mention commands or tools in your answer."
    + LOCATION_PROMPT
)
COMMAND_TOOLS = ("Bash", "PowerShell")
# B2 (owner, 2026-11-13): one approval covers one coherent step, with its commands listed on the card.
STEP_PROMPT = (
    " When one step of the request needs several shell commands, first call propose_step with a plain "
    "sentence for the step (like a command's description) and its commands, each one simple command on one "
    "line (no &&, pipes or redirects; forward slashes in paths; git only in this folder, never git -C), then run them exactly as listed. The user approves the step once; a "
    "command that isn't listed, or that deletes, sends, publishes or pays, still asks on its own card."
)
# Modes §2 (decision 5): a plan for a task of several steps; commands only, and only those Swift knows can be undone.
PLAN_PROMPT = (
    " When the request takes several steps (two or more), call propose_plan once, before the first, with every step: "
    "a plain sentence for each and its commands, one simple command per line as for propose_step. Swift shows one "
    "card, covers the steps whose commands it knows can be undone, and the others ask on their own cards when they "
    "come: a delete, a send, a publish and a push always do. List a step even when you don't know its commands "
    "yet. If the plan changes, call propose_plan again."
)
PLAN_APPROVED_MESSAGE = (
    "The user approved steps {steps} of the plan. Their commands now run without another card, each once, exactly as "
    "written, in any order: {covered}. Every other step, and any command not listed, asks on its own card."
)
PLAN_NOT_A_PLAN_MESSAGE = (
    "Swift can't show that as a plan: it takes 2 to {most} steps, each with a plain sentence of its own. For one "
    "step, call propose_step."
)
PLAN_REJECTED_MESSAGE = "The user didn't approve this plan. Stop here; don't run its commands or try a workaround."
STEP_APPROVED_MESSAGE = (
    "The user approved this step. These commands now run without another card, each once, exactly as "
    "written: {covered}. Anything else asks on its own card{others}."
)
STEP_ASK_EVERYTHING_MESSAGE = (
    "The owner asked to be asked about everything, so each command gets its own card. Run them one at a time; "
    "nothing was approved."
)
STEP_NOTHING_AHEAD_MESSAGE = (
    "Swift can't approve any of these ahead: each asks on its own card when you run it. Go on one at a time."
)
STEP_REJECTED_MESSAGE = "The user didn't approve this step. Stop here; don't run its commands or try a workaround."
ESCALATE_PROMPT = (
    " If the request needs more capability than you have (multi-step changes, debugging, design or "
    "judgment calls), call request_stronger_model before attempting it, with a reason of a few words."
)

CHANGE_MESSAGE = (
    "The user didn't approve this as it is, and asked for a change instead: “{text}”. "
    "Apply the change and try again; Swift will ask the user again before it runs."
)
REDIRECT_MESSAGE = (
    "The user changed their mind while you were working: “{text}”. Go on from where you are with this "
    "change: keep what is still useful, drop what no longer fits, and don't repeat what's already done."
)
REJECTED_MESSAGE = (
    "The user rejected this action in Swift's voice overlay. Stop here; don't retry it or try a workaround."
)
LONG_COMMAND_MESSAGE = (
    "That command is too long for Swift to show the user on a card (over {n} characters), so it wasn't run. "
    "Use shorter commands, one step at a time."
)
LONG_CHANGE_MESSAGE = (
    "That change is too long for Swift to show the user on a card (over {n} characters), so it wasn't made. "
    "Make it in smaller pieces: write the first part, then add the rest with further edits. "
    "If it can't be done in pieces, say so in your answer."
)
NEVER_READ_MESSAGE = (
    "Swift never lets you read {path}: it holds sign-ins, keys or other secrets. Go on without it, "
    "and don't try another way to read it."
)
# OWN-05: the call about to run isn't the one its card showed, or its approval was used already.
CHANGED_MESSAGE = "That call changed after the user approved it, so it wasn't run. Ask again if it's still needed."
# What a step card's approval is bound to: the command as listed, whichever shell runs it.
STEP_TOOL = "command"
LIST_REFUSED_MESSAGE = (
    "Swift can list only a folder that exists in one of these, by name or absolute path: {folders}. If the one asked "
    "for isn't there, say so in words."
)
SHAPE_SHOWN_MESSAGE = (
    "Swift will show this on the card with your answer. Now give the final answer: the conclusion in one or "
    "two sentences, without repeating the data."
)
SHAPE_REFUSED_MESSAGE = "Swift can't show that shape ({problems}). Answer in words instead."
READ_DECLINED_MESSAGE = "The user didn't allow reading {path}. Go on without it; don't try another way."
NO_QUESTIONS_MESSAGE = (
    "The user can't answer questions in this mode. Make a reasonable assumption, "
    "say what you assumed in your final answer, and continue. Never assume where the user is: if the "
    "answer needs their starting place, say so in your answer instead."
)


@dataclass
class _Spare:
    """A ``claude`` CLI connected ahead of time, waiting for its one request."""

    client: Any
    pid: int | None
    # Filled in when the spare is handed a run, so can_use_tool reaches the right one.
    binding: list[tuple[_Run, str]] = field(default_factory=list)


def _refused(run: _Run, message: str) -> Any:
    """A no that is Swift's or the owner's (a card answered with a change or a no, a refused path), not the model
    struggling: it counts as ``expected`` so two in a row don't move the run to Opus (EX-02)."""
    from claude_agent_sdk import PermissionResultDeny

    run.expected += 1
    return PermissionResultDeny(message=message, interrupt=False)


def _too_long(run: _Run, tool: str, message: str) -> Any:
    """Refused for its length, not the model struggling: the run stays on its model and goes on."""
    run.too_long.append(tool)
    return _refused(run, message)


def _smaller_call_approved(run: _Run, tool: str) -> None:
    """The agent went on in pieces: what it was refused is no longer worth calling blocked."""
    same_kind = FILE_CHANGE_TOOLS if tool in FILE_CHANGE_TOOLS else {tool}
    run.worked_around += [t for t in run.too_long if t in same_kind]
    run.too_long = [t for t in run.too_long if t not in same_kind]


# A run that sends nothing for this long, while nothing waits for the owner, has stalled: it ends with
# a "took too long" card and its CLI is stopped (seams audit R-06; owner decision 1: 90 s).
STALL_S = 90.0
# How long a request waits for the warm CLI still connecting before it starts its own (X-12), and how
# long a CLI may take to connect at all.
SPARE_WAIT_S = 20.0
CONNECT_S = 60.0


class RunStalled(Exception):
    """No word from the CLI for ``STALL_S`` while it wasn't waiting for the owner."""


@dataclass
class _Run:
    queue: asyncio.Queue[Any] = field(default_factory=asyncio.Queue)
    task: asyncio.Task[None] | None = None
    result: ExecResult | None = None
    finished: asyncio.Event = field(default_factory=asyncio.Event)
    cli_pid: int | None = None
    cancelled: bool = False
    # Set when the user rejects (or doesn't answer) a confirm request.
    stopped_by: tuple[str, str] | None = None  # (decision, title)
    pending: dict[str, asyncio.Future[bool | str]] = field(default_factory=dict)
    ids: itertools.count[int] = field(default_factory=lambda: itertools.count(1))
    # Model state (ADR-007): current level, the connected client, and what happened.
    level: str = "standard"
    client: Any = None
    started: float = field(default_factory=time.monotonic)
    models: list[str] = field(default_factory=list)
    escalations: list[dict[str, Any]] = field(default_factory=list)
    steps_at_level: int = 0
    failures: int = 0
    # Swift tool results not yet seen in the stream that are ``expected``, not failures; and
    # whether the run has called Swift's tools at all.
    expected: int = 0
    # Tools refused because they were too long for a card (X-17), and those a smaller approved call
    # then replaced: only these stay out of the answer's "Blocked" note.
    too_long: list[str] = field(default_factory=list)
    worked_around: list[str] = field(default_factory=list)
    swift_tools: bool = False
    # Changes of mind waiting for the next turn (``redirect``).
    redirects: list[str] = field(default_factory=list)
    # The web addresses this run was given: the only ones it may fetch (audit 2026-10, A-03).
    web: WebScope = field(default_factory=WebScope)
    # What the live view shows: the pages found and read, notes (ADR-017 §7).
    live: LiveMapper = field(default_factory=LiveMapper)
    # Waits for the owner now (a card, one of Swift's tools such as ask_owner): the watchdog pauses.
    held: int = 0
    # When the CLI last said something, or the owner last answered (``clock.now()``).
    heard_at: float = field(default_factory=clock.now)
    # B2: the step the owner approved, holding the commands not yet run; and counts for the log, never
    # the commands themselves.
    grant: Grant = field(default_factory=Grant)
    grant_counts: dict[str, int] = field(default_factory=lambda: {"steps": 0, "covered": 0, "asked_again": 0})
    # B4: the result's shape as Swift checked it (show_result), drawn only on a Done answer.
    shape: dict[str, Any] | None = None
    preview: previews.PreparedPreview | None = None
    fallback: str = ""  # B4: why a refused shape reads as words, Swift's one grey line on the Done card
    caveat: str = ""  # A5: the worker's one line on why the answer may be wrong
    approved_reads: set[str] = field(default_factory=set)
    calls: dict[str, str] = field(default_factory=dict)  # Swift's tools called and not answered yet: id -> name
    # Modes §2: the steps of an approved plan after ``grant``, in order; ``grant`` moves on when its commands are used up.
    later: tuple[Grant, ...] = ()
    # The approvals each command of ``grant`` and ``later`` is bound to (OWN-05), one per listing; set together
    # with them (``_set_grant``).
    step_bound: dict[str, list[Bound]] = field(default_factory=dict)
    asking_at: int = 0  # ``asking.turned_on`` when the grant was set: turned on since, the grant is over (PLAN-04)


def _set_grant(run: _Run, gateway: ActionGateway, *steps: Grant) -> None:
    """The step the owner approved (or a plan's steps, in order), each listed command bound to its own one-time approval."""
    grant, later = (steps[0], steps[1:]) if steps else (Grant(), ())
    run.grant, run.later = grant, later
    run.step_bound, run.asking_at = {}, asking.turned_on
    for c in (c for g in (grant, *later) for c in g.commands):
        run.step_bound.setdefault(c, []).append(gateway.bind(STEP_TOOL, {"command": c}))


def _spend(run: _Run, command: str) -> Bound | None:
    """Take ``command`` from the current step or a later one of the plan; its binding goes with it. The plan moves on
    when the current step is used up."""
    for at, g in enumerate((run.grant, *run.later)):
        if g.covers(command, irreversible=not reversible(command)) and run.step_bound.get(command):
            left = list(g.commands)
            left.remove(command)  # each listed command once: the step ends when its list is used up
            g = replace(g, commands=tuple(left))
            steps = [run.grant, *run.later]
            steps[at] = g
            while len(steps) > 1 and not steps[0].commands:
                steps.pop(0)
            run.grant, run.later = steps[0], tuple(steps[1:])
            bound = run.step_bound[command].pop(0)
            if not run.step_bound[command]:
                del run.step_bound[command]
            return bound
    return None


@contextlib.asynccontextmanager
async def _holding(run: _Run | None) -> AsyncIterator[None]:
    """While one of Swift's tools waits for the owner, the run isn't stalled."""
    if run is None:
        yield
        return
    run.held += 1
    try:
        yield
    finally:
        run.held -= 1
        run.heard_at = clock.now()


def as_event(message: Any) -> dict[str, Any] | None:
    """An SDK message as the stream-json dict the mapping understands (None: not needed)."""
    kind = type(message).__name__
    if kind == "SystemMessage":
        return {"type": "system", **message.data, "subtype": message.subtype}
    if kind == "AssistantMessage":
        content = []
        for block in message.content:
            block_kind = type(block).__name__
            if block_kind == "ToolUseBlock":
                content.append({"type": "tool_use", "id": block.id, "name": block.name, "input": block.input})
            elif block_kind == "TextBlock":
                content.append({"type": "text", "text": block.text})
        return {"type": "assistant", "parent_tool_use_id": message.parent_tool_use_id, "message": {"content": content}}
    if kind == "UserMessage" and isinstance(message.content, list):
        # Tool results, for the live view's sources (ADR-017 §7); the steps ignore them.
        content = [
            {"type": "tool_result", "tool_use_id": block.tool_use_id, "content": result_text(getattr(block, "content", None)),
             "is_error": bool(getattr(block, "is_error", False))}
            for block in message.content if type(block).__name__ == "ToolResultBlock"
        ]
        if not content:
            return None
        structured = getattr(message, "tool_use_result", None)
        return {
            "type": "user", "parent_tool_use_id": getattr(message, "parent_tool_use_id", None),
            "message": {"content": content}, "tool_use_result": structured if isinstance(structured, dict) else None,
        }
    if kind == "ResultMessage":
        data = asdict(message) if is_dataclass(message) else dict(vars(message))
        return {"type": "result", **data}
    return None


class ClaudeCodeExecutor:
    name = "claude_code"
    provider = CLAUDE_CODE

    def __init__(
        self,
        cwd: str | None,
        allowed_tools: Sequence[str] = ("Read", "Glob", "Grep"),
        confirm_tools: Sequence[str] = ("Edit", "Write", "Bash"),
        max_budget_usd: float | None = 1.0,
        confirm_timeout_s: float = 120.0,
        claude: str | None = None,
        prewarm: bool = True,
        client_factory: Any = None,
        models: dict[str, str] | None = None,
        escalation: bool = True,
        confirm_strong: bool = False,
        turn_limits: dict[str, int] | None = None,
        tools: ToolHost | None = None,
        web: bool = False,
        read_dirs: Sequence[str] = (),
        never_read: Sequence[str] = (),
    ) -> None:
        self.cwd = cwd
        # Read, Glob and Grep without a card only in the working folder and these (Documents and
        # Downloads by default); elsewhere a card; secrets never (audit 2026-10, B-01).
        self.reads = ReadScope([d for d in (cwd, *read_dirs) if d], never_read)
        # Web search and fetch for ordinary requests ("research the history of tea"): read-only,
        # so no card; workflows still get them only by declaring them (owner checks 2026-10-28).
        self.web = web
        # Only reads and web lookups run without a card, whatever the setting lists: anything else
        # (Bash, Write, Edit…) could delete a file, and deleting always asks (ADR-019, HA-CFG-01).
        self.allowed_tools = [t for t in allowed_tools if t in READ_TOOLS or t in PROVIDER_TOOLS]
        moved = [t for t in allowed_tools if t not in self.allowed_tools]
        if moved:
            logger.warning("allowed_tools: these ask on a card instead", tools=moved)
        self.confirm_tools = list(dict.fromkeys(t for t in [*confirm_tools, *moved] if t not in self.allowed_tools))
        self.max_budget_usd = max_budget_usd
        self.confirm_timeout_s = confirm_timeout_s
        self.stall_timeout_s = STALL_S
        self._claude = claude
        self._runs: dict[str, _Run] = {}
        self._ids = itertools.count(1)
        self.prewarm = prewarm
        self._client_factory = client_factory
        self.models = DEFAULT_MODELS | (models or {})
        self.escalation = escalation
        self.confirm_strong = confirm_strong
        self.turn_limits = DEFAULT_TURN_LIMITS | (turn_limits or {})
        self.tools = tools
        # Binds and journals the approvals of the agent's own tools (OWN-05): the same one as Swift's actions.
        self.gateway = tools.gateway if tools is not None else ActionGateway()
        # "Ask me about everything" (asking.py): no step card is offered or used while it says yes.
        self.ask_everything: Callable[[], bool] = lambda: False
        # Holds confirm cards while the owner is away (set by the backend); None: plain timeout.
        self.attention: Attention | None = None
        self._spare: asyncio.Task[_Spare | None] | None = None
        self._closed = False

    def prepare(self) -> None:
        """Import the SDK in the background (about 3 s cold), then connect a spare CLI.

        Call from the event loop. Neither blocks it.
        """
        if not self.prewarm:
            threading.Thread(target=lambda: __import__("claude_agent_sdk"), name="sdk-import", daemon=True).start()
            return
        self._refill()

    async def close(self) -> None:
        """Disconnect the spare CLI (quitting Swift)."""
        self._closed = True
        spare = await self._take_spare(wait=False)
        if spare is not None:
            await self._discard(spare)

    async def release_spare(self) -> None:
        """Away for a while (ADR-014 §6): free the warm CLI. ``ensure_spare`` brings one back."""
        spare = await self._take_spare(wait=False)
        if spare is not None:
            await self._discard(spare)
            logger.info("claude spare released")

    async def ensure_spare(self) -> None:
        """Have a live warm CLI ready: start one, or replace one that exited while idle."""
        if not self.prewarm or self._closed:
            return
        task = self._spare
        if task is not None and task.done():
            spare = None if task.cancelled() or task.exception() else task.result()
            if spare is None or (spare.pid is not None and not psutil.pid_exists(spare.pid)):
                self._spare = None
                if spare is not None:
                    logger.info("spare claude exited while idle; replacing it")
        self._refill()

    # ---- the spare CLI --------------------------------------------------------

    def _refill(self) -> None:
        if self.prewarm and not self._closed and self._spare is None:
            self._spare = asyncio.create_task(self._connect_spare())

    async def _connect_spare(self) -> _Spare | None:
        """Start and connect a CLI. None if that fails: requests then start cold."""
        t0 = time.perf_counter()
        try:
            await asyncio.to_thread(__import__, "claude_agent_sdk")
            binding: list[tuple[_Run, str]] = []
            options = self._options(lambda: binding[0])
            client, pid = await self._connect(options)
            spare = _Spare(client, pid, binding)
        except ExecutorUnavailable:
            return None  # reported on the first request, as an error card
        except Exception as exc:  # noqa: BLE001 - a failed warm-up only costs speed
            logger.warning("claude warm-up failed", error=type(exc).__name__, detail=str(exc)[:200])
            return None
        logger.info("claude ready", connect_s=round(time.perf_counter() - t0, 2), pid=spare.pid)
        return spare

    async def _connect(self, options: Any) -> tuple[Any, int | None]:
        """Start a CLI and connect a client to it. Returns the client and the CLI's PID."""
        factory = self._client_factory
        if factory is None:
            from claude_agent_sdk import ClaudeSDKClient as factory
        known = _claude_children()
        client = factory(options)
        await asyncio.wait_for(client.connect(), CONNECT_S)  # never stuck connecting (R-06 class)
        return client, cli_pid(client, known)

    async def _take_spare(self, wait: bool = True) -> _Spare | None:
        """The connected spare, if there is one (waiting for one still connecting if ``wait``)."""
        task, self._spare = self._spare, None
        if task is None:
            return None
        if not task.done() and not wait:
            task.cancel()
            with contextlib.suppress(BaseException):
                await task
            return None
        try:
            # Still connecting: wait a little, then start cold rather than wait for ever (X-12).
            spare = await asyncio.wait_for(task, SPARE_WAIT_S)
        except (asyncio.CancelledError, Exception):  # noqa: BLE001
            current = asyncio.current_task()
            if current is not None and current.cancelling():
                raise  # the request itself was stopped (Esc): don't start it cold (HA-FAKE-03)
            if not task.done():
                logger.warning("warm claude took too long to connect; starting cold")
            return None
        if spare is not None and spare.pid is not None and not psutil.pid_exists(spare.pid):
            logger.warning("spare claude exited while idle; starting cold")
            return None
        return spare

    async def _discard(self, spare: _Spare) -> None:
        with contextlib.suppress(Exception):
            await asyncio.wait_for(spare.client.disconnect(), 5)
        if spare.pid is not None and psutil.pid_exists(spare.pid):
            with contextlib.suppress(Exception):
                await _kill_tree(spare.pid)

    # ---- setup checks --------------------------------------------------------

    def _resolve_claude(self) -> str:
        path = self._claude or shutil.which("claude")
        if not path:
            raise ExecutorUnavailable(
                "Claude Code isn't installed, or isn't on PATH.",
                "Install Claude Code and run `claude` once in a terminal to sign in, then restart Swift.",
            )
        return path

    def _check_cwd(self) -> str:
        if not self.cwd:
            raise ExecutorUnavailable(
                "No working folder is set for Claude Code.",
                "Add a folder you trust to executor.working_dirs in config.yaml, then restart Swift.",
            )
        if not Path(self.cwd).is_dir():
            raise ExecutorUnavailable(
                f"The working folder doesn't exist: {self.cwd}",
                "Fix executor.working_dirs in config.yaml, then restart Swift.",
            )
        return self.cwd

    def options(self, run: _Run, run_id: str) -> Any:
        return self._options(lambda: (run, run_id))

    def _options(self, current: Callable[[], tuple[_Run, str]]) -> Any:
        from claude_agent_sdk import ClaudeAgentOptions

        async def can_use_tool(name: str, args: dict[str, Any], context: Any) -> Any:
            run, run_id = current()
            return await self._ask(run, run_id, name, args)

        from claude_agent_sdk import create_sdk_mcp_server, tool

        sdk_tools: list[Any] = []
        system_prompt = SYSTEM_PROMPT
        if self.escalation:

            @tool(
                "request_stronger_model",
                "Continue this request on a more capable model. reason: a few words, e.g. 'multi-file refactor'.",
                {"reason": str},
            )
            async def request_stronger_model(args: dict[str, Any]) -> dict[str, Any]:
                run, run_id = current()
                text = await self._escalate(run, run_id, str(args.get("reason", "")).strip(), by="model")
                return {"content": [{"type": "text", "text": text}]}

            sdk_tools.append(request_stronger_model)
            system_prompt += ESCALATE_PROMPT
        if any(t in self.confirm_tools for t in COMMAND_TOOLS):

            @tool(
                "propose_step",
                "Ask the user once for one step of the request and the shell commands it needs. step: one plain "
                "sentence; commands: the exact commands, one simple command each.",
                {"type": "object", "properties": {"step": {"type": "string"},
                                                  "commands": {"type": "array", "items": {"type": "string"}}},
                 "required": ["step", "commands"]},
            )
            async def propose_step(args: dict[str, Any]) -> dict[str, Any]:
                run, run_id = current()
                text = await self._propose_step(run, run_id, args)
                return {"content": [{"type": "text", "text": text}]}

            sdk_tools.append(propose_step)
            system_prompt += STEP_PROMPT

            @tool(
                "propose_plan",
                "Ask the user once for a task of several steps. steps: a list of {step: one plain sentence, "
                "commands: the exact shell commands, one simple command each; empty if not known yet}.",
                {"type": "object", "properties": {"steps": {"type": "array", "items": {
                    "type": "object", "properties": {"step": {"type": "string"}, "commands": {"type": "array", "items": {"type": "string"}}},
                    "required": ["step"]}}}, "required": ["steps"]},
            )
            async def propose_plan(args: dict[str, Any]) -> dict[str, Any]:
                run, run_id = current()
                text = await self._propose_plan(run, run_id, args)
                return {"content": [{"type": "text", "text": text}]}

            sdk_tools.append(propose_plan)
            system_prompt += PLAN_PROMPT

        @tool("show_result", shapes.DESCRIPTION, shapes.SCHEMA)
        async def show_result(args: dict[str, Any]) -> dict[str, Any]:
            run, _run_id = current()
            return {"content": [{"type": "text", "text": await _show_result(run, args, self.reads, self.cwd)}]}

        sdk_tools.append(show_result)

        @tool("list_folder", shapes.LIST_FOLDER_DESCRIPTION, shapes.LIST_FOLDER_SCHEMA)
        async def list_folder(args: dict[str, Any]) -> dict[str, Any]:
            run, _run_id = current()
            return {"content": [{"type": "text", "text": await _list_folder(run, args, self.reads)}]}

        sdk_tools.append(list_folder)

        @tool("add_caveat", shapes.CAVEAT_DESCRIPTION, shapes.CAVEAT_SCHEMA)
        async def add_caveat(args: dict[str, Any]) -> dict[str, Any]:
            run, _run_id = current()
            said = shapes.caveat(args)
            run.caveat = said or ""
            return {"content": [{"type": "text", "text": "Noted under your answer." if said else "Not shown: one short plain sentence."}]}

        sdk_tools.append(add_caveat)
        if self.tools is not None:
            sdk_tools += [self._sdk_tool(tool, spec, current) for spec in self.tools.tools.values()]
            system_prompt += WORKFLOW_PROMPT
        mcp_servers = {"swift": create_sdk_mcp_server("swift", tools=sdk_tools)} if sdk_tools else {}
        extra_tools = [f"mcp__swift__{t.name}" for t in sdk_tools]
        # Present in every CLI (it is connected before the request is known), allowed per run in _ask.
        web_tools = [t for t in PROVIDER_TOOLS if t not in self.allowed_tools] if self.tools is not None or self.web else []

        return ClaudeAgentOptions(
            cwd=self._check_cwd(),
            cli_path=self._resolve_claude(),
            tools=[*self.allowed_tools, *self.confirm_tools, *web_tools, *extra_tools],
            # Reads (per path) and web lookups (per address, per workflow) are decided in _ask, so only
            # Swift's own tools are pre-approved; the gateway or _ask puts those on a card (HA-CFG-01).
            allowed_tools=[*(t for t in self.allowed_tools if t not in READ_TOOLS and t not in PROVIDER_TOOLS), *extra_tools],
            permission_mode="default",
            can_use_tool=can_use_tool,
            setting_sources=[],
            strict_mcp_config=True,
            mcp_servers=mcp_servers,
            system_prompt=system_prompt,
            max_budget_usd=self.max_budget_usd,
            extra_args={"no-session-persistence": None},
        )

    def _sdk_tool(self, tool: Any, spec: ToolSpec, current: Callable[[], tuple[_Run, str]] | None = None) -> Any:
        """One of Swift's tools for the in-process MCP server; the host runs it in this run's scope."""
        host = self.tools
        assert host is not None

        async def call(args: dict[str, Any]) -> dict[str, Any]:
            run, run_id = current() if current is not None else (None, None)
            async with _holding(run):  # its card or question waits for the owner: not a stall
                result = await host.call(spec.name, args, run=run_id)
            if run is not None:
                run.swift_tools = True
                run.expected += not result.ok and result.expected
            return result.as_mcp()

        return tool(spec.name, spec.description, spec.schema)(call)

    # ---- Executor interface ---------------------------------------------------

    async def start(self, task: WorkerTask) -> str:
        if task.privacy != "cloud":
            raise ExecutorUnavailable(
                "This request has to stay on this PC, and Claude Code runs in the cloud.",
                "Nothing was sent. Swift has no local worker for it yet.",
            )
        run_id = f"cc-{next(self._ids)}"
        request, budget = task.prompt, task.budget
        level = OVERRIDE_LEVEL.get(budget.override or "") or (budget.demand if budget.demand in LEVELS else "standard")
        run = _Run(level=level)
        _set_grant(run, self.gateway, *task.grant)
        run.web.note_request(request)
        options = self.options(run, run_id)  # raises ExecutorUnavailable before anything starts
        spare = await self._take_spare()
        if spare is not None:
            spare.binding.append((run, run_id))
        self._runs[run_id] = run
        run.task = asyncio.create_task(self._pump(run, request, options, spare))
        logger.info("claude started", run_id=run_id, cwd=self.cwd, warm=spare is not None, model=self.models[level])
        return run_id

    async def events(self, run_id: str) -> AsyncIterator[ExecEvent]:
        run = self._get(run_id)
        while True:
            item = await run.queue.get()
            if item is _DONE:
                return
            yield item

    async def cancel(self, run_id: str) -> None:
        run = self._get(run_id)
        if run.finished.is_set():
            return
        if run.result is not None:  # answered and closing: wait for the close, don't cancel it (EX-04)
            await run.finished.wait()
            return
        run.cancelled = True
        for future in run.pending.values():
            if not future.done():
                future.set_result(False)
        if run.cli_pid is not None:
            await _kill_tree(run.cli_pid)
        if run.task is not None:
            run.task.cancel()
        await run.finished.wait()

    async def result(self, run_id: str) -> ExecResult:
        run = self._get(run_id)
        await run.finished.wait()
        assert run.result is not None
        return run.result

    async def reply(self, request_id: str, approve: bool) -> None:
        run_id = request_id.split(":", 1)[0]
        run = self._runs.get(run_id)
        future = run.pending.get(request_id) if run else None
        if future is not None and not future.done():
            future.set_result(approve)

    async def change(self, request_id: str, text: str) -> bool:
        """The owner asked for a change on a confirm card: Claude Code revises and asks again."""
        run = self._runs.get(request_id.split(":", 1)[0])
        future = run.pending.get(request_id) if run else None
        if future is None or future.done():
            return False
        assert run is not None
        run.web.note_request(text)  # the owner's words
        future.set_result(text)
        return True

    async def redirect(self, run_id: str, text: str) -> bool:
        """The owner changed their mind mid-run ("actually, make it about the deadline"). True if taken."""
        run = self._runs.get(run_id)
        if run is None or run.finished.is_set() or run.cancelled or run.result is not None:
            return False  # answered and closing: the pump won't read a change now (EX-01); the session restarts with it
        run.web.note_request(text)
        _set_grant(run, self.gateway, Grant())  # the owner changed their mind: the step they approved may no longer be the plan
        waiting = [f for f in run.pending.values() if not f.done()]
        if waiting:  # a card is open: the change answers it, and the turn goes on
            waiting[-1].set_result(text)
            return True
        run.redirects.append(text)
        interrupt = getattr(run.client, "interrupt", None)
        if interrupt is not None:
            with contextlib.suppress(Exception):
                await interrupt()  # the turn ends; _pump sends the change as the next one
        return True

    def _get(self, run_id: str) -> _Run:
        try:
            return self._runs[run_id]
        except KeyError:
            raise UnknownRun(run_id) from None

    # ---- permission bridge ----------------------------------------------------

    async def _ask(self, run: _Run, run_id: str, name: str, args: dict[str, Any]) -> Any:
        from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

        if name == "AskUserQuestion":
            return _refused(run, NO_QUESTIONS_MESSAGE)
        if name in READ_TOOLS:
            return await self._ask_read(run, run_id, name, args)
        host = self.tools
        if name in PROVIDER_TOOLS:
            in_workflow = host is not None and host.in_workflow_for(run_id)
            if (host is not None and host.permits(PROVIDER_TOOLS[name], run_id)) or (self.web and not in_workflow):
                if name == "WebFetch" and not run.web.allows(str(args.get("url", ""))):
                    # An address the model put together could carry what it read to someone else.
                    logger.info("web fetch refused: address not given", run_id=run_id)
                    return _refused(run, NOT_GIVEN_URL_MESSAGE)
                return PermissionResultAllow(updated_input=args)
            return _refused(run, NO_WEB_MESSAGE)
        if host is not None and host.in_workflow_for(run_id):
            # The workflow's manifest lists what it may do; nothing else, not even with a card.
            return _refused(run, NOT_IN_WORKFLOW_MESSAGE.format(tool=name))
        if name in ("Bash", "PowerShell") and len(str(args.get("command", "")).strip()) > COMMAND_MAX:
            # Too long to show whole on a card: the owner would approve what they can't read.
            return _too_long(run, name, LONG_COMMAND_MESSAGE.format(n=COMMAND_MAX))
        if name in ("Bash", "PowerShell") and (place := self.reads.in_command(str(args.get("command", "")), self.cwd)):
            # No card: an approval must not be able to read what Read is always refused (owner check 213).
            logger.info("read refused: never-read path", run_id=run_id, tool=name)
            return _refused(run, NEVER_READ_MESSAGE.format(path=place))
        if run.step_bound and (self.ask_everything() or run.asking_at != asking.turned_on):
            _set_grant(run, self.gateway)  # PLAN-04: turned on since the approval, even for a moment: it never covers again
        if name in COMMAND_TOOLS and (run.grant.commands or run.later) and not self.ask_everything():
            command = str(args.get("command", ""))
            # Swift's classification, never the agent's: a delete, a send or anything unknown asks (B2, ADR-019).
            if (bound := _spend(run, command)) is not None:
                shown = {"command": command}  # all the step card showed: no other argument rides on it
                if not self.gateway.allow(bound, STEP_TOOL, shown, how="step"):
                    return _refused(run, CHANGED_MESSAGE)
                run.grant_counts["covered"] += 1
                return PermissionResultAllow(updated_input=shown)
            run.grant_counts["asked_again"] += 1
        bound = self.gateway.bind(name, args)  # the call the card is made from, as it is now
        title, detail = confirm_card(name, args, cwd=self.cwd)
        if name in FILE_CHANGE_TOOLS and len(detail) > WRITE_MAX:
            return _too_long(run, name, LONG_CHANGE_MESSAGE.format(n=WRITE_MAX))
        decision = await self._decide(run, run_id, title, detail, name, command_purpose(name, args))
        if decision == "approve":
            if not self.gateway.allow(bound, name, args):  # recomputed from what is handed back to run
                return _refused(run, CHANGED_MESSAGE)
            _smaller_call_approved(run, name)
            return PermissionResultAllow(updated_input=args)
        if isinstance(decision, tuple):  # ("change", the owner's words): declined, but the run goes on
            return _refused(run, CHANGE_MESSAGE.format(text=decision[1]))
        if run.stopped_by is None and not run.cancelled:
            run.stopped_by = (decision, title)
        return PermissionResultDeny(message=REJECTED_MESSAGE, interrupt=True)  # ends the run: kept raw

    async def _ask_read(self, run: _Run, run_id: str, name: str, args: dict[str, Any]) -> Any:
        """Read, Glob, Grep: by where they look. A no is just a no: the run goes on without it."""
        from claude_agent_sdk import PermissionResultAllow

        path = target_path(name, args, self.cwd)
        verdict = self.reads.verdict(path)
        if name == "Grep" and names_secret(str(args.get("glob") or "")):
            verdict = "never"  # a search aimed at secret-named files, in a folder Swift may read
        if verdict == "read":
            return PermissionResultAllow(updated_input=args)
        if verdict == "never":
            logger.info("read refused: never-read path", run_id=run_id, tool=name)
            return _refused(run, NEVER_READ_MESSAGE.format(path=path))
        shown = Path(path).name or path
        title = f"Read {shown}" if name == "Read" else f"Look through {shown}"
        bound = self.gateway.bind(name, args)
        decision = await self._decide(run, run_id, title, f"Outside your read folders: {path}", name)
        if decision == "approve":
            if not self.gateway.allow(bound, name, args):
                return _refused(run, CHANGED_MESSAGE)
            if name == "Read":
                run.approved_reads.add(self.reads.key(path))
            return PermissionResultAllow(updated_input=args)
        return _refused(run, READ_DECLINED_MESSAGE.format(path=path))

    async def _propose_step(self, run: _Run, run_id: str, args: dict[str, Any]) -> str:
        """B2: one card for a step's commands. Only those Swift classes as reversible go on it and into the
        grant; the rest ask on their own cards. A no stops the run, as a rejected command card does."""
        if self.tools is not None and self.tools.in_workflow_for(run_id):
            return NOT_IN_WORKFLOW_MESSAGE.format(tool="propose_step")
        _set_grant(run, self.gateway)  # PLAN-01: a new proposal ends the earlier approval; only a yes to it grants again
        if self.ask_everything():  # the owner asked to be asked about everything: no card covers several commands
            return STEP_ASK_EVERYTHING_MESSAGE
        said = command_purpose("Bash", {"description": args.get("step")})
        listed = args.get("commands")
        commands = list(dict.fromkeys(c for c in listed if isinstance(c, str))) if isinstance(listed, list) else []
        ahead = [c for c in commands if reversible(c) and len(c) <= COMMAND_MAX and not self.reads.in_command(c, self.cwd)]
        while ahead and not plan_card.fit(ahead):  # PLAN-05: keep the first commands that fit; the rest ask on their own cards
            ahead.pop()
        if not said or not ahead:
            return STEP_NOTHING_AHEAD_MESSAGE
        n = len(ahead)
        title = f"Run {n} command{'s' if n != 1 else ''} on your PC"
        decision = await self._decide(run, run_id, title, "\n".join(ahead), "Bash", said, step=True)
        if decision == "approve":
            _set_grant(run, self.gateway, Grant(said, tuple(ahead)))  # replaces the last step's: a grant lasts one step
            run.grant_counts["steps"] += 1
            others = len(commands) - n
            return STEP_APPROVED_MESSAGE.format(
                covered="; ".join(ahead), others=f", including {others} of the ones you listed" if others else "")
        if isinstance(decision, tuple):
            return CHANGE_MESSAGE.format(text=decision[1])
        if run.stopped_by is None and not run.cancelled:
            run.stopped_by = (decision, title)
        interrupt = getattr(run.client, "interrupt", None)
        if interrupt is not None:
            with contextlib.suppress(Exception):
                await interrupt()
        return STEP_REJECTED_MESSAGE

    async def _propose_plan(self, run: _Run, run_id: str, args: dict[str, Any]) -> str:
        """Modes §2: one card for a task's steps. Swift covers a step only when every command on it is reversible
        (``plan_card``); the others ask on their own cards. A changed plan is a new card, and a yes replaces any grant."""
        if self.tools is not None and self.tools.in_workflow_for(run_id):
            return NOT_IN_WORKFLOW_MESSAGE.format(tool="propose_plan")
        _set_grant(run, self.gateway)  # PLAN-01: a new proposal ends the earlier approval, card or not; only a yes grants
        if self.ask_everything():  # no plan covers anything while the owner wants to be asked about everything
            return STEP_ASK_EVERYTHING_MESSAGE
        built = plan_card.build(args.get("steps"), lambda c: len(c) <= COMMAND_MAX and not self.reads.in_command(c, self.cwd), reversible)
        if built is None:
            return PLAN_NOT_A_PLAN_MESSAGE.format(most=plan_card.MAX_STEPS)
        rows, grants = built
        if not grants:
            return STEP_NOTHING_AHEAD_MESSAGE
        title = f"A plan in {len(rows)} steps"
        covered = [c for g in grants for c in g.commands]
        decision = await self._decide(run, run_id, title, "\n".join(covered), "Bash", step=True, plan=rows)
        if decision == "approve":
            _set_grant(run, self.gateway, *grants)  # replaces the last step's or plan's
            run.grant_counts["steps"] += len(grants)
            nums = [str(i + 1) for i, r in enumerate(rows) if r["covered"]]
            return PLAN_APPROVED_MESSAGE.format(steps=", ".join(nums), covered="; ".join(covered))
        if isinstance(decision, tuple):
            return CHANGE_MESSAGE.format(text=decision[1])
        if run.stopped_by is None and not run.cancelled:
            run.stopped_by = (decision, title)
        interrupt = getattr(run.client, "interrupt", None)
        if interrupt is not None:
            with contextlib.suppress(Exception):
                await interrupt()
        return PLAN_REJECTED_MESSAGE

    async def _confirm(self, run: _Run, run_id: str, title: str, detail: str, tool: str) -> bool:
        return await self._decide(run, run_id, title, detail, tool) == "approve"

    async def _decide(
        self, run: _Run, run_id: str, title: str, detail: str, tool: str, purpose: str = "", step: bool = False,
        plan: list[dict[str, Any]] | None = None,
    ) -> Any:
        """Show a confirm card and wait: "approve", "reject", "no_answer", or ("change", the owner's words)."""
        request_id = f"{run_id}:{next(run.ids)}"
        future: asyncio.Future[bool | str] = asyncio.get_running_loop().create_future()
        run.pending[request_id] = future
        # ADR-019 §8.1: Swift's own fact on a command card, where it runs (this run's folder, never the agent's words).
        facts = {"runs_in": self.cwd} if tool in COMMAND_TOOLS and self.cwd else None
        if plan:  # Modes §2: Swift's own rows (covered or asks), never the agent's words about what is covered
            facts = {**(facts or {}), "plan": plan}
        run.queue.put_nowait(ExecEvent(
            "confirm", title, request_id=request_id, detail=detail, tool=tool, purpose=purpose, step=step, data=facts))
        run.held += 1  # the owner's turn: the watchdog waits (R-06)
        try:
            answer = await wait_answer(self.attention, request_id, future, self.confirm_timeout_s)
            if isinstance(answer, str):
                _set_grant(run, self.gateway)  # asking for something else on any card ends the plan, as a redirect does
                return ("change", answer)
            return "approve" if answer else "reject"
        except TimeoutError:
            return "no_answer"
        finally:
            run.pending.pop(request_id, None)
            run.held -= 1
            run.heard_at = clock.now()  # the stall counts from the answer, not from before the card

    # ---- escalation (ADR-007 §6) -----------------------------------------------

    async def _escalate(self, run: _Run, run_id: str, reason: str, by: str) -> str:
        """Move the run one model up. Returns what to tell Claude."""
        if not self.escalation or run.cancelled:
            return "Stay on the current model and do your best."
        index = LEVELS.index(run.level)
        if index + 1 >= len(LEVELS):
            return "You're already on the most capable model. Continue."
        target = LEVELS[index + 1]
        model = self.models[target]
        label = _model_label(model)
        if target == "strong" and self.confirm_strong:
            if not await self._confirm(run, run_id, f"Switch to {label}", reason or "Claude asked for a stronger model.", "SwitchModel"):
                return "The user declined a stronger model. Continue on this one and do your best."
        if run.client is None:
            return "Stay on the current model and do your best."
        await run.client.set_model(model)
        run.level = target
        run.steps_at_level = run.failures = 0
        run.models.append(model)
        run.escalations.append(
            {"to": model, "by": by, "reason": reason[:200], "t_ms": int((time.monotonic() - run.started) * 1000)}
        )
        shown = reason if len(reason) <= 60 else reason[:59].rsplit(" ", 1)[0] + "…"
        text = f"Switching to {label}" + (f": {shown}" if shown else "")
        run.queue.put_nowait(ExecEvent("step", text, activity="switching"))
        logger.info("claude escalated", run_id=run_id, to=model, by=by)
        return f"Switched to {label}. Continue the request."

    async def _watch(self, run: _Run, message: Any) -> None:
        """Swift's own escalation signals: many steps on one model, or tool calls failing twice in a row."""
        kind = type(message).__name__
        if kind == "AssistantMessage":
            used = [b for b in message.content if type(b).__name__ == "ToolUseBlock"]
            run.steps_at_level += bool(used)
            run.calls.update({b.id: b.name for b in used if getattr(b, "name", "").startswith("mcp__swift__")})
        elif kind == "UserMessage" and isinstance(message.content, list):
            for block in message.content:
                if type(block).__name__ != "ToolResultBlock":
                    continue
                said = result_text(getattr(block, "content", None))
                run.web.note(said)  # addresses it may fetch next
                tool = run.calls.pop(getattr(block, "tool_use_id", None), None)
                if tool and block.is_error and _SCHEMA_REFUSED.search(said):  # Swift's own code never saw the call
                    logger.info("swift tool call refused by its schema", tool=tool)  # its text holds the call's words
                if block.is_error and run.expected:
                    run.expected -= 1  # the owner decided, or nobody matched: not the model struggling
                else:
                    run.failures = run.failures + 1 if block.is_error else 0
        limit = self.turn_limits.get(run.level)
        if run.swift_tools and run.level == "standard":
            limit = None  # a card revised a few times is many steps, not a hard request
        run_id = next((rid for rid, r in self._runs.items() if r is run), "?")
        if limit is not None and run.steps_at_level > limit:
            await self._escalate(run, run_id, f"more than {limit} steps on {_model_label(self.models[run.level])}", by="swift")
        elif run.failures >= 2 and run.level != "strong":
            await self._escalate(run, run_id, "tool calls kept failing", by="swift")

    # ---- the run --------------------------------------------------------------

    async def _pump(self, run: _Run, request: str, options: Any, spare: _Spare | None = None) -> None:
        outcome: Outcome | None = None
        try:
            if spare is not None:
                run.client, run.cli_pid = spare.client, spare.pid
            else:
                run.client, run.cli_pid = await self._connect(options)
            model = self.models[run.level]
            retried = False
            try:
                await run.client.set_model(model)
                run.models.append(model)
            except Exception as exc:  # noqa: BLE001 - only the model check is retried
                if not model_unconfirmed(exc):
                    raise
                retried = True
                await self._default_model(run, model)
            while True:
                heard = False  # the retry below is for the first model check only, never once the turn is running (EX-03)
                try:
                    await asyncio.wait_for(run.client.query(request), CONNECT_S)
                    async for message in self._watched(run, run.client.receive_response()):
                        heard = True
                        await self._watch(run, message)
                        event = as_event(message)
                        if event is None:
                            continue
                        for step in steps_for(event):
                            run.queue.put_nowait(
                                ExecEvent("step", step.text, activity=step.activity, subagent=step.subagent)  # type: ignore[arg-type]
                            )
                        for item in run.live.feed(event):
                            run.queue.put_nowait(ExecEvent("live", item["kind"], data=item))
                        outcome = outcome_for(event, run.worked_around) or outcome
                except Exception as exc:  # noqa: BLE001 - only the model check is retried
                    if retried or heard or not model_unconfirmed(exc):
                        raise
                    retried = True
                    await self._default_model(run, run.models[-1] if run.models else model)
                    continue
                if not run.redirects or run.cancelled or run.stopped_by is not None:
                    break
                # The owner changed their mind: the same session, a new turn (ADR-014 §7).
                request = REDIRECT_MESSAGE.format(text="; ".join(run.redirects))
                run.redirects.clear()
                outcome = None
            run.result = self._final(run, outcome, None)
        except asyncio.CancelledError:
            run.result = ExecResult("cancelled", "Cancelled.")
        except Exception as exc:  # noqa: BLE001 - any SDK/CLI failure ends the run with a card
            logger.warning("claude run failed", error=type(exc).__name__)  # its text: the card and the local log
            run.result = self._final(run, outcome, exc)
        finally:
            try:
                if run.client is not None:
                    with contextlib.suppress(Exception):
                        await asyncio.wait_for(run.client.disconnect(), 5)
                if run.cli_pid is not None and psutil.pid_exists(run.cli_pid):
                    with contextlib.suppress(Exception):
                        await _kill_tree(run.cli_pid)
            finally:  # a cancel landing in the close above must still finish the run (EX-04)
                run.finished.set()
                run.queue.put_nowait(_DONE)
                # One CLI per request: connect the next one now, while the owner reads the result.
                self._refill()

    async def _watched(self, run: _Run, stream: Any) -> AsyncIterator[Any]:
        """``stream``'s messages, ending the run if the CLI goes silent for ``stall_timeout_s`` while
        nothing waits for the owner (a card, a question): seams audit R-06, decision 1."""
        it = stream.__aiter__()
        run.heard_at = clock.now()
        while True:
            nxt = asyncio.ensure_future(it.__anext__())
            try:
                while True:
                    left = run.heard_at + self.stall_timeout_s - clock.now()
                    done, _ = await asyncio.wait({nxt}, timeout=max(0.05, min(left, 1.0)))
                    if done:
                        break
                    if run.held > 0 or run.cancelled:
                        run.heard_at = clock.now()  # the owner's turn: not the CLI being silent
                    elif clock.now() - run.heard_at >= self.stall_timeout_s:
                        logger.warning("claude run stalled", stall_s=self.stall_timeout_s, steps=run.steps_at_level)
                        raise RunStalled(f"timed out: no word for {self.stall_timeout_s:.0f} s")
            finally:
                if not nxt.done():
                    nxt.cancel()
                    with contextlib.suppress(BaseException):
                        await nxt
            try:
                message = nxt.result()
            except StopAsyncIteration:
                return
            run.heard_at = clock.now()
            yield message

    @staticmethod
    async def _default_model(run: _Run, model: str) -> None:
        """The CLI couldn't confirm Swift's model with the API (owner checks, 2026-10-27): once more
        with the CLI's own default model before the run fails. The model ids stay as configured."""
        logger.warning("claude couldn't confirm its model; trying its default once", model=model)
        run.queue.put_nowait(ExecEvent("step", "Trying again with the default model", activity="switching"))
        await run.client.set_model(None)
        run.models.append("default")

    @staticmethod
    def _final(run: _Run, outcome: Outcome | None, error: Exception | None) -> ExecResult:
        meta = dict(outcome.meta) if outcome else {}
        if error is not None:  # for the local log, even with no card. A stopped run's result isn't read (X-13)
            meta["error_detail"] = failure_text(error)
        if run.models:
            meta |= {"start_model": run.models[0], "models": list(run.models)}
        if run.escalations:
            meta["escalations"] = list(run.escalations)
        if any(getattr(run, "grant_counts", {}).values()):  # tests stand a bare namespace in for a run
            meta["step_grant"] = dict(run.grant_counts)  # B2: counts only, never the commands
        if run.cancelled:
            return ExecResult("cancelled", "Cancelled.", meta=meta)
        if run.stopped_by is not None:
            decision, title = run.stopped_by
            why = "No answer in time" if decision == "no_answer" else "Rejected"
            return ExecResult("rejected", f"{why}: {title}. Swift stopped there.", meta=meta | {"stopped_by": decision})
        if outcome is not None:
            said = getattr(run, "caveat", "") if outcome.status == "done" else ""  # A5: Done answers only
            if outcome.status == "done" and getattr(run, "shape", None) is not None:  # B4: shapes on Done answers only (§7.6)
                return ExecResult(
                    "done", outcome.summary, shapes.details(run.shape, _words(outcome.details), getattr(run, "preview", None)), meta,
                    caveat=said,
                )
            status = "done" if outcome.status == "done" else "error"
            if status == "done" and getattr(run, "fallback", ""):
                meta["fallback"] = run.fallback  # B4: the session puts it on the card as Swift's note
            return ExecResult(status, outcome.summary, outcome.details, meta, outcome.failure, caveat=said)
        lines = exception_words(error).splitlines() if error else []  # often none: TimeoutError() has no words
        detail = f" ({lines[0][:160]})" if lines else ""
        summary = f"Stopped without an answer{detail}."
        # The exception's type often names the cause (CLIConnectionError, TimeoutError).
        raw = f"{type(error).__name__}: {exception_words(error)}" if error else summary  # classify and detail mask it
        hints = {"fallback_hint": CLAUDE_CODE.error_hint, "signin_hint": CLAUDE_CODE.signin_hint}
        failure = classify(raw, CLAUDE_CODE.name, **hints)
        if failure.code == "executor_failed":  # no known cause: the CLI went away
            failure = replace(classify(summary, CLAUDE_CODE.name, **hints), detail=clean_detail(raw))
        return ExecResult("error", summary, meta=meta, failure=failure)


async def _show_result(run: _Run, args: Any, reads: ReadScope, cwd: str | None) -> str:
    """B4, the show_result tool: the worker's proposed shape, checked by Swift (swift/shapes.py); a preview only of a
    file this run may read. Refused, the answer stays words, and an earlier shape is dropped."""
    run.shape = None
    run.preview = None
    shape, problems = shapes.check(args)
    run.fallback = "" if shape is not None else shapes.fallback(args)
    if shape is None:
        logger.info("result shape refused", problems=problems)  # field roles and error kinds, no content
        return SHAPE_REFUSED_MESSAGE.format(problems=", ".join(problems))
    if shape["shape"] == "tree":  # B13: its root only once Swift has found it in the read folders, on disk
        shape = files.verify_tree(shape, reads.verdict)
    if shape["shape"] != "preview":
        return _accepted_shape(run, shape)
    path = target_path("Read", {"file_path": shape["path"]}, cwd)
    if not reads.permits_preview(path, run.approved_reads):
        logger.info("document preview refused", reason="outside_read_scope")
        return "Swift can preview only a file this run is allowed to read. Answer in words instead."
    try:
        preview = await previews.prepare(reads.key(path))
    except previews.PreviewError as exc:
        logger.info("document preview unavailable", reason=exc.reason)
        return "Swift couldn't prepare that document preview. Answer in words instead."
    return _accepted_shape(run, shape, preview)


async def _list_folder(run: _Run, args: Any, reads: ReadScope) -> str:
    """B13, the list_folder tool: Swift lists a read folder itself (files.list_tree) and, when the worker says the
    list is the answer (``show``), shows it as the file tree; else the worker only gets the names, for another step.
    Only the read folders: anywhere else is refused, and a shell command or Glob there asks on its card as before."""
    said = args.get("folder") if isinstance(args, dict) else None
    folder = files.named_folder(said, reads.read_dirs) if isinstance(said, str) else None
    listed = await asyncio.to_thread(files.list_tree, folder, reads.verdict) if folder is not None else None
    if listed is None:
        logger.info("folder listing refused")  # no path in the log
        return LIST_REFUSED_MESSAGE.format(folders=", ".join(Path(d).name for d in reads.read_dirs))
    shape, total = listed
    if shape is None:
        return "That folder is empty."
    rows = "; ".join(f"{e['name']} ({e['meta'] if 'meta' in e else 'folder'})" for e in shape["entries"])
    held = f"It holds {total} items: {rows}"
    if args.get("show") is not True:
        return held
    run.fallback = ""
    run.preview = None
    return f"{_accepted_shape(run, shape)} {held}"


def _accepted_shape(
    run: _Run, shape: dict[str, Any], preview: previews.PreparedPreview | None = None
) -> str:
    run.shape = shape
    run.preview = preview
    logger.info("result shape", shape=shape["shape"], held=shapes.extent(shape)[0])
    return SHAPE_SHOWN_MESSAGE


def _words(details: dict[str, Any] | None) -> str:
    """The answer's words after its summary (split_answer's details), to keep under a shape."""
    if not details:
        return ""
    return details["text"] if details.get("kind") == "text" else "\n".join(f"- {i}" for i in details.get("items", []))


_SCHEMA_REFUSED = re.compile(r"validation ?error", re.I)  # the SDK's and the CLI's words for it
_MODEL_UNCONFIRMED = re.compile(r"couldn.?t confirm model|could not confirm model", re.I)


def model_unconfirmed(error: BaseException) -> bool:
    """The CLI's "Couldn't confirm model "…" with the API": its models out of reach, not a bad request."""
    return bool(_MODEL_UNCONFIRMED.search(exception_words(error)))


def _model_label(model: str) -> str:
    """"claude-sonnet-5-5" -> "Sonnet"."""
    for name in ("Opus", "Sonnet", "Haiku", "Fable"):
        if name.lower() in model:
            return name
    return model


def cli_pid(client: Any, known: set[int]) -> int | None:
    """The PID of the CLI this client started: the SDK's own process handle. Only when the SDK doesn't
    say, the one new ``claude`` child since ``known``, and only if there is exactly one: with two CLIs
    starting at once a guess could name the other run's, and ending this run would kill that one
    (owner's log, 2026-10-28 01:52:23; audit 2026-10, A-07)."""
    pid = getattr(getattr(getattr(client, "_transport", None), "_process", None), "pid", None)
    if isinstance(pid, int):
        return pid
    new = _claude_children() - known
    return next(iter(new)) if len(new) == 1 else None


def _claude_children() -> set[int]:
    """PIDs of `claude` processes started by this process (the SDK spawns the CLI)."""
    try:
        return {p.pid for p in psutil.Process().children(recursive=True) if p.name().lower().startswith("claude")}
    except psutil.Error:
        return set()


async def _kill_tree(pid: int) -> None:
    if os.name == "nt":
        killer = await asyncio.create_subprocess_exec(
            "taskkill", "/T", "/F", "/PID", str(pid),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        await killer.wait()
    else:  # pragma: no cover - Swift targets Windows
        with contextlib.suppress(psutil.Error):
            psutil.Process(pid).kill()
