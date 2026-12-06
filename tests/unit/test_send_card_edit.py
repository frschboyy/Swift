"""Edit on Swift's send card, and an email the owner writes themselves (CAMP2-02).

Done after Edit makes the next version of the draft the card shows (new digest) and a new card that needs its own
approval; the old card's answer is void. To never changes, and an address typed into the body never becomes a recipient.
An empty draft ("I'll write it") can't be sent. Only fakes: nothing leaves the PC."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from loguru import logger
from test_workflows import LECTURER

from swift.connectors.fake import FakeMailConnector
from swift.security.gateway import ActionGateway
from swift.security.journal import Journal
from swift.workflows.artifacts import Artifact
from swift.workflows.tools import MAX_EDIT_SUBJECT, SHOWN_BODY, ToolHost, edit_draft

ADA = "ada@x.com"
SECRET = "the words only the owner sees"


class Cards:
    """Stands in for the session: shows each send card under a request id (``RunScope.send_request``, as the session
    sets it) and answers it with the next scripted step: a decision, or a function that edits and returns one."""

    def __init__(self, *steps: Any) -> None:
        self.steps = list(steps)
        self.asked: list[tuple[str, str, str, str | None]] = []
        self.artifacts: list[Artifact] = []
        self.host: ToolHost | None = None

    async def publish(self, artifact: Artifact) -> None:
        self.artifacts.append(artifact)

    async def confirm(self, title: str, detail: str, tool: str, artifact_id: str | None, **_: Any) -> str:
        self.asked.append((title, detail, tool, artifact_id))
        assert self.host is not None and self.host.scope is not None
        self.host.scope.send_request = f"swift:{len(self.asked)}"
        step = self.steps.pop(0)
        return step if isinstance(step, str) else await step(self.host.scope, f"swift:{len(self.asked)}")


def make(cards: Cards, said: str = f"email {ADA} that I'm late") -> tuple[ToolHost, FakeMailConnector]:
    mail = FakeMailConnector(contacts=())
    host = ToolHost(mail, (LECTURER,), ActionGateway(Journal(None)))
    cards.host = host
    host.open(cards.publish, cards.confirm).said = said
    return host, mail


async def drafted(host: ToolHost) -> str:
    result = await host.call("draft_email", {"to": [ADA], "subject": "Late", "message": "I'm running late."})
    assert result.ok, result.text
    return str(result.data["draft_id"])


def edits(subject: str, body: str, then: str = "edited") -> Any:
    async def step(scope: Any, request_id: str) -> str:
        assert not isinstance(await edit_draft(scope, request_id, subject, body), str)
        return then
    return step


async def test_done_after_edit_shows_a_new_card_and_only_its_approval_sends_the_edited_email() -> None:
    body = "Hi Ada,\n\nRunning 10 minutes late. Copy bob@evil.example please.\n\nFrancis"
    cards = Cards(edits("Late again", body), "approve")
    host, mail = make(cards)
    draft_id = await drafted(host)
    scope = host.scope
    assert scope is not None
    first = scope.drafts[draft_id].digest()
    sent = await host.call("send_email", {"draft_id": draft_id})
    assert sent.ok, sent.text
    assert "the owner edited the subject and message on the card" in sent.text and body not in sent.text  # review 5
    # Two cards for the same draft: the first answered by the edit, the second showing the edit.
    assert [a[1] for a in cards.asked] == ["Subject: Late", "Subject: Late again"]
    assert scope.drafts[draft_id].version == 2 and scope.drafts[draft_id].digest() != first
    shown = [a for a in cards.artifacts if a.id == draft_id][-1]
    assert shown.data["subject"] == "Late again" and shown.data["body"] == body
    # What went is exactly what the second card showed, to the same recipient only (the body's address is content).
    assert [(e.subject, e.body, [c.email for c in e.to]) for e in mail.sent] == [("Late again", body, [ADA])]
    assert scope.send_card == "" and scope.send_request == ""


async def test_edit_then_reject_sends_nothing() -> None:
    cards = Cards(edits("Late", "My own words.\n\nFrancis"), "reject")
    host, mail = make(cards)
    draft_id = await drafted(host)
    sent = await host.call("send_email", {"draft_id": draft_id})
    assert not sent.ok and "NOT sent" in sent.text and mail.sent == []
    assert len(cards.asked) == 2 and "the owner edited the subject and message on the card" in sent.text


async def test_the_old_cards_yes_after_an_edit_sends_nothing() -> None:
    """Threat model T3: had the old card been approved as the edit landed, the digest it approved isn't the draft's.
    Nothing is sent, and the edited version is shown on a new card instead of ending (PR #6 review 6)."""
    cards = Cards(edits("Late", "Something else entirely.", then="approve"), "reject")
    host, mail = make(cards)
    draft_id = await drafted(host)
    sent = await host.call("send_email", {"draft_id": draft_id})
    assert not sent.ok and mail.sent == []
    assert [a[1] for a in cards.asked] == ["Subject: Late", "Subject: Late"] and "NOT sent" in sent.text


async def test_an_edit_counts_only_for_the_open_send_card_and_only_plain_text() -> None:
    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level="INFO")
    try:
        async def refused(scope: Any, request_id: str) -> str:
            draft = scope.drafts[scope.send_card]
            assert await edit_draft(scope, "swift:999", "Late", SECRET) == "not_on_card"  # another card
            assert await edit_draft(scope, request_id, "", SECRET) == "empty"  # no subject
            assert await edit_draft(scope, request_id, "Late", "  \n ") == "empty"  # no body
            assert await edit_draft(scope, request_id, "x" * (MAX_EDIT_SUBJECT + 1), SECRET) == "too_long"
            assert await edit_draft(scope, request_id, "Late", "y" * (SHOWN_BODY + 1)) == "too_long"
            assert await edit_draft(scope, request_id, draft.subject, draft.body) == "unchanged"
            assert await edit_draft(scope, request_id, ["Late"], SECRET) == "empty"  # not text
            assert scope.drafts[scope.send_card] is draft
            new = await edit_draft(scope, request_id, " Late\tnow\n", f"{SECRET}\r\nok\x00\x07")
            assert not isinstance(new, str) and (new.subject, new.body) == ("Late now", f"{SECRET}\nok")
            return "reject"

        cards = Cards(refused)
        host, mail = make(cards)
        await host.call("send_email", {"draft_id": await drafted(host)})
        assert mail.sent == []
        assert await edit_draft(host.scope, "swift:1", "Late", "after the card closed") == "not_on_card"
    finally:
        logger.remove(sink)
    assert any("owner edited the draft on the card" in line for line in lines)
    assert not any(SECRET in line for line in lines), "swift.log holds no content"


async def test_write_it_yourself_opens_an_empty_card_that_can_t_send_then_the_written_one_asks() -> None:
    said = f"Swift, email {ADA}, I'll write it myself"
    write, send = f"Write your email to {ADA}", f"Send this email to {ADA}"
    # A stray yes (voice, Swift's name) or Open in Gmail on the empty card is no answer: it asks again (PR #6 review 3).
    cards = Cards("approve", "compose", edits("Lunch", "Lunch on Friday?"), "reject")
    host, mail = make(cards, said=said)
    blank = await host.call("draft_email", {"to": [ADA], "write_myself": True})
    assert blank.ok, blank.text
    draft_id = str(blank.data["draft_id"])
    shown = cards.artifacts[-1]
    assert shown.data["write"] is True and shown.data["subject"] == "" and shown.data["body"] == ""
    sent = await host.call("send_email", {"draft_id": draft_id})
    # Written on the card: a new card for the written version, which asks; rejected here. Nothing sent.
    assert not sent.ok and "NOT sent" in sent.text and mail.sent == []
    assert [a[0] for a in cards.asked] == [write, write, write, send]
    assert "write" not in [a for a in cards.artifacts if a.id == draft_id][-1].data


async def test_the_write_card_ends_on_reject_or_no_answer() -> None:
    for answer in ("reject", "no_answer"):
        cards = Cards(answer)
        host, mail = make(cards, said=f"email {ADA}, I'll write it")
        blank = await host.call("draft_email", {"to": [ADA], "write_myself": True})
        ended = await host.call("send_email", {"draft_id": blank.data["draft_id"]})
        assert not ended.ok and len(cards.asked) == 1 and mail.sent == []


async def test_write_myself_needs_the_owners_words() -> None:
    cards = Cards()
    host, _ = make(cards, said=f"email {ADA} that I'm late")
    result = await host.call("draft_email", {"to": [ADA], "write_myself": True})
    assert not result.ok and cards.artifacts == []
    for said in ("email ada@x.com, let me write it", "write the email myself to ada@x.com",
                 "Swift, email ada@x.com, I’ll write it"):
        host.close(host.scope)
        host.open(cards.publish, cards.confirm).said = said
        assert (await host.call("draft_email", {"to": [ADA], "write_myself": True})).ok, said


async def test_the_session_takes_an_edit_only_for_its_open_send_card_and_shows_a_new_one() -> None:
    from test_runs import Agent, finish_all, started, until
    from test_runs import make as session_make

    from swift.ipc.protocol import Message

    class ToAda(Agent):
        async def _work(self, run_id: str, run: dict[str, Any]) -> Any:
            assert self.tools is not None
            draft = await self.tools.call("draft_email", {"to": [ADA], "subject": "Late",
                                                          "message": "I am running about ten minutes late."}, run=run_id)
            await self.tools.call("send_email", {"draft_id": draft.data["draft_id"]}, run=run_id)
            return await super()._work(run_id, {**run, "words": ""})

    session, out, _, agent, stt = session_make(ToAda)
    await started(session, out, agent, stt, f"Hey Swift, email {ADA} that I'm late")
    await until(lambda: out.last("confirm.request")["tool"] == "send_email")
    old = out.last("confirm.request")["request_id"]
    await session.handle(Message("draft.edit", {"request_id": "swift:999", "subject": "Hi", "body": "Mine."}))
    await asyncio.sleep(0.05)
    assert out.last("confirm.request")["request_id"] == old and old in session._swift_pending
    # Refused out loud, so the overlay keeps the owner's text (PR #6 review 2); never the words.
    assert out.last("draft.edit_refused") == {"request_id": "swift:999", "reason": "not_on_card"}
    await session.handle(Message("draft.edit", {"request_id": old, "subject": "Late", "body": "Mine, not Swift's."}))
    await until(lambda: out.last("confirm.request")["request_id"] != old)
    new = out.last("confirm.request")["request_id"]
    assert old not in session._swift_pending and new in session._swift_pending
    shown = [m.data for m in out.messages if m.type == "artifact" and m.data["kind"] == "email_draft"][-1]
    assert shown["data"]["body"] == "Mine, not Swift's." and shown["version"] == 2
    await session.handle(Message("confirm.reply", {"request_id": old, "decision": "approve"}))  # the old card: void
    await asyncio.sleep(0.05)
    assert agent.tools.connector.sent == [] and new in session._swift_pending  # type: ignore[union-attr]
    await session.handle(Message("confirm.reply", {"request_id": new, "decision": "reject"}))
    await until(lambda: new not in session._swift_pending)
    assert agent.tools.connector.sent == []  # type: ignore[union-attr]
    await finish_all(session, agent)


async def test_an_agent_revision_after_an_owner_edit_keeps_the_owners_body_byte_for_byte() -> None:
    """PR #6 review 4: "change the subject" after an edit re-composed the owner's own greeting and sign-off."""
    owned = "Hi Ada,\n\nRunning late, sorry!\n\nCheers,\nF"
    cards = Cards(edits("Late", owned, then="revise"))
    host, mail = make(cards)
    draft_id = await drafted(host)
    await host.call("send_email", {"draft_id": draft_id})
    revised = await host.call("draft_email", {"draft_id": draft_id, "subject": "Late today"})
    assert revised.ok, revised.text
    assert host.scope is not None
    assert (host.scope.drafts[draft_id].subject, host.scope.drafts[draft_id].body) == ("Late today", owned)
    # A new message from the agent is the agent's again: greeting and sign-off are Swift's.
    rewritten = await host.call("draft_email", {"draft_id": draft_id, "message": "I'll be there at ten."})
    assert rewritten.ok and host.scope.drafts[draft_id].body.startswith("Hello") and mail.sent == []


async def test_a_yes_on_the_write_card_asks_again_and_is_not_an_approval() -> None:
    """PR #6 review 3: a stray yes on the empty card ended it as rejected, and its title went into the approved list."""
    from test_runs import Agent, finish_all, started, until
    from test_runs import make as session_make

    from swift.ipc.protocol import Message

    class Blank(Agent):
        async def _work(self, run_id: str, run: dict[str, Any]) -> Any:
            assert self.tools is not None
            draft = await self.tools.call("draft_email", {"to": [ADA], "write_myself": True}, run=run_id)
            await self.tools.call("send_email", {"draft_id": draft.data["draft_id"]}, run=run_id)
            return await super()._work(run_id, {**run, "words": ""})

    session, out, _, agent, stt = session_make(Blank)
    await started(session, out, agent, stt, f"Hey Swift, email {ADA}, I'll write it myself")
    await until(lambda: out.last("confirm.request")["tool"] == "send_email")
    first = out.last("confirm.request")["request_id"]
    await session.handle(Message("confirm.reply", {"request_id": first, "decision": "approve"}))
    await until(lambda: out.last("confirm.request")["request_id"] != first)
    again = out.last("confirm.request")
    assert again["title"] == f"Write your email to {ADA}" and session._approved == []
    await session.handle(Message("confirm.reply", {"request_id": again["request_id"], "decision": "reject"}))
    await until(lambda: again["request_id"] not in session._swift_pending)
    assert agent.tools.connector.sent == []  # type: ignore[union-attr]
    await finish_all(session, agent)


@pytest.mark.parametrize(("said", "writes"), [
    ("Swift, email Ada, I'll write it", True),
    ("email ada@x.com, let me write it myself", True),
    ("write the email myself", True),
    ("email Ada, I'll type it", True),
    ("email Ada, I'll do it myself", True),
    ("email Ada, I'll write to her myself", True),
    ("Swift, email Ada, I’ll write it", True),
    ("email Ada, I'll write it up later", False),
    ("email Ada that I'll write the report tomorrow", False),
    ("email Ada that I'm late", False),
])
def test_which_words_mean_the_owner_writes_it(said: str, writes: bool) -> None:
    """PR #6 review 9: the owner's words that open an empty card for them to write (only their words, never a worker's)."""
    from types import SimpleNamespace

    from swift.workflows.tools import owner_writes_it

    assert owner_writes_it(SimpleNamespace(said=said, answers=[])) is writes  # type: ignore[arg-type]
