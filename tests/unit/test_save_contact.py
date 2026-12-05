"""Save to contacts on Swift's send card (CAMP2-03), and the earlier-words mark (PR3-03, in test_recipient_from_words.py).

A recipient from the owner's words can be saved as a contact with a click on the card; the backend checks the address
against the draft the open card shows. Saving never answers the card, changes the draft or its digest. The next email
to that address has no mark. Nothing is ever sent: every card here is rejected."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from test_workflows import LECTURER, Owner

from swift import memory, saved_contacts
from swift.connectors.fake import FakeMailConnector
from swift.security.gateway import ActionGateway
from swift.security.journal import Journal
from swift.workflows.tools import ToolHost

ADA = "ada@x.com"


def make(tmp_path: Path, said: str = f"email {ADA} that I'm late") -> tuple[ToolHost, FakeMailConnector, Owner]:
    mail = FakeMailConnector(contacts=())
    host = ToolHost(mail, (LECTURER,), ActionGateway(Journal(None)))
    host.memories = memory.Store(tmp_path)
    owner = Owner("reject")
    host.open(owner.publish, owner.confirm).said = said
    return host, mail, owner


async def drafted(host: ToolHost, to: str = ADA) -> str:
    result = await host.call("draft_email", {"to": [to], "subject": "Late", "message": "I'm running late."})
    assert result.ok, result.text
    return str(result.data["draft_id"])


async def clicked_on_the_card(host: ToolHost, owner: Owner, draft_id: str, *emails: str) -> list[bool]:
    """Save to contacts clicked for each of ``emails`` while the send card is up; then the card is rejected."""
    saved: list[bool] = []

    async def click() -> None:
        saved.extend([await saved_contacts.save(host.memories, host.scope, e) for e in emails])

    owner.on_ask = click
    sent = await host.call("send_email", {"draft_id": draft_id})
    owner.on_ask = None
    assert not sent.ok
    return saved


async def test_save_to_contacts_keeps_the_address_and_the_next_email_has_no_mark(tmp_path: Path) -> None:
    host, mail, owner = make(tmp_path)
    draft_id = await drafted(host)
    scope = host.scope
    assert scope is not None and owner.artifacts[-1].data["to"] == [{"name": ADA, "email": ADA, "said": True}]
    digest, resolved = scope.drafts[draft_id].digest(), dict(scope.resolved)
    assert await clicked_on_the_card(host, owner, draft_id, ADA.upper()) == [True]
    # The card showed it saved; the draft, its digest and what's resolved are as they were; one card, rejected.
    shown = next(a for a in reversed(owner.artifacts) if a.id == draft_id)
    assert shown.data["to"][0]["saved"] is True and [a[2] for a in owner.asked] == ["send_email"]
    assert scope.drafts[draft_id].digest() == digest and scope.resolved == resolved
    record = host.memories.all("memory")[0]
    assert record.source == "approved" and record.text == f"{ADA} is in my contacts"
    # A later request: a contact now, found and drafted with no mark.
    host.close(scope)
    host.open(owner.publish, owner.confirm).said = f"email {ADA} again"
    found = await host.call("find_contact", {"query": ADA})
    assert found.data["candidates"][0]["source"] == "config"
    await drafted(host)
    assert owner.artifacts[-1].data["to"] == [{"name": ADA, "email": ADA}]
    assert await clicked_on_the_card(host, owner, owner.artifacts[-1].id, ADA) == [False]  # no longer from words
    assert mail.sent == []


async def test_after_save_a_revised_card_in_the_same_request_has_no_mark(tmp_path: Path) -> None:
    """PR #5 review 1: "change the subject" after Save reused the cached recipient from the owner's words."""
    host, _, owner = make(tmp_path)
    draft_id = await drafted(host)
    await clicked_on_the_card(host, owner, draft_id, ADA)
    revised = await host.call("draft_email", {"draft_id": draft_id, "subject": "Running late"})
    assert revised.ok, revised.text
    assert owner.artifacts[-1].data["to"] == [{"name": ADA, "email": ADA}]  # no mark, so no Save button


async def test_after_its_card_closed_nothing_is_saved_from_it(tmp_path: Path) -> None:
    """PR #5 review 2: RunScope.send_card outlived its card, so a late Save still saved."""
    host, _, owner = make(tmp_path)
    draft_id = await drafted(host)
    assert await clicked_on_the_card(host, owner, draft_id) == []  # rejected, nothing clicked
    assert host.scope is not None and host.scope.send_card == ""
    assert not await saved_contacts.save(host.memories, host.scope, ADA)
    assert host.memories.all("memory") == []


async def test_saving_twice_keeps_one_contact(tmp_path: Path) -> None:
    host, _, owner = make(tmp_path)
    assert await clicked_on_the_card(host, owner, await drafted(host), ADA, ADA) == [True, True]
    assert len(host.memories.versions("memory", host.memories.all("memory")[0].key)) == 1


async def test_only_a_recipient_from_the_owners_words_on_the_open_card_is_saved(tmp_path: Path) -> None:
    host, _, owner = make(tmp_path, said=f"email my lecturer that I'm late, cc {ADA} later")
    found = await host.call("find_contact", {"query": "my lecturer"})
    draft_id = await drafted(host, found.data["candidates"][0]["email"])
    assert not await saved_contacts.save(host.memories, host.scope, ADA)  # no send card yet
    # A contact, and an address from the owner's words that isn't on this card.
    assert await clicked_on_the_card(host, owner, draft_id, LECTURER.email, ADA) == [False, False]
    assert not await saved_contacts.save(None, host.scope, ADA)
    assert host.memories.all("memory") == []


async def test_forget_the_address_removes_the_contact(tmp_path: Path) -> None:
    host, _, owner = make(tmp_path)
    await clicked_on_the_card(host, owner, await drafted(host), ADA)
    assert [k.email for k in host.known_contacts()] == [LECTURER.email, ADA]
    said, _ = memory.answer(host.memories, f"forget {ADA}", "typed", "run-2")
    assert "forgotten" in said and [k.email for k in host.known_contacts()] == [LECTURER.email]


async def test_a_config_contact_typed_by_address_has_no_mark(tmp_path: Path) -> None:
    host, _, owner = make(tmp_path, said=f"email {LECTURER.email} that I'm late")
    await drafted(host, LECTURER.email)
    assert owner.artifacts[-1].data["to"] == [{"name": LECTURER.name, "email": LECTURER.email}]


async def test_the_session_saves_from_a_click_on_its_open_send_card_and_the_card_stays(tmp_path: Path) -> None:
    from test_runs import Agent, finish_all, started, until
    from test_runs import make as session_make

    from swift.ipc.protocol import Message

    class ToAda(Agent):
        async def _work(self, run_id: str, run: dict[str, Any]) -> Any:
            assert self.tools is not None
            draft = await self.tools.call("draft_email", {"to": [ADA], "subject": "Late",
                                                          "message": "I am running about ten minutes late."}, run=run_id)
            assert draft.ok, draft.text
            await self.tools.call("send_email", {"draft_id": draft.data["draft_id"]}, run=run_id)
            return await super()._work(run_id, {**run, "words": ""})

    session, out, _, agent, stt = session_make(ToAda)
    session.memories = agent.tools.memories = memory.Store(tmp_path)  # type: ignore[union-attr]
    await started(session, out, agent, stt, f"Hey Swift, email {ADA} that I'm late")
    await until(lambda: out.last("confirm.request")["tool"] == "send_email")
    request_id = out.last("confirm.request")["request_id"]
    await session.handle(Message("contact.save", {"request_id": "swift:999", "email": ADA}))  # no such card
    assert session.memories.all("memory") == []
    await session.handle(Message("contact.save", {"request_id": request_id, "email": ADA}))
    await until(lambda: out.last("artifact")["data"]["to"][0].get("saved"))
    assert [k.email for k in agent.tools.known_contacts()][-1] == ADA  # type: ignore[union-attr]
    await asyncio.sleep(0.05)
    assert out.last("confirm.request")["request_id"] == request_id and request_id in session._swift_pending  # still asking
    await session.handle(Message("confirm.reply", {"request_id": request_id, "decision": "reject"}))
    await until(lambda: request_id not in session._swift_pending)
    assert agent.tools.connector.sent == []  # type: ignore[union-attr]
    session.memories.forget("memory", session.memories.all("memory")[0].key, run="t")
    await session.handle(Message("contact.save", {"request_id": request_id, "email": ADA}))  # the card is gone
    assert session.memories.all("memory") == []
    await finish_all(session, agent)
