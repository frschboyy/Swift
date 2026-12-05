"""History and pins: finished requests, kept to be reopened (owner, 2026-11-24; it replaces Halo A1's Earlier today).

``found``: "what did you find about …" said or typed shows that earlier answer again, as this request's answer. The
answers a worker produced (``_by_worker``; owner, 2026-11-25), recent or pinned, are also kept on disk
(``kept_answers.py``, ADR-022), so they survive a restart, marked "From before Swift restarted"; Swift's own answers
never are. ``attach`` loads them, ``extras`` saves what changed.

Requests that ended with an answer, newest first, sent with the stack as ``history``, and the ones the owner pinned
as ``pins``. They never count as waiting. Open brings the request back to the front with its answer, as a click on
its edge would; it is the same run, so nothing runs again, and a reply goes on with it. ``show``: "show my history".
"""

from __future__ import annotations

import re
import uuid
from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any
from weakref import WeakKeyDictionary, WeakSet

from loguru import logger

from swift import clock
from swift.ipc.protocol import now_ms, outbound
from swift.kept_answers import DAY_MS, MAX_PINS, KeptAnswers, entry_of, prune
from swift.stack import StackItem

# Finished requests kept, with their answers, so Earlier today (and pins and History) can reopen them: in memory, and
# on disk through ``kept_answers`` (owner, 2026-11-25). The session's own "gone" list keeps only its last few.
MAX_KEPT = 50
MAX_LINES = 500  # conversations begun as replies to kept answers, remembered by their thread


class Gone(deque):  # type: ignore[type-arg]
    """``session._gone``: the last few requests that ended and aren't shown ("stop the research one" just after it
    finished), and ``kept``: the last ``MAX_KEPT`` of them, for reopening (and the last ``MAX_KEPT`` a worker answered:
    asking the time fifty times doesn't push one out)."""

    def __init__(self, maxlen: int) -> None:
        super().__init__((), maxlen)
        self.kept: deque[Any] = deque()
        # Pinned by the owner, newest first: never dropped while pinned, whatever ``kept`` lets go (owner, 2026-11-24).
        self.pins: list[Any] = []
        # The file they are kept in (None: in memory only), and the requests "Clear kept answers" deleted: not in
        # History, the pins or the file, even while one's card is still on screen.
        self.store: KeptAnswers | None = None
        self.run_cls: Any = None
        self.forgotten: WeakSet[Any] = WeakSet()
        # A request a worker answered -> that answer, its entry in the file, and the run id it had. Taken as it ended:
        # a reminder drawn on its card later is not its answer.
        self.worked: WeakKeyDictionary[Any, tuple[Any, dict[str, Any], str]] = WeakKeyDictionary()
        # Conversations that began as a reply to a kept answer: thread -> the line it is in (``fresh_thread``).
        self.lines: dict[str | None, str] = {}

    def append(self, run: Any) -> None:
        if run in self.forgotten:  # cleared while its card was in front: it leaves the front unnamed (REV-KEPT-1)
            return
        super().append(run)
        self.keep(run)

    def keep(self, run: Any) -> None:
        if run not in self.kept:
            self.kept.append(run)
        mine = _by_worker(run)
        for old in [r for r in self.kept if _by_worker(r) is mine][:-MAX_KEPT]:
            self.kept.remove(old)


def _restored(run: Any) -> bool:
    return str(run.ui_id).startswith("kept-")


def _by_worker(run: Any) -> bool:
    """Whether its answer is a worker's: the request was handed to one (``sent``), and the answer carries the worker
    Swift put there from the run that produced it. Never decided from the answer's words."""
    answer = run.answer
    return _restored(run) or (
        run.sent is not None and answer is not None and answer.type == "result" and answer.data.get("agent") is not None)


def _answered(session: Any) -> list[Any]:
    """Every request that ended with an answer and Swift still has, pinned or in front too, each once and each request
    by itself: several can share a run id (a follow-up, A2; "say that again")."""
    gone = session._gone
    return [r for r in dict.fromkeys([*gone.pins, *session._runs, session._focus, *gone.kept])
            if r is not None and r.answer is not None and not r.alive and r not in gone.forgotten]


def _ended(session: Any) -> list[Any]:
    """Requests that ended with an answer and aren't in front, newest first (each once)."""
    seen: set[int] = set()
    runs = [r for r in [*session._runs, *session._gone.kept]
            if r.answer is not None and not r.alive and r.ui_id and r.ui_id != getattr(session._focus, "ui_id", None)
            and r not in session._gone.forgotten and not (id(r) in seen or seen.add(id(r)))]
    runs.sort(key=lambda r: r.started_ms, reverse=True)
    once: set[str] = set()  # a follow-up shares its first request's run id (A2): one entry, the newest
    return [r for r in runs if not (r.ui_id in once or once.add(r.ui_id))]


def _key(run: Any) -> str:
    return str(run.ui_id or run.row()["run_id"])


def _pins(session: Any) -> list[Any]:
    return session._gone.pins


def _failed(run: Any) -> bool:
    return bool(run.answer.type == "error" or run.answer.data.get("status") == "error")


def pins(session: Any) -> list[StackItem]:
    """The ``pins`` the shelf shows: the owner's words as the title, and a one-line hint from the answer."""
    out = []
    for run in _pins(session):
        lines = str(run.answer.data.get("summary") or "").strip().splitlines()
        hint = "Failed" if _failed(run) else lines[0] if lines else ""
        out.append(StackItem(f"pinned:{_key(run)}", "pinned", run.title or run.summary or "An answer",
                             hint[:57] + "…" if len(hint) > 60 else hint, run.started_ms, run.thread))
    return out


def _restore(run_cls: Any, entry: dict[str, Any]) -> Any:
    """A run for an answer read from the file: finished, its answer marked as from before (the card's note line)."""
    rid, answer = entry["id"], dict(entry["answer"])
    when = datetime.fromtimestamp(entry["started_ms"] / 1000).strftime("%d %b, %H:%M").lstrip("0")
    note = f"From before Swift restarted · {when}" + (" · only the summary was kept" if answer.pop("cut", False) else "")
    thread = f"kept-{uuid.uuid4().hex[:8]}"  # a conversation of its own, so a reply to it goes on with no other
    run = run_cls(title=entry["title"], ui_id=rid, words=entry["words"], started_ms=entry["started_ms"], ended=clock.now(),
                  state="result", summary=answer["summary"][:200], thread=thread)
    run.answer = outbound("result", **{"details": None, **answer}, run_id=rid, agent=None, note=note, origin="asked", thread_id=thread)
    run.shown_state = outbound("state", state="result", run_id=rid, agent=None, thread_id=thread)
    return run


def attach(session: Any, store: KeptAnswers, run_cls: Any) -> None:
    """At start: the kept answers come back into History and the pins (oldest first, so the newest stay longest)."""
    gone = session._gone
    gone.store, gone.run_cls = store, run_cls
    entries = [(_restore(run_cls, e), e) for e in store.load()]
    for run, e in entries:
        gone.worked[run] = (run.answer, e, run.ui_id)
    gone.pins.extend(run for run, e in entries if e["pinned"])
    for run, _ in sorted((x for x in entries if not x[1]["pinned"]), key=lambda x: x[1]["started_ms"]):
        gone.keep(run)


def fresh_thread(session: Any, run: Any) -> str:
    """A new conversation's id. Started with a kept answer in front, it begins a line of its own; started with a card of
    such a line in front, it goes on with that one, whatever became of the words before (misheard, a tap, Swift's own
    answer, a failure)."""
    thread, gone = uuid.uuid4().hex[:12], session._gone
    if (line := _line(session, run.card_thread)) is not None:
        gone.lines[thread] = line if line in gone.lines or _exchanges(session, line) else thread
        while len(gone.lines) > MAX_LINES:
            gone.lines.pop(next(iter(gone.lines)))
    return thread


def new_topic(session: Any) -> None:
    """"New topic": the line the request is in ends too, so nothing of it is carried (``Session._handle_here``)."""
    gone, line = session._gone, _line(session, session._current().thread)
    gone.lines = {t: v for t, v in gone.lines.items() if v != line}


def _line(session: Any, thread: str | None) -> str | None:
    """Which line of conversations a thread is in, one that began as a reply to a kept answer; else None."""
    return thread if str(thread).startswith("kept-") else session._gone.lines.get(thread)


def _exchanges(session: Any, line: str) -> list[Any]:
    runs = dict.fromkeys([*session._runs, *session._gone, *session._gone.kept, session._focus])
    return [r.exchange for r in runs if r is not None and r.exchange is not None and _line(session, r.exchange.thread) == line]


def context(session: Any, record: dict[str, Any], last: Any) -> Any:
    """The exchange a request goes on from: ``last``. In a line that began as a reply to an answer from before the
    restart, only that line's own exchanges: no other conversation's, and Swift kept none with the answer itself, so
    no kept text. ``Session._thread_context`` (what is sent) and ``_remember`` (what is chained on) both ask."""
    line = _line(session, record.get("thread"))
    if line is None or (last is not None and _line(session, last.thread) == line):
        return last
    return max(_exchanges(session, line), key=lambda e: e.at, default=None)


def _note(session: Any) -> list[Any]:
    """The finished requests a worker answered that Swift still has, each answer taken as it ended (or last changed)."""
    gone, out = session._gone, []
    for run in dict.fromkeys([*gone.pins, *session._runs, session._focus, *gone.kept]):
        if run is None or run.alive or run in gone.forgotten:
            continue
        have = gone.worked.get(run)
        if _by_worker(run) and not _restored(run) and (have is None or have[0] is not run.answer):
            entry = entry_of(f"kept-{run.started_ms}-{run.ui_id}", run.title or run.summary, run.words, run.started_ms, run.answer.data)
            if entry is not None:
                gone.worked[run] = have = (run.answer, entry, run.ui_id)
        if have is not None:
            out.append(run)
    return out


def _entries(session: Any) -> list[dict[str, Any]]:
    """What the file should hold: the pins in their order (the first ``MAX_PINS`` pinned), then the rest. A follow-up
    shares its first request's run id (A2): one entry, the newest."""
    gone, runs = session._gone, _note(session)
    pins = [r for r in gone.pins if r in runs][-MAX_PINS:]
    out = [{**gone.worked[r][1], "pinned": True} for r in pins]
    once: set[str] = set()
    for run in sorted((r for r in runs if r not in pins), key=lambda r: r.started_ms, reverse=True):
        _, entry, rid = gone.worked[run]
        if rid not in once and entry["since_ms"] >= _oldest(session):
            once.add(rid)
            out.append({**entry, "pinned": False})
    return out


def _oldest(session: Any) -> float:
    """Answers from before this (ms) are too old to keep, in the file or in History; a pin never is."""
    store = session._gone.store
    return now_ms() - store.keep_days * DAY_MS if store is not None and store.keep_days > 0 else 0


def _persist(session: Any) -> None:
    """History and the file hold what they should now (an answer ended or changed, a pin moved, one got too old); the
    file is written only when that changed."""
    gone, store = session._gone, session._gone.store
    if store is None:
        return
    for run in [r for r in gone.kept if _too_old(session, r)]:
        gone.kept.remove(run)
    store.save(_entries(session))


def _too_old(session: Any, run: Any) -> bool:
    gone = session._gone
    since = gone.worked[run][1]["since_ms"] if run in gone.worked else run.started_ms
    return run not in gone.pins and since < _oldest(session)


async def tick(session: Any) -> None:
    """Every minute: what got too old leaves History and the disk while Swift keeps running, and a file that couldn't be
    read at start is tried again."""
    gone = session._gone
    if gone.store is not None:
        if gone.store.unread:
            attach(session, gone.store, gone.run_cls)
        gone.store.tidy()
        await session._send_stack()


@dataclass(frozen=True)
class Clearable:
    """What "Clear kept answers" would delete, as its card shows it: the requests that have ended, and how many of them
    (and of those, pinned) the file holds."""

    runs: tuple[Any, ...]
    count: int
    pins: int
    nothing: bool
    set_aside: bool  # an answers.json.bad Swift couldn't read, which goes too (REV-KEPT-2)


def clearable(session: Any) -> Clearable:
    store = session._gone.store
    entries = prune(_entries(session), store.keep_days) if store is not None and store.keep_days > 0 else []
    runs = tuple(_answered(session))
    return Clearable(runs, len(entries), sum(e["pinned"] for e in entries), not runs and (store is None or not store.any()),
                     store is not None and store.bad.exists())


def state(session: Any, what: Clearable) -> list[Any]:
    """What ``what`` would delete, as it is now: what the approval is bound to (a pin moved or an answer changed while
    its card was up voids it)."""
    gone = session._gone
    _note(session)
    runs = [[r.started_ms, r.title, r in gone.pins, r in gone.forgotten, gone.worked[r][1] if r in gone.worked else None] for r in what.runs]
    return [*runs, gone.store is not None and gone.store.bad.exists()]  # the set-aside file the card names, or not


def clear(session: Any, what: Clearable) -> bool:
    """"Clear kept answers", approved: the file, then History, the pins, the rows behind the card and what a follow-up
    would carry of them. Requests still running, and those that ended since ``what`` was shown, stay. False: the file
    couldn't be deleted, so nothing was forgotten. Nothing is awaited, so a stop can't come in between."""
    gone, dropped = session._gone, set(what.runs)
    gone_by = {id(r.exchange) for r in dropped if r.exchange is not None}
    _note(session)
    ids = {gone.worked[r][1]["id"] for r in dropped if r in gone.worked}
    if gone.store is not None and not gone.store.delete([e for e in _entries(session) if e["id"] not in ids]):
        return False
    gone.forgotten.update(dropped)
    for run in [r for r in gone if r in dropped]:  # "stop the ... one" never names a cleared request (REV-KEPT-1)
        gone.remove(run)
    gone.kept = deque(r for r in gone.kept if r not in dropped)
    gone.pins = [r for r in gone.pins if r not in dropped]
    for run in dropped:
        gone.worked.pop(run, None)
        if run in session._runs and run is not session._focus:  # the Clear card is in front when it runs
            session._runs.remove(run)
    for run in [*session._runs, *gone, *gone.kept]:
        if run.exchange is not None:  # it ended since: it stays, without what it went on from
            run.exchange = replace(run.exchange, earlier=())
    last = session._last_exchange  # none after "new topic": a Clear doesn't bring one back
    session._last_exchange = None if last is None or id(last) in gone_by else replace(last, earlier=())
    session.dialogue.forget()  # Swift's own last answer, which a follow-up could carry too
    logger.info("kept answers cleared by the owner", count=what.count)
    session._background(session._send_rows())
    return True


def extras(session: Any) -> dict[str, list[dict[str, Any]]]:
    """What the ``stack`` frame carries besides what waits: ``history`` and ``pins``, each only when there is one."""
    _persist(session)
    found = {"history": [i.as_message() for i in history(session)], "pins": [i.as_message() for i in pins(session)]}
    return {k: v for k, v in found.items() if v}


def history(session: Any) -> list[StackItem]:
    """History (owner, 2026-11-24; it replaces A1's Earlier today in the stack): every request that ended and can
    still be reopened, newest first, the reason its outcome. A pinned one is on the shelf instead: one place each."""
    out: list[StackItem] = []
    for run in _ended(session):
        if run in _pins(session) or _too_old(session, run):
            continue
        outcome = "failed" if _failed(run) else "stopped" if run.answer.data.get("status") == "cancelled" else "done"
        out.append(StackItem(f"recent:{run.ui_id}", "past", run.title or run.summary or "An answer", outcome,
                             run.started_ms, run.thread))
    return out


# "Show my history", "open history", "Swift, show me my history".
_HISTORY = re.compile(r"^\s*(?:(?:hey|ok|okay)\s+)?(?:swift\b[\s,.:!-]*)?(?:please\s+)?(?:show|open)(?: me)?(?: my)? history"
                      r"(?: please)?[.!?]*\s*$", re.I)


def show(session: Any, text: str) -> tuple[str, None] | None:
    """"Show my history": the History panel opens (Q5, 2026-11-24); what Swift says back, else None."""
    if not _HISTORY.match(text):
        return None
    session._background(session._raw_send(outbound("history", open=True)))
    return "Here's your history.", None


async def open_(session: Any, key: str, action: str) -> None:
    """Open: that request comes back to the front with its answer, the same run, so a reply goes on with it. Pin and
    Unpin: on or off the shelf (the card on screen pins itself this way too). Skip and End do nothing to an answer."""
    found = [r for r in dict.fromkeys([*_answered(session), *session._runs, session._focus]) if r is not None and key in (r.ui_id, _key(r))]
    # Of several with one run id: the one still running, else the newest a worker answered.
    if action == "open":
        if found:
            await session._bring(max(found, key=lambda r: (r.alive, _by_worker(r), r.started_ms)))
        return
    run = max((r for r in found if r.answer is not None and not r.alive), key=lambda r: (_by_worker(r), r.started_ms), default=None)
    if run is None or action not in ("pin", "unpin"):
        return
    pins, gone = _pins(session), session._gone
    for old in [r for r in pins if r in found]:
        pins.remove(old)
        gone.keep(old)  # off the shelf it is in History, like any other, and its days start now
        if old in gone.worked:
            answer, entry, rid = gone.worked[old]
            gone.worked[old] = (answer, {**entry, "since_ms": now_ms()}, rid)
    if action == "pin":
        gone.forgotten.discard(run)  # on screen since before a clear, and pinned by the owner now
        pins.insert(0, run)
    await session._send_stack()
    if action == "pin" and (why := _pin_ends(session, run)):
        focus = session._focus
        await session._raw_send(outbound("run.voice", run_id=str((focus and focus.ui_id) or ""), phase="hint", text=why))


def _pin_ends(session: Any, run: Any) -> str:
    """Why a pin won't survive a restart, said as it's pinned (it isn't lost in silence), else ""."""
    gone = session._gone
    if gone.store is None or gone.store.keep_days <= 0 or run not in gone.worked:
        return "Pinned until Swift restarts: only finished answers Swift researched are kept longer."
    if run not in [r for r in gone.pins if r in gone.worked][-MAX_PINS:]:
        return f"Swift keeps {MAX_PINS} pins through a restart: this one is pinned until then."
    return ""


# "What did you find about tea?", "what have you found on the trains", "what did you find out about Leeds".
_FIND = re.compile(r"^\s*(?:(?:hey|ok|okay)\s+)?(?:swift\b[\s,.:!-]*)?(?:so,?\s+)?what (?:did|have) you (?:find|found)(?: out)?"
                   r" (?:about|on|for) (?P<q>.+?)[.!?]*\s*$", re.I)
_SMALL = frozenset({"the", "a", "an", "my", "of", "for", "to", "in", "on", "and", "about", "that", "this", "it"})


def found(session: Any, text: str) -> tuple[str, dict[str, Any] | None] | None:
    """A1: "what did you find about …": the earlier answer whose request matches best, again; else what Swift has."""
    m = _FIND.match(text)
    if m is None:
        return None
    asked = m.group("q").strip()
    words = {w for w in re.findall(r"[\w']+", asked.casefold()) if w not in _SMALL and len(w) > 1}
    best, score = None, 0
    for run in sorted(_answered(session), key=lambda r: r.started_ms, reverse=True):
        if _too_old(session, run) or _FIND.match(run.words or run.title):
            continue  # asking again isn't an answer to find
        said = set(re.findall(r"[\w']+", f"{run.title} {run.words} {run.summary}".casefold()))
        hits = len(words & said)
        if hits > score:
            best, score = run, hits
    # Its own answer, not a reminder drawn on its card since.
    answer, _, rid = session._gone.worked.get(best, (best.answer, None, "")) if best is not None else (None, None, "")
    if answer is None or answer.type != "result":
        return f"I haven't kept anything about “{asked}”.", None
    said, before = str(answer.data.get("summary") or ""), rid.startswith("kept-")
    run = session._current()
    if before and not any(r is not run and r.thread == run.thread for r in [*session._runs, *session._gone.kept]):
        session._gone.lines[run.thread] = run.thread  # a reply to it is as one to the answer itself (``context``)
    return (f"From before Swift restarted: {said}" if before else said), answer.data.get("details")
