"""Done after Edit on Swift's send card, as the session takes it (CAMP2-02).

The overlay sends ``draft.edit`` (request id, subject, body). It counts only for an open Swift card of a request
(``pending``, ``owner_of``); ``tools.edit_draft`` then takes it only for that request's send card and makes the
draft's next version, and the card ends as edited (``revise(request_id, EDITED)``), never an answer. Anything else is
refused out loud: outbound ``draft.edit_refused`` with the reason code, so the overlay keeps the owner's text and says
why instead of dropping it (PR #6 review 2). Like ``saved_contacts.py``: no worker tool reaches it.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from swift.ipc.protocol import Message, outbound
from swift.workflows.scope import EDITED
from swift.workflows.tools import edit_draft


async def take(data: Mapping[str, Any], owner_of: Callable[[str], Any], pending: Mapping[str, Any],
               revise: Callable[[str, object], Awaitable[None]], send: Callable[[Message], Awaitable[None]]) -> None:
    request_id = data["request_id"]
    run = owner_of(request_id) if request_id in pending else None
    done = await edit_draft(run.scope, request_id, data["subject"], data["body"]) if run is not None else "not_on_card"
    if isinstance(done, str):
        await send(outbound("draft.edit_refused", request_id=request_id, reason=done))
    else:
        await revise(request_id, EDITED)
