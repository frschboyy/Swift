"""Save to contacts on Swift's send card (CAMP2-03, the owner's request of 2026-12-04).

A recipient taken from the owner's own words is marked on the send card (foundation decision 5). The card offers
"Save to contacts" for it: a click on Swift's own button (a gesture). The session takes it only for its open send
card; this checks the address against the draft that card shows (``RunScope.send_card``), never anything a worker
wrote. The contact is kept in Swift's memory store as an approved card's record (``memory.py``, versioned), not in
``config.yaml``, which is the owner's file and Swift never writes it. "forget <address>" removes it.

Backend only, like ``asking.py``: workers get no tool that reaches it. Saving changes nothing about the send: not the
draft, its digest, ``RunScope.resolved`` or the card's approval.
"""

from __future__ import annotations

import re
from typing import Any

from loguru import logger

from swift.workflows.scope import RunScope
from swift.workflows.tools import EARLIER, SAID, SAVED_TEXT, saved_contacts


async def save(store: Any, scope: RunScope | None, email: str) -> bool:
    """The owner clicked Save to contacts for ``email`` on the open send card of ``scope``'s request. Saved only when
    the draft that card shows has it as a recipient from the owner's words; then the card shows it saved."""
    draft_id = scope.send_card if scope is not None else ""
    draft = scope.drafts.get(draft_id) if scope is not None else None
    email = email.strip().lower()
    if store is None or draft is None or not any(c.email == email and c.source in (SAID, EARLIER) for c in draft.to):
        logger.info("save to contacts refused", reason="no_store" if store is None else "not_on_card")
        return False
    assert scope is not None
    if email not in saved_contacts(store):
        key = "contact-" + re.sub(r"[^a-z0-9]+", "-", email).strip("-")
        store.write("memory", SAVED_TEXT.format(email), source="approved", card=draft_id, run=scope.run, key=key)
    logger.info("contact saved from the send card")  # never the address
    shown = scope.artifacts.get(draft_id)
    if shown is not None:
        to = [{**p, "saved": True} if p.get("email") == email else p for p in shown.data.get("to", [])]
        await scope.publish(draft_id, shown.kind, shown.phase, shown.title, {**shown.data, "to": to})
    return True
