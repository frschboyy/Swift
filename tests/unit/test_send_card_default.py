"""Email goes from Swift's own send card by default (ADR-012 Q3, amended 2026-12-04): approving it sends through the
connector; Gmail's compose window is filled only when the owner chooses it ("Open in Gmail" on the card, or their own
words), or after asking when email isn't connected. An edit makes a new draft, and the old approval is void."""

from __future__ import annotations

from typing import Any

import pytest

from test_desktop import make as desktop_make
from test_workflows import LECTURER, Owner

from swift.connectors.fake import FakeMailConnector
from swift.connectors.google import SIGNIN_HINT
from swift.desktop.fake import FakeDesktop
from swift.dialogue import Answer
from swift.security.gateway import Action, ActionGateway
from swift.security.journal import Journal
from swift.workflows import tools
from swift.workflows.scope import Grant
from swift.workflows.tools import ToolHost
from swift.workflows.toolset import ALL_TOOLS

SAID = "email my lecturer that I'll miss Thursday"
EMAIL_GRANT = Grant("email-draft", frozenset({"find_contact", "draft_email", "send_email", "fill_in_email"}),
                    frozenset({"email.find_contact", "email.draft", "email.send", "email.fill_in"}))


@pytest.fixture(autouse=True)
def open_in_gmail(monkeypatch: pytest.MonkeyPatch) -> None:
    """The compose path stays built and tested while Open in Gmail is parked (``OPEN_IN_GMAIL``, check 489)."""
    monkeypatch.setattr(tools, "OPEN_IN_GMAIL", True)


class Unsigned(FakeMailConnector):
    """A Gmail connector with no stored sign-in."""

    async def connected(self) -> bool:
        return False


def make(decision: str = "approve", said: str = SAID, mail: FakeMailConnector | None = None,
         grant: Grant | None = EMAIL_GRANT) -> tuple[ToolHost, FakeMailConnector, FakeDesktop, Owner]:
    mail = mail if mail is not None else FakeMailConnector(contacts=())
    desktop = FakeDesktop()
    host = ToolHost(mail, (LECTURER,), ActionGateway(Journal(None)), ALL_TOOLS, desktop=desktop)
    owner = Owner(decision)
    host.open(owner.publish, owner.confirm, grant).said = said
    return host, mail, desktop, owner


async def drafted(host: ToolHost, message: str = "I'll miss Thursday's lecture.") -> str:
    found = await host.call("find_contact", {"query": "my lecturer"})
    draft = await host.call("draft_email", {"to": [found.data["candidates"][0]["email"]], "subject": "Thursday",
                                            "message": message})
    assert draft.ok, draft.text
    return str(draft.data["draft_id"])


async def test_the_default_sends_from_the_card_and_never_touches_the_compose_window() -> None:
    host, mail, desktop, owner = make()
    draft_id = await drafted(host)
    refused = await host.call("fill_in_email", {"draft_id": draft_id, "app": "gmail"})
    assert not refused.ok and "send_email" in refused.text and desktop.filled == []
    sent = await host.call("send_email", {"draft_id": draft_id})
    assert sent.ok and len(mail.sent) == 1 and desktop.filled == []
    assert [a[2] for a in owner.asked] == ["send_email"]  # Swift's own send card, once


async def test_outside_a_workflow_too_gmail_is_not_filled_by_default() -> None:
    host, _, desktop, _ = make(grant=None)
    refused = await host.call("fill_in_email", {"draft_id": await drafted(host)})
    assert not refused.ok and desktop.filled == []


async def test_open_in_gmail_on_the_card_fills_that_draft_and_sends_nothing() -> None:
    host, mail, desktop, owner = make(decision="compose")
    draft_id = await drafted(host)
    result = await host.call("send_email", {"draft_id": draft_id})
    assert mail.sent == [] and result.expected and "Open in Gmail" in result.text and "Filled in" in result.text
    draft = host.scope.drafts[draft_id]  # type: ignore[union-attr]
    assert desktop.filled == [("gmail", ["ada.lovelace@example.edu"], "Thursday", draft.body)]
    assert len(owner.asked) == 1  # the click was the owner's choice: no second question


async def test_the_owners_own_words_can_choose_gmail() -> None:
    for said in ("email my lecturer in Gmail that I'll miss Thursday", "email my lecturer, I'll send it myself"):
        host, mail, desktop, owner = make(said=said)
        filled = await host.call("fill_in_email", {"draft_id": await drafted(host)})
        assert filled.ok and len(desktop.filled) == 1 and mail.sent == [] and owner.asked == []


async def test_a_gmail_address_or_composing_isnt_choosing_the_compose_window() -> None:
    for said in ("email ada@gmail.com that I'll miss Thursday", "email ada at gmail dot com saying hi",
                 "compose an email to my lecturer"):
        host, _, desktop, _ = make(said=said)
        assert not (await host.call("fill_in_email", {"draft_id": await drafted(host)})).ok and desktop.filled == []


async def test_open_it_in_gmail_said_on_the_card_is_the_owners_choice() -> None:
    host, _, desktop, _ = make()
    draft_id = await drafted(host)
    host.scope.feedback = "open it in Gmail instead"  # type: ignore[union-attr]  # Session._revise sets it
    assert (await host.call("fill_in_email", {"draft_id": draft_id})).ok and len(desktop.filled) == 1


async def test_outlook_is_unchanged() -> None:
    host, _, desktop, _ = make()
    filled = await host.call("fill_in_email", {"draft_id": await drafted(host), "app": "outlook"})
    assert filled.ok and desktop.filled[0][0] == "outlook"


async def test_not_connected_says_so_with_the_sign_in_hint_and_offers_the_compose_window() -> None:
    no_connector = desktop_make(said=SAID)  # connectors.email isn't gmail
    no_token = make(mail=Unsigned(contacts=()))
    for host, desktop, owner, hint in ((no_connector[0], no_connector[1], no_connector[2], "connectors.email"),
                                       (no_token[0], no_token[2], no_token[3], SIGNIN_HINT)):
        draft_id = await drafted(host)
        result = await host.call("send_email", {"draft_id": draft_id})
        assert not result.ok and result.expected and SIGNIN_HINT in result.text and hint in result.text
        assert "Nothing was sent" in result.text and "fill_in_email" in result.text
        assert owner.asked == []  # no card for an email Swift can't send
        asked: list[tuple[str, bool]] = []

        async def ask(question: str, kind: str, options: tuple[str, ...], *, approval: bool = False,
                      quote: str = "", asked: list[tuple[str, bool]] = asked) -> Answer:
            asked.append((question, approval))
            return Answer("yes")

        host.scope.ask_fn = ask  # type: ignore[union-attr]
        filled = await host.call("fill_in_email", {"draft_id": draft_id})
        assert filled.ok and len(desktop.filled) == 1
        assert asked == [("Email isn't connected for Swift to send it. Open it in Gmail's compose window instead?", True)]


async def test_an_edit_makes_a_new_draft_and_a_new_card() -> None:
    """Item 5: "change the subject to Friday" on the card: the owner's words revise the draft; the old approval
    is gone, the new version gets its own card, and what's sent is what that card showed."""
    host, mail, _, owner = make(decision="revise")
    draft_id = await drafted(host)
    before = host.scope.drafts[draft_id]  # type: ignore[union-attr]
    host.scope.feedback = "change the subject to Friday"  # type: ignore[union-attr]
    first = await host.call("send_email", {"draft_id": draft_id})
    assert not first.ok and "change the subject to Friday" in first.text and mail.sent == []
    revised = await host.call("draft_email", {"draft_id": draft_id, "subject": "Friday"})  # no message: it's kept
    after = host.scope.drafts[draft_id]  # type: ignore[union-attr]
    assert revised.ok and after.version == 2 and after.body == before.body and after.subject == "Friday"
    assert after.digest() != before.digest()
    owner.decision = "approve"
    assert (await host.call("send_email", {"draft_id": draft_id})).ok
    assert len(owner.asked) == 2 and mail.sent[0].subject == "Friday"


async def test_an_edit_while_the_card_is_up_voids_its_approval() -> None:
    """A changed draft after the owner approved the card is never sent (ADR-010, threat model T3)."""
    host, mail, _, owner = make()
    draft_id = await drafted(host)

    async def edited_meanwhile() -> None:
        await host.call("draft_email", {"draft_id": draft_id, "message": "Actually, I'll be there."})

    owner.on_ask = edited_meanwhile
    result = await host.call("send_email", {"draft_id": draft_id})
    assert not result.ok and "changed" in result.text and mail.sent == []


async def test_compose_on_any_other_card_is_a_no() -> None:
    gateway, owner = ActionGateway(Journal(None)), Owner("compose")
    host = ToolHost(None, (), gateway, ALL_TOOLS)
    scope = host.open(owner.publish, owner.confirm)
    done: list[str] = []

    async def perform() -> str:
        done.append("ran")
        return "ok"

    action = Action(tool="desktop_open_program", targets=(), title="Run x.exe?", detail="", artifact_id=None,
                    digest=lambda: "d", perform=perform, targets_required=False)
    outcome = await gateway.execute(scope, action)
    assert outcome.status == "rejected" and done == []


async def test_the_session_takes_open_in_gmail_from_a_click_on_its_send_card() -> None:
    from test_runs import finish_all
    from test_runs import make as session_make
    from test_runs import started, until

    from swift.ipc.protocol import Message

    session, out, records, agent, stt = session_make()
    await started(session, out, agent, stt, "Hey Swift, email my lecturer")
    await until(lambda: out.last("confirm.request")["tool"] == "send_email")
    request_id = out.last("confirm.request")["request_id"]
    await session.handle(Message("confirm.reply", {"request_id": request_id, "decision": "compose"}))
    tools: Any = agent.tools
    await until(lambda: tools.desktop.filled)
    assert tools.connector.sent == [] and tools.desktop.filled[0][0] == "gmail"
    await finish_all(session, agent)
    entry = next(c for r in records for c in r["approvals"] if c["request_id"] == request_id)
    assert entry["decision"] == "compose" and entry["source"] == "click"


async def test_open_in_gmail_fills_only_the_version_the_card_showed() -> None:
    """Review of PR #2, finding 1: a revision while the card is up isn't what Open in Gmail fills."""
    host, mail, desktop, owner = make(decision="compose")
    draft_id = await drafted(host)

    async def edited_meanwhile() -> None:
        await host.call("draft_email", {"draft_id": draft_id, "message": "Something the card never showed."})

    owner.on_ask = edited_meanwhile
    result = await host.call("send_email", {"draft_id": draft_id})
    assert not result.ok and "changed" in result.text and desktop.filled == [] and mail.sent == []


async def test_the_open_in_gmail_choice_is_for_that_version_only() -> None:
    """Review of PR #2, finding 2: after Open in Gmail, a later revision isn't filled in without the owner."""
    host, _, desktop, owner = make(decision="compose")
    draft_id = await drafted(host)
    assert (await host.call("send_email", {"draft_id": draft_id})).expected and len(desktop.filled) == 1
    await host.call("draft_email", {"draft_id": draft_id, "message": "A later rewrite."})
    again = await host.call("fill_in_email", {"draft_id": draft_id, "app": "gmail"})
    assert not again.ok and len(desktop.filled) == 1 and len(owner.asked) == 1


async def test_gmail_as_the_topic_of_the_email_isnt_choosing_it() -> None:
    """Review of PR #2, finding 3: only words asking to use Gmail for this email choose the compose window."""
    for said in ("email my lecturer that my Gmail is full", "email IT saying Gmail keeps logging me out"):
        host, _, desktop, _ = make(said=said)
        assert not (await host.call("fill_in_email", {"draft_id": await drafted(host)})).ok and desktop.filled == []
    for said in ("email my lecturer in Gmail that I'll miss it", "open it in gmail", "use Gmail for this"):
        host, _, desktop, _ = make(said=said)
        assert (await host.call("fill_in_email", {"draft_id": await drafted(host)})).ok, said


async def test_compose_on_another_swift_card_is_a_reject_in_the_session() -> None:
    """Review of PR #2, finding 4: "compose" is a decision only on a send card; anywhere else it's a no, recorded as declined."""
    import asyncio

    from test_runs import make as session_make
    from test_runs import until

    from swift.ipc.protocol import Message

    session, _out, _records, _agent, _stt = session_make()
    card = asyncio.ensure_future(session._swift_confirm("Add Lunch to your calendar", "", "create_calendar_event", None))
    await until(lambda: "swift:1" in session._swift_pending)
    await session.handle(Message("confirm.reply", {"request_id": "swift:1", "decision": "compose"}))
    assert await card == "reject" and session._swift_declined == "Add Lunch to your calendar"


async def test_open_in_gmail_isnt_offered_when_the_email_app_isnt_gmail() -> None:
    """Review of PR #2, finding 5: with Outlook (the owner's words, or the app setting), the card has no Open in Gmail."""
    host, mail, desktop, owner = make(decision="compose", said="email my lecturer in Outlook that I'll miss Thursday")
    draft_id = await drafted(host)
    assert owner.artifacts[-1].data.get("gmail") is False  # the card draws no Open in Gmail (cardtext.sendCard)
    result = await host.call("send_email", {"draft_id": draft_id})
    assert not result.ok and desktop.filled == [] and mail.sent == []
    host, _, _, owner = make()
    await drafted(host)
    assert "gmail" not in owner.artifacts[-1].data  # Gmail: offered


async def test_open_in_gmail_is_parked_so_the_card_never_offers_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check 489 failed again on the real PC (the body focus, RA-19): no Open in Gmail on the card until the Edge
    extension replaces the compose-window fill (ADR-012, amended 2026-12-04). A crafted "compose" fills nothing."""
    monkeypatch.setattr(tools, "OPEN_IN_GMAIL", False)
    host, mail, desktop, owner = make(decision="compose")
    draft_id = await drafted(host)
    assert owner.artifacts[-1].data.get("gmail") is False  # the card draws no Open in Gmail (cardtext.sendCard)
    result = await host.call("send_email", {"draft_id": draft_id})
    assert not result.ok and desktop.filled == [] and mail.sent == []
