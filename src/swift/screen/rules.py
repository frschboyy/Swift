"""What a screen step needs: decided here from what Windows says the target is, never from what the agent calls it.

Two answers only (CLAUDE.md's table): ``shared`` (level 2: one card may cover several) and ``own`` (level 3: its own
card). ``shared`` is a short list of things Swift knows stay on the PC and can be put right. **Everything else is
``own``**: a button whose effect Swift can't tell is treated as the higher level. Some things are refused outright.

The risky words, and asking on the real name rather than the model's, come from Mikuda (docs/describe/safety.md §7,
https://github.com/ferdousmikdad/Mikuda), under this licence:

MIT License. Copyright (c) 2026 Ferdous Mikdad. Permission is hereby granted, free of charge, to any person obtaining
a copy of this software and associated documentation files (the "Software"), to deal in the Software without
restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the
following conditions: The above copyright notice and this permission notice shall be included in all copies or
substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

from swift.desktop.base import TERMINALS, app_name, hidden_controls

Need = Literal["shared", "own"]
MAX_TEXT = 2000

_RISKY = {
    "It may delete something.": r"delete|erase|remove|trash|recycle|discard|clear|reset|format|uninstall|overwrite|replace",
    "It may send or share something.": r"send|publish|submit|post|reply|forward|share|upload|invite|call|unsubscribe|push",
    "It may give access or sign you in or out.": r"allow|approve|accept|agree|permissions?|grant|revoke|sign (?:in|out|up)|log ?(?:in|out)",
}
RISKY = {why: re.compile(rf"\b(?:{words})\b", re.I) for why, words in _RISKY.items()}
# Paying takes a gesture only (foundation decision 9), which isn't built: the trial never presses these.
PAY = re.compile(r"\b(?:pay|buy|purchase|check ?out|place (?:your |my )?order|order now|transfer|donate|subscribe|bid|bet|trade)\b", re.I)
# A field the screen's text shows is a secret, whether or not the app marks it as one.
SECRET = re.compile(r"\b(?:pass(?:word|code|phrase|key)|pin|secret|cvv|cvc|card number|security code|one.time code|otp|"
                    r"sort code|account number|national insurance|social security|ssn)\b", re.I)
CARD_FIELD = re.compile(r"\b(?:cvv|cvc|card number|security code)\b", re.I)
# A web or email address or a path: never taken from the screen on a shared card.
ADDRESS = re.compile(r"[^\s@]+@[^\s@]+\.\w+|\b(?:https?://|www\.)\S+|\b(?:[\w-]+\.)+(?:com|org|net|edu|gov|io|co|uk|ke|ai|dev|app)\b\S*"
                     r"|\b[a-z]:[\\/]\S*|\\\\\S+", re.I)
INTEGRATED = frozenset({"code.exe", "code - insiders.exe", "cursor.exe"})
EDITS = ("edit", "document")
UNKNOWN = "Swift can't tell what this does, so it may not be undoable."


@dataclass(frozen=True)
class Step:
    do: Literal["click", "type"]
    role: str
    label: str
    # Which of the window's elements with this role and label, and of how many.
    nth: int
    of: int
    text: str = ""

    def line(self) -> str:
        name = f"“{self.label}”" if self.label else f"the {self.role or 'part'} with no name"
        same = f" ({self.nth + 1} of {self.of})" if self.of > 1 else ""
        return f"Click {name}{same}" if self.do == "click" else f"Type into {name}{same}:\n{self.text}"


def app_of(exe: str, title: str) -> str:
    """The app's name. Store apps share one frame process, so their window's title names them."""
    return title if exe.lower() == "applicationframehost.exe" else app_name(exe)


def secret(element: dict[str, Any]) -> bool:
    return bool(element["secret"]) or bool(SECRET.search(element["label"]))


def key(element: dict[str, Any]) -> tuple[str, str]:
    return element["role"], element["label"]


def refuse_window(exe: str, elements: list[dict[str, Any]]) -> str | None:
    """Why Swift doesn't work in this window at all."""
    if exe.lower() in TERMINALS or exe.lower() in INTEGRATED:
        return "Swift doesn't work in terminals or code editors this way: what's typed there can run."
    if any(CARD_FIELD.search(e["label"]) for e in elements):
        return "That window asks for card details, so the owner does it themselves."
    return None


def refuse(do: str, element: dict[str, Any], text: str) -> str | None:
    """Why this step is never done, or None."""
    if secret(element):
        return "That's a password or secret field: Swift never touches those."
    if not element["enabled"]:
        return "That part of the window is greyed out."
    if do == "click":
        return "That may pay for something, so the owner presses it themselves." if PAY.search(element["label"]) else None
    if not any(word in element["role"].lower() for word in EDITS):
        return "That isn't a text field."
    # The driver can't type into a page in the background, only set a field's whole value, which would lose what's there.
    if element["web"] and (element["holds"] or (element["value"] or "").strip()):
        return "That field on the page already has text, and Swift can only fill an empty one there."
    if not text.strip() or len(text) > MAX_TEXT:
        return f"Text is 1 to {MAX_TEXT} characters."
    if hidden_controls(text):
        return "That text has characters Swift can't show on its card."
    return None


def need(exe: str, title: str, step: Step, owner_words: str) -> tuple[Need, str]:
    """What ``step`` needs, and for its own card, why."""
    if step.do == "type":
        said = owner_words.lower()
        if any(found.group().rstrip(".,;:!?)").lower() not in said for found in ADDRESS.finditer(step.text)):
            return "own", "It has an address or path you didn't say: Swift's agent took it from somewhere."
        if "\n" in step.text and "document" not in step.role.lower():
            return "own", "A new line may send it."
        return "shared", ""
    role, app = step.role.lower().replace(" ", ""), exe.lower()
    calculator = app == "calculatorapp.exe" or (app == "applicationframehost.exe" and title == "Calculator")
    if calculator and step.label in ("Clear", "Clear entry"):  # the sum on the display, not its history
        return "shared", ""
    for why, words in RISKY.items():
        if words.search(step.label):
            return "own", why
    if calculator:
        return "shared", ""
    # A folder in the side pane, or a move between folders. An item in the list may be a program: opening it runs it.
    if app == "explorer.exe" and step.label and (role == "treeitem" or step.label.split(" (")[0] in ("Back", "Forward", "Up", "Refresh")):
        return "shared", ""
    return "own", UNKNOWN
