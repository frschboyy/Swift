"""Whether a card is on screen and in front: the one place that says so (RCR-01, 02, 03, 06).

CLAUDE.md: nothing approves unless the owner is present (unlocked, not away) and the thing is on screen and in
front. The backend knows what it wants in front (``_open_confirm``) and, from the overlay's ``screen``, what was
drawn (``Drawn``, the one owner of "seen"). Every door asks this before it approves: the open microphone, the
hotkey, debug text. Typed words never approve at all (``intake.approves``), and the click is asked here too, without
the drawn check: it was on the thing.
"""

from __future__ import annotations

from typing import Any

from swift import intake


def locked(session: Any) -> bool:
    """Windows says the screen is locked this instant (``Lifecycle.locked_now``; the poll's flags lag up to 2 s)."""
    return session.locked_now is not None and session.locked_now()


def present(session: Any, source: str) -> bool:
    """The facts ``intake.present`` decides on, for a yes from ``source``: every approval door passes this to
    ``intake.approves`` (RV-15)."""
    return intake.present(source, locked=locked(session), away=session._away)


def card(session: Any, request_id: str, *, said_at: float | None = None, clicked: bool = False) -> bool:
    """True when ``request_id`` is the open confirm card, drawn (when the overlay reports what it draws), not
    held for the owner being away or on a call (whether the owner is present is ``present``). ``said_at``: when the words began
    (the hotkey: when it was pressed), on the clock of ``swift.clock``: a yes that came before the card was last
    drawn was not said to it (a card that replaced another, or came back after a hold). ``clicked``: a click needs
    neither the drawn card nor the time."""
    attention = session.attention
    if request_id != session._open_confirm() or session._away:
        return False
    if clicked:
        return True
    if attention is not None and attention.require_seen:
        drawn = session._drawn
        if not drawn.is_seen(request_id) or (said_at is not None and said_at < drawn.seen_at):
            return False
    return True
