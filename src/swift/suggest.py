"""P2: a suggestion per request, naming the tools most likely to make the answer best (intent-to-tools.md §3, §5).

``needs(text)`` reads the owner's words for this request and says which of §3's needs they express: material (a
folder's contents, a file's text) and form (compare, diagram, chart, mindmap, preview). ``note(text)`` turns them
into one line for the worker's ``ContextPack``, as ``eval/toolmap``'s ``hint`` mode does: one tool, or several in
order ("read the files, then show_result with shape compare"). No need found, no note: words are a form too.

What keeps it safe (§3, IA-01):

- **Only the owner's words in this request** reach it (the session passes ``decision.text``), never a page, a
  tool's output, the thread or memory.
- **The note is Swift's fixed wording.** Nothing of the owner's words is copied into it, so it can't carry a
  recipient, a web address or a path. It names tools only.
- **Only a request to see or know something:** one that leads with a change ("add a section to my notes") gets none.
- **It suggests, never grants:** no permission, no level, no tool removed. Every tool it names still goes through
  ``_ask``, ``ReadScope`` and the gateway, as if the worker had chosen it alone. A wrong one costs an odder card.

Deterministic cues only. The embedding vote (``classifier``) isn't used: its model file isn't on the owner's PC.
"""

from __future__ import annotations

import re

from swift.routing.rules import strip_wake

_CUES = {
    "folder": r"\b(?:what(?:'s| is| are)?|anything|everything|files?|folders?|list|contents?)\b.*\b(?:in|inside|of|from)"
              r" (?:my |the )?(?:downloads|documents|desktop|pictures|music|videos|\w+ folder)\b"
              r"|\b(?:i've|i have) downloaded\b|\bwhich folders\b",
    "file": r"\b(?:notes?|files?|pdf|docx?|spreadsheet|invoice|letter|report|\w+\.\w{2,4})\b"
            r"|\b(?:in|from) my (?:downloads|documents|desktop)\b",
    "question": r"\b(?:which|how many|how much|biggest|largest|smallest|newest|oldest)\b",
    "compare": r"\b(?:compare|comparison|versus|vs\.?|pros and cons|difference between|differences between)\b"
               r"|\bor\b(?! not\b).*\b(?:should|which|better)\b|\b(?:should|which|better)\b.*\bor\b(?! not\b)",
    "diagram": r"\bhow (?:does |do |is |are )?.+ works?\b|\bthe steps\b|\bsteps (?:to|for|from|of|in)\b|\bprocess\b|\bstages\b|\bcycle\b"
               r"|\bwhat happens\b",
    "chart": r"\b(?:month|day|week|year) by (?:month|day|week|year)\b|\b(?:each|every|per|by) (?:day|week|month|year)\b"
             r"|\bover time\b|\btrends?\b|\bchart\b|\bgraph\b|\bstatistics\b",
    "mindmap": r"\bbrainstorm\w*\b|\bideas (?:for|about|to|on)\b|\bmind ?map\b",
    "preview": r"\b(?:show|open|pull up|let me see)\b.*\b(?:pdf|invoice|photo|picture|image|letter)\b",
}
_READ = {name: re.compile(cue) for name, cue in _CUES.items()}
# A request to change something is the worker's to do as asked: a form or a listing suggested for it could only mislead.
_CHANGE = re.compile(r"(?:(?:please|can you|could you|would you) )*(?:add|append|insert|write|edit|change|fix|update|"
                     r"create|delete|remove|rename|move|copy|send|email|reply|commit|push|save|set|turn|install|run|close|put)\b")
FORMS = ("preview", "compare", "diagram", "chart", "mindmap")  # one shape per answer (§2): the first found wins

LEAD = "Swift's suggestion, from the request's wording: "
TAIL = " If that doesn't fit what was asked, answer as you see best."


def needs(text: str) -> frozenset[str]:
    """The needs the owner's words express (names from ``_CUES``); empty when none: words."""
    said = " ".join(strip_wake(text).lower().replace("’", "'").split())
    if _CHANGE.match(said):
        return frozenset()
    return frozenset(name for name, cue in _READ.items() if cue.search(said))


def note(text: str) -> str:
    """Swift's line for the worker's context naming the tools for this request; "" when words fit."""
    return line(needs(text))


def line(found: frozenset[str]) -> str:
    """The note for a set of needs: Swift's fixed wording only, one tool or several in order."""
    form = next((f for f in FORMS if f in found), None)
    if form == "preview":
        plan = "find the document, Read it, then show_result with shape preview."
    elif form is not None and ("folder" in found or "file" in found):
        plan = f"find and Read the files it's about (list_folder if you need their names), then show_result with shape {form}."
    elif form is not None:
        plan = f"use show_result with shape {form}."
    elif "folder" in found and "question" in found:
        plan = "use list_folder with show true, then answer the question in one sentence."
    elif "folder" in found:
        plan = "use list_folder."
    else:
        return ""
    return f"{LEAD}for this request, {plan}{TAIL}"
