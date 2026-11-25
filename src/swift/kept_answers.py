"""Answers kept on disk, so pins and History survive a restart (ADR-022; owner, 2026-11-25).

One plain JSON file, ``answers.json``, in the data folder: the worker's answers that ended ``done``, pinned or recent
(which ones: ``recent.py``). For each: the owner's words as the title, the answer (summary, details, caveat) and when.

- **Display only.** Nothing here approves, chooses a recipient, address, path, memory or trust, or becomes a learned
  example. The file is data: every field is read through the same checks as it is written with (``entry_of``), so a
  changed file can't put a field on the card that Swift doesn't keep.
- **Limits.** ``keep_days`` for recent ones (0 keeps nothing, pins included), ``MAX_PINS`` pins until unpinned,
  ``MAX_RECENT`` recent, ``MAX_FILE`` bytes (the oldest unpinned go first; ``MAX_PINS`` pins always fit).
- **Never in ``swift.log``:** only counts, reasons and error classes are logged.
- A corrupt, wrong-version or oversized file is set aside as ``answers.json.bad`` (the last one; gone ``keep_days``
  later, or when the owner clears them); Swift starts with none. One that can't be read or set aside (another program
  has it open) is left alone and never written over: ``unread``, and the next minute tries again.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from loguru import logger

from swift import shapes

VERSION = 1
MAX_PINS = 20
MAX_RECENT = 50
MAX_SUMMARY = 4000
MAX_CAVEAT = 500
MAX_DETAILS = 16_000  # bytes, as JSON
MAX_FILE = 1_000_000  # bytes
DAY_MS = 86_400_000


def _text(value: Any, limit: int) -> str:
    """Text that can always be written as UTF-8 (a lone surrogate can't)."""
    return value.encode("utf-8", "replace").decode("utf-8")[:limit] if isinstance(value, str) else ""


def _bytes(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False).encode("utf-8"))


def _names(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A file tree's rows as names only: ``found`` (a row that can be opened) holds in the session that checked it."""
    return [{**{k: v for k, v in e.items() if k != "found"}, **({"entries": _names(e["entries"])} if e.get("entries") else {})}
            for e in entries]


def _details(value: Any) -> dict[str, Any] | None:
    """The answer's details as a card may draw them again, or None. A shape goes through the check it came in by
    (``shapes.check``). A preview isn't kept: it is a page of the owner's file."""
    if not isinstance(value, dict):
        return None
    kind, out = value.get("kind"), None
    try:
        if kind == "text" and isinstance(value.get("text"), str):
            out = {"kind": "text", "text": _text(value["text"], MAX_DETAILS + 1)}
        elif kind == "list" and isinstance(value.get("items"), list):
            out = {"kind": "list", "items": [_text(i, MAX_DETAILS) for i in value["items"] if isinstance(i, str)]}
        elif isinstance(kind, str) and kind in shapes.MODELS and kind != "preview":
            fields = {k: v for k, v in value.items() if k not in ("kind", "by", "size", "text", "root")}
            if kind == "tree":
                fields["entries"] = _names(fields["entries"])
            shape, _ = shapes.check({**fields, "shape": kind})
            out = shapes.details(shape, _text(value.get("text"), MAX_DETAILS)) if shape else None
        return out if out and _bytes(out) <= MAX_DETAILS else None
    except (TypeError, ValueError, KeyError, AttributeError, RecursionError):
        return None


def entry_of(kept_id: str, title: Any, words: Any, started_ms: int, data: dict[str, Any]) -> dict[str, Any] | None:
    """One answer as kept, or None when it isn't worth keeping (not ``done``, or no words)."""
    summary = _text(data.get("summary"), MAX_SUMMARY)
    if data.get("status") != "done" or not summary.strip():
        return None
    answer: dict[str, Any] = {"status": "done", "summary": summary}
    if (details := _details(data.get("details"))) is not None:
        answer["details"] = details
    elif data.get("details") or data.get("cut") is True:
        answer["cut"] = True  # only the summary was kept, and the card says so
    if (caveat := _text(data.get("caveat"), MAX_CAVEAT)).strip():
        answer["caveat"] = caveat
    return {"id": _text(kept_id, 100), "title": _text(title, 200), "words": _text(words, 500), "started_ms": started_ms,
            "since_ms": started_ms, "pinned": False, "answer": answer}


def _read(raw: Any, now_ms: int) -> dict[str, Any] | None:
    """An entry read back from the file, checked field by field; None when it isn't one Swift wrote."""
    if not isinstance(raw, dict) or not isinstance(raw.get("answer"), dict):
        return None
    rid, started, since = raw.get("id"), raw.get("started_ms"), raw.get("since_ms")
    if not isinstance(rid, str) or not rid.startswith("kept-") or type(started) is not int or started <= 0:
        return None
    started = min(started, now_ms)  # a time in the future would never age out
    entry = entry_of(rid, raw.get("title"), raw.get("words"), started, raw["answer"])
    if entry is not None:
        entry["pinned"] = raw.get("pinned") is True
        entry["since_ms"] = min(since, now_ms) if type(since) is int and since > started else started
    return entry


def prune(entries: list[dict[str, Any]], keep_days: int, now: float | None = None) -> list[dict[str, Any]]:
    """Pins first in the owner's order, then recent ones newest first: without the ones too old, past the caps, or
    past what fits in the file."""
    cutoff = (now if now is not None else time.time()) * 1000 - keep_days * DAY_MS
    pins = [e for e in entries if e["pinned"]][:MAX_PINS]
    recent = sorted((e for e in entries if not e["pinned"] and e["since_ms"] >= cutoff),
                    key=lambda e: e["since_ms"], reverse=True)[:MAX_RECENT]
    out: list[dict[str, Any]] = []
    size = 100  # the file's own braces
    for e in [*pins, *recent]:
        size += _bytes(e) + 2
        if size > MAX_FILE:
            break
        out.append(e)
    return out


class KeptAnswers:
    def __init__(self, path: Path, keep_days: int = 7) -> None:
        self.path, self.keep_days = path, keep_days
        self.bad, self.tmp = path.with_name(path.name + ".bad"), path.with_name(path.name + ".tmp")
        # What the last write was asked for; None: nothing yet, or it failed, so the next one is tried.
        self._asked: list[dict[str, Any]] | None = None
        self._failing = False
        # The file is there and couldn't be read or set aside: what it holds isn't known, so it isn't written over.
        self.unread = False

    def load(self) -> list[dict[str, Any]]:
        """What the file holds that is still within its limits; an unreadable file is set aside and counts as empty."""
        self.tidy()
        self.unread = False
        if self.keep_days <= 0:
            return []
        try:
            if self.path.stat().st_size > MAX_FILE:
                raise ValueError("oversized")
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if raw["version"] != VERSION or not isinstance(raw["answers"], list):
                raise ValueError("version")
        except FileNotFoundError:
            return []
        except OSError as e:
            logger.warning("kept answers not read: tried again later", error=type(e).__name__)
            self.unread = True
            return []
        except (ValueError, KeyError, TypeError, RecursionError) as e:
            logger.warning("kept answers unreadable: set aside", error=type(e).__name__)
            try:
                os.replace(self.path, self.bad)
                os.utime(self.bad)  # its days start now, not when it was last written
            except OSError as left:
                logger.warning("kept answers not set aside", error=type(left).__name__)
                self.unread = self.path.exists()
            return []
        now_ms = int(time.time() * 1000)
        ok = {e["id"]: e for e in (_read(r, now_ms) for r in raw["answers"]) if e is not None}  # an id once
        out = prune(list(ok.values()), self.keep_days)
        logger.info("kept answers loaded", pins=sum(e["pinned"] for e in out), recent=sum(not e["pinned"] for e in out))
        if out != raw["answers"]:
            self.save(out)  # what is too old, or isn't Swift's, leaves the disk too
        return out

    def save(self, entries: list[dict[str, Any]]) -> bool:
        """The file holds these now (within the limits), written atomically. False: it couldn't be written; the old
        file stays, and the next change tries again."""
        if self.keep_days <= 0 or entries == self._asked:
            return True
        if self.unread:
            return False
        self._asked = None
        kept = prune(entries, self.keep_days)
        try:
            if kept:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.tmp.open("w", encoding="utf-8") as f:
                    f.write(json.dumps({"version": VERSION, "answers": kept}, ensure_ascii=False))
                    f.flush()
                    os.fsync(f.fileno())  # or a power cut could leave an empty file where the pins were
                os.replace(self.tmp, self.path)
            else:
                self.path.unlink(missing_ok=True)  # nothing to keep: no file
        except (OSError, ValueError) as e:
            if not self._failing:  # once, not on every try
                logger.warning("kept answers not written", error=type(e).__name__)
            self._failing = True
            self.tidy()
            return False
        self._asked, self._failing = entries, False
        return True

    def tidy(self) -> None:
        """The leftovers that hold answers: a half-written file goes now, one set aside after ``keep_days``; with
        ``keep_days`` 0, the file itself."""
        for p, days in ((self.tmp, 0), (self.bad, self.keep_days), *(((self.path, 0),) if self.keep_days <= 0 else ())):
            try:
                if days == 0 or p.stat().st_mtime <= time.time() - days * 86400:
                    p.unlink(missing_ok=True)
            except OSError:
                continue

    def any(self) -> bool:
        """Whether anything is on disk, one set aside included."""
        return any(p.exists() for p in (self.path, self.bad, self.tmp))

    def delete(self, left: list[dict[str, Any]] | None = None) -> bool:
        """"Clear kept answers": the file holds only ``left`` (none: no file), and nothing set aside is left. False:
        something couldn't be deleted, and nothing is claimed."""
        self._asked, done = None, True
        for p in (self.tmp, self.bad, *(() if left and self.keep_days > 0 else (self.path,))):
            try:
                p.unlink(missing_ok=True)
            except OSError as e:
                logger.warning("kept answers not deleted", error=type(e).__name__)
                done = False
        return done and (not left or self.save(left))
