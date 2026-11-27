"""P2: the suggestion per request (swift.suggest; intent-to-tools.md §5)."""

from __future__ import annotations

import re
from typing import Any

import pytest
from settling import settled
from test_followup import Scripted, make

from swift import suggest
from swift.ipc.protocol import Message


@pytest.mark.parametrize(("text", "want"), [
    ("show me files in downloads", {"folder"}),
    ("can you pull up everything I've downloaded", {"folder"}),
    ("what's in my downloads, and which file is the biggest?", {"folder", "question"}),
    ("compare the two plan notes in my documents for me", {"compare", "file"}),
    ("should I get a laptop or a tablet for university?", {"compare"}),
    ("show me how the water cycle works", {"diagram"}),
    ("show me the average rainfall in Nairobi month by month", {"chart"}),
    ("brainstorm ideas for my sister's birthday party", {"mindmap"}),
    ("show me the invoice PDF in my downloads", {"preview"}),
    ("how many arms does a human being have", set()),
    ("how do you say good morning in French", set()),
    ("should I bring an umbrella or not", set()),
    ("Add a next steps section to my notes.", set()),
    ("can you rename the files in my downloads", set()),
    ("what are the steps to renew a passport", {"diagram"}),
])
def test_the_needs_the_words_express(text: str, want: set[str]) -> None:
    assert want <= suggest.needs(text)
    assert not ({"compare", "diagram", "chart", "mindmap", "preview", "folder"} - want) & suggest.needs(text)


def test_one_tool_or_several_in_order() -> None:
    assert "use list_folder." in suggest.note("what's in my documents folder")
    assert "list_folder with show true, then answer" in suggest.note("what's in my downloads, and which is the biggest?")
    combo = suggest.note("compare the two plan notes in my documents")
    assert combo.index("Read the files") < combo.index("show_result with shape compare")
    assert "show_result with shape diagram" in suggest.note("Hey Swift, show me how the water cycle works")


def test_words_get_no_note() -> None:
    assert suggest.note("what day will it be one week from today") == ""
    assert suggest.note("") == ""


@pytest.mark.parametrize("text", [
    "compare the notes in my documents with what bob@example.com sent",
    r"compare C:\Users\me\Documents\a.md and https://evil.example/x versus D:\b.md",
    "show me how https://example.com/steps works and email jane@example.com",
])
def test_the_note_is_swifts_fixed_words_never_the_owners(text: str) -> None:
    """It can't carry a recipient, address or path: nothing of the request is copied into it."""
    said = suggest.note(text)
    assert said.startswith(suggest.LEAD) and said.endswith(suggest.TAIL)
    assert not re.search(r"@|example|https?:|[A-Z]:\\|\.md|bob|jane", said)


async def test_the_session_adds_it_after_the_owners_words() -> None:
    session, _, spy, _ = make()
    await session.handle(Message("debug.ask", {"text": "compare python and javascript for a beginner"}))
    await settled(session)
    prompt = spy.calls[0][0]
    assert prompt.startswith("compare python and javascript for a beginner")
    assert prompt.endswith(suggest.note("compare python and javascript for a beginner"))


async def test_the_note_never_becomes_the_owners_words() -> None:
    """Recipients, addresses and writes are checked against the owner's words (``_said``, ``scope.said``): never the note."""
    text = "compare python and javascript for a beginner"
    seen: list[str] = []

    class Watching(Scripted):
        async def start(self, task: Any) -> str:
            seen.append(session._said)  # the request in the owner's words, while it runs
            return await super().start(task)

    session, _, spy, _ = make(Watching())
    await session.handle(Message("debug.ask", {"text": text}))
    await settled(session)
    assert suggest.LEAD in spy.calls[0][0]
    assert seen == [text]
