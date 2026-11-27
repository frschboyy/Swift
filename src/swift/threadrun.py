"""A follow-up on a card is part of the same run (A2, docs/explorations/a2-followup-same-run.md).

A request that continues a thread by a follow-up (``FOLLOW``) joins the thread's first run: the overlay sees one run
id for the card, Stop, the live view, the row and History; the run record links it (``root``), and the journal names
the root run. Everything that approves stays per request: the follow-up has its own scope, provider run, card
request ids and grants, so no approval, grant or digest is shared. Only the id shown and the record link are.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import replace
from weakref import WeakKeyDictionary
from typing import Any

# Only a follow-up joins: a correction, a retry and an answer to a lane's question are runs of their own.
FOLLOW = frozenset({"followup", "typed", "click"})
KEEP = 200


class Roots:
    def __init__(self, session: Any) -> None:
        self._session = session
        self._first: OrderedDict[str, tuple[Any, str]] = OrderedDict()  # thread → its first run, its record id
        self._joined: WeakKeyDictionary[Any, str] = WeakKeyDictionary()  # a joined run → the shared run id (never keeps a run alive)
        self._alias: OrderedDict[str, str] = OrderedDict()  # a joined run's provider id → the shared run id

    def join(self, run: Any, record: dict[str, Any], continuing: bool) -> str | None:
        """Called as a request starts, its thread decided. The root's record id when ``run`` joins its run."""
        thread = record["thread"]
        first = self._first.get(thread)
        if first is None or not continuing:
            self._first[thread] = (run, record["id"])
            while len(self._first) > KEEP:
                self._first.popitem(last=False)
            return None
        root, root_id = first
        s = self._session
        if record.get("source") not in FOLLOW or root.alive or not any(
            e["event"] == "worker" for e in s.runs.events(root_id)
        ):
            # Mid-run words are the mid-run grammar; and Swift's own quick answers (no worker) stay requests of
            # their own, so the same question asked again is still folded as one edge with a count (F5).
            return None
        shared = root.ui_id or root.row()["run_id"]
        if any(r.alive and sid == shared for r, sid in list(self._joined.items())):
            return None  # an earlier follow-up is still going: two alive runs under one id would make Stop ambiguous
        run.ui_id = self._joined[run] = shared
        # Its card and the root's finished row are one: the root leaves the rows (kept for "stop the … one").
        if root in s._runs and root is not s._focus:
            s._runs.remove(root)
            if root not in s._gone:
                s._gone.append(root)
        return root_id

    def shared(self, run_id: Any) -> Any:
        """The id the overlay knows ``run_id`` by: a joined run's provider id is the shared one, whichever task asks."""
        if run_id and run_id not in self._alias:
            for run, sid in list(self._joined.items()):
                if run.active is not None and run.active[1] == run_id:
                    self._alias[run_id] = sid
                    while len(self._alias) > KEEP * 4:
                        self._alias.popitem(last=False)
                    break
        return self._alias.get(run_id, run_id)

    def sending(self, send: Any) -> Any:
        async def out(msg: Any) -> None:
            if (rid := msg.data.get("run_id")) and (shared := self.shared(rid)) != rid:
                msg = replace(msg, data={**msg.data, "run_id": shared})
            await send(msg)

        return out

    def find(self, runs: Any, run_id: str) -> Any:
        """The run a shared id names: the one still going, else the latest."""
        found = [r for r in runs if r.ui_id == run_id or r.row()["run_id"] == run_id]
        return next((r for r in found if r.alive), found[-1] if found else None)
