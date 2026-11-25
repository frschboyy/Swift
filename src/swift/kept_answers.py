"""Answers kept on disk, so pins and History survive a restart (ADR-022; owner, 2026-11-25).

One plain JSON file, ``answers.json``, in the data folder: the answers the owner pinned, and the recent ones that
ended ``done``. For each: the owner's words as the title, the answer text (summary, details, caveat) and when.

- **Display only.** Nothing here approves, chooses a recipient, address, path, memory or trust, or becomes a learned
  example; this module imports nothing of the gateway, memory or intake. A restored answer is shown marked "From
  before Swift restarted" (``note``); a reply to it is a new request.
- **Limits.** ``keep_days`` for recent ones (0 keeps nothing, pins included), ``MAX_PINS`` pins until unpinned,
  ``MAX_RECENT`` recent, ``MAX_FILE`` bytes (the oldest unpinned go first).
- **Never in ``swift.log``:** only counts and reasons are logged.
- A corrupt or wrong-version file is set aside as ``answers.json.bad``; Swift starts with none.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from loguru import logger

VERSION = 1
MAX_PINS = 20
MAX_RECENT = 50
MAX_SUMMARY = 4000
MAX_DETAILS = 16000
MAX_FILE = 1_000_000
# What of an answer's frame is kept: its words, never who ran it, a draft or a file.
FIELDS = ("status", "summary", "details", "caveat")


def entry_of(ui_id: str, title: str, words: str, started_ms: int, data: dict[str, Any], pinned: bool) -> dict[str, Any] | None:
    """One answer as kept, or None when it isn't worth keeping (not ``done``, or no words)."""
    if data.get("status") != "done" or not str(data.get("summary") or "").strip():
        return None
    answer = {k: data[k] for k in FIELDS if data.get(k)}
    answer["summary"] = str(answer["summary"])[:MAX_SUMMARY]
    if "caveat" in answer:
        answer["caveat"] = str(answer["caveat"])[:MAX_SUMMARY]
    if len(json.dumps(answer.get("details"), default=str)) > MAX_DETAILS:
        answer.pop("details", None)  # the summary stays
    return {"id": ui_id, "title": title[:200], "words": words[:500], "started_ms": started_ms, "pinned": pinned, "answer": answer}


def prune(entries: list[dict[str, Any]], keep_days: int, now: float | None = None) -> list[dict[str, Any]]:
    """Newest first. Old unpinned ones go, then the extras past the caps, then the oldest unpinned until the file fits."""
    cutoff = ((now if now is not None else time.time()) - keep_days * 86400) * 1000
    pins = [e for e in entries if e["pinned"]][:MAX_PINS]
    recent = [e for e in entries if not e["pinned"] and e["started_ms"] >= cutoff][:MAX_RECENT]
    out = sorted(pins + recent, key=lambda e: e["started_ms"], reverse=True)
    while len(json.dumps(out, default=str)) > MAX_FILE and any(not e["pinned"] for e in out):
        out.pop(max(i for i, e in enumerate(out) if not e["pinned"]))
    return out


class KeptAnswers:
    def __init__(self, path: Path, keep_days: int = 7) -> None:
        self.path, self.keep_days = path, keep_days

    def load(self) -> list[dict[str, Any]]:
        """What the file holds that is still within its limits; an unreadable file is set aside and counts as empty."""
        if self.keep_days <= 0:
            self.clear()
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            assert raw["version"] == VERSION and isinstance(raw["answers"], list)
            ok = [e for e in raw["answers"] if isinstance(e, dict) and isinstance(e.get("id"), str)
                  and isinstance(e.get("started_ms"), int) and isinstance(e.get("answer"), dict)
                  and isinstance(e["answer"].get("summary"), str) and isinstance(e.get("title"), str)]
            for e in ok:
                e["pinned"] = e.get("pinned") is True
                e["words"] = str(e.get("words") or "")
        except FileNotFoundError:
            return []
        except (OSError, ValueError, KeyError, TypeError, AssertionError):
            logger.warning("kept answers unreadable: set aside", reason="corrupt")
            try:
                os.replace(self.path, self.path.with_suffix(".json.bad"))
            except OSError:
                pass
            return []
        out = prune(ok, self.keep_days)
        logger.info("kept answers loaded", pins=sum(e["pinned"] for e in out), recent=sum(not e["pinned"] for e in out))
        return out

    def save(self, entries: list[dict[str, Any]]) -> None:
        """Write atomically; a failed write keeps the old file and is logged without content."""
        if self.keep_days <= 0:
            return
        if not (entries := prune(entries, self.keep_days)):
            self.path.unlink(missing_ok=True)  # nothing to keep: no file
            return
        tmp = self.path.with_suffix(".json.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps({"version": VERSION, "answers": entries}, ensure_ascii=False, default=str), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as e:
            logger.warning("kept answers not written", error=type(e).__name__)

    def clear(self) -> int:
        """Delete the file ("Clear kept answers"); how many answers it held."""
        try:
            n = len(json.loads(self.path.read_text(encoding="utf-8"))["answers"])
        except (OSError, ValueError, KeyError, TypeError):
            n = 0
        for p in (self.path, self.path.with_suffix(".json.bad"), self.path.with_suffix(".json.tmp")):
            try:
                p.unlink()
            except OSError:
                pass
        logger.info("kept answers cleared", count=n)
        return n
