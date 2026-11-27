"""B13: "show me files in downloads", "what's in my documents folder": Swift lists the folder itself, no worker.

Answered before routing, like ``recent.found``: the owner's own words name one of the folders Swift knows
(``LocalOpener``: Documents, Downloads, the configured folders and projects), and it is inside the read folders
(``ReadScope``, the same one the worker's reads are judged by). The card is the file tree (``files.list_tree``). It
reads only, so it needs no approval (level 0), and nothing leaves the PC.

Only the whole request, said plainly: anything more ("… about taxes", "and which is the biggest?"), and any folder
Swift doesn't know or may not read, goes on to the worker, which has the same list as its ``list_folder`` tool. So a
phrasing this misses is slower, never a dead end.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from swift import files, shapes
from swift.routing.local import LocalOpener
from swift.routing.rules import Route, route_target, strip_wake

_WHAT = r"(?:all )?(?:of )?(?:the |my )?(?:files|folders|files and folders|folders and files|items|things|stuff|everything|contents)"
_IN = r"(?: (?:that are|that's|i have|there are|are))? (?:in|inside|inside of|of|from|on)"
_ASKED = re.compile(
    rf"(?:(?:can|could|would) you |i want to see |let me see )?(?:(?:please )?(?:show|list|give)(?: me)? )?{_WHAT}{_IN} (?P<a>.+)"
    r"|(?:(?:can|could|would) you )?(?:(?:show|tell) me )?(?:what(?:'s| is| are)?|what do i have|what have i got"
    rf"|(?:what|which) (?:files|things)(?: do i have| are there| are)?){_IN} (?P<b>.+)"
    r"|(?:can you )?(?:show|list)(?: me)? (?P<c>.+? (?:folder|directory))"
)
_NAME = re.compile(r"(?:my |the |your )?(?P<name>[\w' ]{2,40}?)(?: right now| now| please)?")


def asked(text: str) -> str | None:
    """The folder named by a request to see what's in one, or None. Only a name: ``_folder`` looks it up."""
    said = " ".join(re.sub(r"[^\w\s']", " ", strip_wake(text).lower()).split())
    m = _ASKED.fullmatch(said)
    name = _NAME.fullmatch(next(g for g in m.groups() if g)) if m else None
    return name.group("name") if name else None


def _folder(opener: LocalOpener, name: str) -> str | None:
    """Where the named folder is: a folder ``LocalOpener`` knows ("download" is heard for "downloads"), or a project
    called one ("the thesis project"), since a project's bare name is too often something else."""
    for said in (name, re.sub(r"(?<!s)(?= folder$|$)", "s", name, count=1)):
        target = opener.resolve(Route("local", said, action="open", target=said))
        if target is not None and (target.kind == "folder" or (target.kind == "project" and said.endswith(("project", "repo")))):
            return target.path
    return None


def _wanted(opener: LocalOpener | None, transcript: str) -> str | None:
    """Where the folder is, when the owner asked to see what's in one Swift knows."""
    name = asked(transcript) if opener is not None else None
    return _folder(opener, name) if opener is not None and name is not None else None


def named_request(opener: LocalOpener | None, text: str) -> tuple[str, str] | None:
    """``rules.route_target``, except that "show me files in downloads" asks for a folder: beside another request it was
    taken for one named by what it's about, and answered that there is none."""
    return None if _wanted(opener, text) else route_target(text)


async def show(session: Any, transcript: str, record: dict[str, Any]) -> tuple[str, dict[str, Any] | None] | None:
    """The answer (what to say, and the tree) when the owner asked what is in a folder Swift may read; else None."""
    path = _wanted(session.opener, transcript)
    if path is None or session.opener.reads is None:
        return None
    listed = await asyncio.to_thread(files.list_tree, Path(path), session.opener.reads.verdict)
    if listed is None:
        return None
    shape, total = listed
    record.update(route="local", action="folder")
    title = Path(path).name or path
    said = f"{title} is empty."
    if shape is not None:
        folders = sum(bool(e["folder"]) for e in shape["entries"])
        count = [f"{n} {word}{'s' * (n != 1)}" for n, word in ((folders, "folder"), (len(shape["entries"]) - folders, "file")) if n]
        held = f"{title} has {' and '.join(count)}."
        said = held if len(shape["entries"]) == total else f"{title} has {total} items. These are the first {len(shape['entries'])}."
    session._local_answer(record, transcript, said, None)  # so "which is the biggest?" goes on with it
    return said, shapes.details(shape) if shape is not None else None
