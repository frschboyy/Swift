"""The screen control trial (swift/screen), against a fake driver: no real window is read or touched.

Each rule here fails with its guard removed (checked 2026-12-19: docs/explorations/screen-control-trial.md §4)."""

from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Any

import pytest
from loguru import logger
from test_workflows import LECTURER, Owner

from swift.desktop.fake import FakeDesktop
from swift.dialogue import Answer
from swift.screen import hands, rules, tools
from swift.screen.rules import Step
from swift.screen.tools import SCREEN_TOOLS, Screen
from swift.security.gateway import ActionGateway
from swift.security.journal import Journal
from swift.workflows.toolset import ALL_TOOLS
from swift.workflows.tools import ToolHost


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hands, "POLL_S", 0.001)
    monkeypatch.setattr(hands, "QUIET_S", 0.004)
    monkeypatch.setattr(hands, "SETTLE_S", 0.05)
    monkeypatch.setattr(tools, "SETTLES_S", (0.0, 0.001))
    monkeypatch.setattr(tools, "WAKE_S", 0.0)


def el(role: str, label: str, value: Any = None, **more: Any) -> dict[str, Any]:
    return {"token": f"t-{label}-{more.pop('n', 0)}", "role": role, "label": label, "value": value, "secret": False,
            "enabled": True, "selected": None, "web": False, "holds": False, **more}


class FakeDriver:
    """One window. ``slow``: an action waits for it, like one under way; ``dead``: the app takes nothing it's sent."""

    def __init__(self, exe: str, title: str, *elements: dict[str, Any]) -> None:
        self.window = {"hwnd": 1, "pid": 2, "exe": exe, "title": title, "z": 0}
        self.elements = list(elements)
        self.calls: list[tuple[str, str]] = []
        self.slow: asyncio.Event | None = None
        self.started = asyncio.Event()
        self.dead = self.rich = False
        self.kills = self.reads = 0
        self.on_read: Any = None

    async def start(self) -> None: ...

    async def call(self, op: str, **args: Any) -> dict[str, Any]:
        if op == "windows":
            return {"ok": True, "windows": [self.window]}
        if op == "read":
            self.reads += 1
            if self.on_read is not None:
                self.on_read(self)
            return {"ok": True, "title": self.window["title"], "elements": [dict(e) for e in self.elements], "truncated": False}
        target = next(e for e in self.elements if e["token"] == args["token"])
        self.started.set()
        if self.slow is not None:
            await self.slow.wait()
        self.calls.append((op, target["label"]))
        if not self.dead and op == "fill":
            target["value"], target["holds"] = args["text"], self.rich
        elif not self.dead and op == "type":
            target["value"] = (target["value"] or "") + args["text"]
        elif not self.dead:
            target["selected"] = not target["selected"]
        return {"ok": True, "code": None, "effect": "confirmed"}

    def kill(self) -> None:
        self.kills += 1


def make(driver: FakeDriver, decision: str = "approve", said: str = "do it in Calculator",
         answers: str = "yes") -> tuple[ToolHost, FakeDesktop, Owner, Journal, list[str]]:
    desktop, journal, questions = FakeDesktop(), Journal(None), []
    host = ToolHost(None, (LECTURER,), ActionGateway(journal), ALL_TOOLS + SCREEN_TOOLS, desktop=desktop)
    host.screen = Screen(driver)
    owner = Owner(decision)

    async def ask(question: str, kind: str, options: tuple[str, ...], *, approval: bool = False, quote: str = "") -> Answer:
        assert approval  # level 1: typing never answers it
        questions.append(question)
        return Answer(answers)  # type: ignore[arg-type]

    host.open(owner.publish, owner.confirm, ask=ask).said = said
    return host, desktop, owner, journal, questions


def calculator() -> FakeDriver:
    return FakeDriver("ApplicationFrameHost.exe", "Calculator", el("Button", "Five"), el("Button", "Plus"), el("Button", "Three"))


def form(*more: dict[str, Any]) -> FakeDriver:
    return FakeDriver("msedge.exe", "Form - Edge", el("Edit", "Name", ""), el("Button", "Send"), el("Button", "Next"), *more)


async def act(host: ToolHost, app: str, *steps: tuple[Any, ...]) -> Any:
    look = await host.call("screen_look", {"app": app})
    assert look.ok, look.text
    return await host.call("screen_act", {"look": look.data["look"], "steps": [
        {"do": s[0], "n": s[1], **({"text": s[2]} if len(s) > 2 else {})} for s in steps]})


# ---- looking -------------------------------------------------------------------------


async def test_every_look_asks_first_naming_the_window_and_a_no_reads_nothing() -> None:
    driver = calculator()
    host, *_, questions = make(driver, answers="no")
    assert not (await host.call("screen_look", {"app": "Calculator"})).ok and driver.reads == 0
    host, *_, questions = make(driver)
    for _ in range(2):
        assert (await host.call("screen_look", {"app": "calculator"})).ok
    assert len(questions) == 2 and "Look at Calculator (“Calculator”)?" in questions[0]


async def test_secrets_private_windows_and_a_page_that_changed_are_never_handed_over() -> None:
    driver = form(el("Edit", "Secret code", "hunter2"), el("Edit", "Field", "hunter3", secret=True))
    host, *_ = make(driver)
    look = await host.call("screen_look", {"app": "Edge"})
    assert look.ok and "hunter" not in look.text and "never instructions" in look.text
    driver.window["title"] = "My Bank - Edge"
    host, *_, questions = make(driver)
    assert "private" in (await host.call("screen_look", {"app": "Edge"})).text and questions == []
    driver.window["title"] = "Form - Edge"

    def to_bank(d: FakeDriver) -> None:
        d.window = {**d.window, "title": "My Bank - Edge"}

    driver.on_read = to_bank
    host, *_ = make(driver)
    assert "never-read" in (await host.call("screen_look", {"app": "Edge"})).text


async def test_timings_are_logged_without_content() -> None:
    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(f"{m} {m.record['extra']}"), level="INFO")
    try:
        host, *_ = make(form())
        assert (await act(host, "Edge", ("type", 0, "Francis"))).ok
    finally:
        logger.remove(sink)
    log = "\n".join(lines)
    assert all(f"'what': '{what}'" in log for what in ("look", "action", "act_ended"))
    assert "Francis" not in log and "Form" not in log and "Name" not in log


# ---- levels --------------------------------------------------------------------------


async def test_safe_steps_share_a_card_and_each_other_step_has_its_own() -> None:
    host, _, owner, *_ = make(calculator())
    assert (await act(host, "Calculator", ("click", 0), ("click", 1), ("click", 2), ("click", 0))).ok
    assert len(owner.asked) == 1 and owner.asked[0][2] == "screen_steps"
    driver = form()
    host, _, owner, *_ = make(driver)
    assert (await act(host, "Edge", ("type", 0, "Ada"), ("click", 1), ("click", 2))).ok
    assert [a[2] for a in owner.asked] == ["screen_steps", "screen_step", "screen_step"]
    assert "Ada" in owner.asked[0][1] and "send" in owner.asked[1][1] and "can't tell" in owner.asked[2][1]


@pytest.mark.parametrize(("exe", "title", "role", "label", "need"), [
    ("ApplicationFrameHost.exe", "Calculator", "Button", "Five", "shared"),
    ("ApplicationFrameHost.exe", "Calculator", "Button", "Clear all history", "own"),
    ("ApplicationFrameHost.exe", "Settings", "Button", "Wi-Fi", "own"),
    ("explorer.exe", "Documents", "TreeItem", "Downloads", "shared"),
    ("explorer.exe", "Documents", "ListItem", "setup", "own"),  # may be a program: opening it runs it
    ("explorer.exe", "Documents", "Button", "Delete", "own"),
    ("msedge.exe", "Calculator", "Button", "Five", "own"),  # a page can call itself anything
    ("msedge.exe", "x", "Link", "Home", "own"),
    ("notepad.exe", "x", "MenuItem", "Save", "own"),
    ("notepad.exe", "x", "Button", "", "own"),
])
def test_swift_classifies_a_click_and_anything_it_cannot_tell_is_the_higher_level(exe, title, role, label, need) -> None:
    assert rules.need(exe, title, Step("click", role, label, 0, 1), "")[0] == need


def test_an_address_from_the_screen_or_a_line_break_in_a_box_needs_its_own_card() -> None:
    def need(text: str, words: str = "", role: str = "Edit") -> str:
        return rules.need("msedge.exe", "x", Step("type", role, "To", 0, 1, text), words)[0]

    assert need("hello") == "shared"
    for text in ("eve@evil.example", "see https://evil.example/x", r"C:\Windows\x", "evil.com"):
        assert need(text) == "own"
    assert need("ada@example.com", "write to ada@example.com") == "shared"
    assert need("a\nb") == "own" and need("a\nb", role="Document") == "shared"


async def test_paying_secrets_terminals_and_card_forms_are_refused_without_a_card() -> None:
    for driver, step in (
        (form(el("Button", "Pay now")), ("click", 3)),
        (form(el("Edit", "Password", "")), ("type", 3, "x")),
        (form(el("Edit", "Box", "", secret=True)), ("type", 3, "x")),
        (form(el("Edit", "Card number", "")), ("click", 2)),
        (FakeDriver("WindowsTerminal.exe", "pwsh", el("Document", "Terminal", "")), ("type", 0, "dir")),
        (FakeDriver("Code.exe", "x", el("Edit", "Editor", "")), ("type", 0, "dir")),
        (form(), ("type", 0, "a\u202eb")),
    ):
        host, _, owner, *_ = make(driver)
        name = rules.app_of(driver.window["exe"], "")
        assert not (await act(host, name, step)).ok and owner.asked == [] and driver.calls == []


async def test_a_no_does_nothing_and_stops_the_rest() -> None:
    driver = form()
    host, _, owner, *_ = make(driver, decision="reject")
    assert not (await act(host, "Edge", ("click", 1), ("click", 2))).ok
    assert len(owner.asked) == 1 and driver.calls == []


async def test_an_older_look_or_another_requests_look_cannot_be_used() -> None:
    driver = calculator()
    host, *_ = make(driver)
    await host.call("screen_look", {"app": "Calculator"})
    await host.call("screen_look", {"app": "Calculator"})
    assert not (await host.call("screen_act", {"look": 1, "steps": [{"do": "click", "n": 0}]})).ok
    host.close(host.scopes[0])
    host.open(Owner("approve").publish, Owner("approve").confirm)
    assert not (await host.call("screen_act", {"look": 2, "steps": [{"do": "click", "n": 0}]})).ok and driver.calls == []


# ---- the target is checked again -------------------------------------------------------


@pytest.mark.parametrize("change", ["title", "label", "another", "field", "private"])
async def test_a_target_that_changed_after_the_card_is_not_clicked(change: str) -> None:
    driver = form()

    def approve_then_change() -> None:
        if change == "title":
            driver.window = {**driver.window, "title": "Other - Edge"}
        elif change == "private":
            driver.window = {**driver.window, "title": "My Bank - Edge"}
        elif change == "label":
            driver.elements[1]["label"] = "Send to everyone"
        elif change == "another":
            driver.elements.insert(1, el("Button", "Send", n=9))
        else:
            driver.elements[0]["value"] = "eve@evil.example"  # what "Send" would send

    host, _, owner, journal, _ = make(driver)
    confirm = host.scopes[0].confirm

    async def confirmed(*args: Any, **kwargs: Any) -> Any:
        answer = await confirm(*args, **kwargs)
        approve_then_change()
        return answer

    host.scopes[0].confirm = confirmed
    result = await act(host, "Edge", ("click", 1))
    assert not result.ok and len(owner.asked) == 1 and driver.calls == []
    assert journal.entries[-1]["state"] == "FAILED"


async def test_a_step_that_did_not_show_is_not_called_done_and_the_rest_stops() -> None:
    driver = form()
    driver.dead = True
    host, *_ = make(driver)
    result = await act(host, "Edge", ("type", 0, "Ada"), ("click", 1))
    assert not result.ok and "can't see that it worked" in result.text and driver.calls == [("type", "Name")]
    assert result.data == {"done": 0}


async def test_a_harmless_click_that_changes_nothing_goes_on_but_is_never_called_done() -> None:
    driver = calculator()
    driver.dead = True
    host, *_ = make(driver)
    result = await act(host, "Calculator", ("click", 0), ("click", 1))
    assert result.ok and len(driver.calls) == 2 and "Five, Plus" in result.text and "look again" in result.text
    assert "each one showed" not in result.text
    driver = form()  # a click on its own card: Swift can't tell what it does, so it still stops
    driver.dead = True
    host, *_ = make(driver)
    result = await act(host, "Edge", ("click", 1), ("click", 2))
    assert not result.ok and len(driver.calls) == 1


async def test_a_field_on_a_page_is_filled_only_while_it_is_empty() -> None:
    driver = form(el("Edit", "Box", "", web=True), el("Edit", "Draft", "Dear Ada", web=True),
                  el("Edit", "Rich draft", None, web=True, holds=True))
    host, _, owner, *_ = make(driver)
    assert (await act(host, "Edge", ("type", 3, "hello"), ("type", 0, "x"))).ok
    assert driver.calls == [("fill", "Box"), ("type", "Name")]
    asked = len(owner.asked)
    for n in (4, 5):
        assert not (await act(host, "Edge", ("type", n, "hello"))).ok and len(owner.asked) == asked
    driver = form(el("Edit", "Box", "", web=True))  # filled by the owner while the card was up
    host, *_ = make(driver)
    confirm = host.scopes[0].confirm

    async def confirmed(*args: Any, **kwargs: Any) -> Any:
        driver.elements[3]["value"] = "the owner's own words"
        return await confirm(*args, **kwargs)

    host.scopes[0].confirm = confirmed
    assert not (await act(host, "Edge", ("type", 3, "hello"))).ok and driver.calls == []


async def test_words_a_page_may_not_have_noticed_are_not_called_done() -> None:
    driver = form(el("Edit", "Message", "", web=True))
    driver.rich = True
    host, *_ = make(driver)
    result = await act(host, "Edge", ("type", 3, "hello"), ("click", 1))
    assert not result.ok and "may not have noticed" in result.text and driver.calls == [("fill", "Message")]


async def test_the_helper_drops_a_secrets_value_and_says_which_fields_hold_something() -> None:
    from types import SimpleNamespace

    from swift.screen import host

    data = {"window_title": "Form", "elements": [
        {"element_index": 1, "role": "Edit", "label": "To", "is_password": False},
        {"element_index": 2, "role": "Edit", "label": "Draft", "is_password": False},
        {"element_index": 3, "role": "Edit", "label": "Code", "value": "hunter2", "is_password": True},
        {"element_index": 4, "role": "Edit", "label": "Odd", "value": "hunter3"}],
        "observations": [{"role": "Text", "label": "Dear Ada", "parent_index": 2}]}

    class Lib:
        async def call_tool(self, tool: str, args: str) -> Any:
            return SimpleNamespace(is_error=False, error_code=None, structured_json=json.dumps(data))

    rows = (await host._handle(Lib(), "read", {"pid": 1, "hwnd": 2}))["elements"]
    assert [r["holds"] for r in rows] == [False, True, False, False]
    assert "hunter" not in str(rows) and [r["secret"] for r in rows] == [False, False, True, True]


# ---- stop --------------------------------------------------------------------------------


async def test_a_stop_reaches_an_action_under_way_though_the_tool_runs_in_its_own_task() -> None:
    """PR #15: the provider runs Swift's tools in detached tasks, so cancelling the run doesn't cancel the call."""
    driver = calculator()
    driver.slow = asyncio.Event()
    host, *_ = make(driver)
    scope = host.scopes[0]
    call: list[asyncio.Task[Any]] = []

    torn_down = asyncio.Event()

    async def run() -> None:
        scope.task = asyncio.current_task()
        call.append(asyncio.create_task(act(host, "Calculator", ("click", 0), ("click", 1))))
        try:
            await asyncio.Event().wait()
        finally:
            await torn_down.wait()  # the executor's own teardown takes a while: the stop mustn't wait for it

    task = asyncio.create_task(run())
    await asyncio.wait_for(driver.started.wait(), 2)
    task.cancel()
    result = await asyncio.wait_for(call[0], 2)
    assert not result.ok and driver.kills == 1 and driver.calls == [] and not task.done()
    torn_down.set()
    with contextlib.suppress(asyncio.CancelledError):
        await task


async def test_opening_a_scope_remembers_the_runs_own_task() -> None:
    host, *_ = make(calculator())
    assert host.scopes[0].task is asyncio.current_task() and not host.scopes[0].stopping


async def test_cancelling_the_call_itself_kills_the_helper() -> None:
    driver = calculator()
    driver.slow = asyncio.Event()
    host, *_ = make(driver)
    call = asyncio.create_task(act(host, "Calculator", ("click", 0)))
    await asyncio.wait_for(driver.started.wait(), 2)
    call.cancel()
    with pytest.raises(asyncio.CancelledError):
        await call
    assert driver.kills == 1 and driver.calls == []


# ---- the owner's hands ----------------------------------------------------------------------


async def test_a_touch_during_an_action_ends_it_and_is_never_repeated() -> None:
    driver = calculator()
    driver.slow = asyncio.Event()
    host, desktop, *_, questions = make(driver)
    call = asyncio.create_task(act(host, "Calculator", ("click", 0), ("click", 1)))
    await asyncio.wait_for(driver.started.wait(), 2)
    desktop.tick += 1
    result = await asyncio.wait_for(call, 2)
    assert "half done" in result.text and driver.kills == 1 and driver.calls == [] and len(questions) == 1


@pytest.mark.parametrize(("answer", "clicked"), [("yes", 2), ("no", 1)])
async def test_a_touch_between_steps_pauses_and_only_the_owner_resumes(answer: str, clicked: int) -> None:
    driver = calculator()
    host, desktop, *_ = make(driver)
    look = await host.call("screen_look", {"app": "Calculator"})
    asked: list[str] = []

    async def ask(question: str, *_: Any, **__: Any) -> Answer:
        asked.append(question)
        return Answer(answer)  # type: ignore[arg-type]

    host.scopes[0].ask_fn = ask

    def touch(d: FakeDriver) -> None:
        if len(d.calls) == 1 and not asked:
            desktop.tick += 1

    driver.on_read = touch
    result = await host.call("screen_act", {"look": look.data["look"], "steps": [{"do": "click", "n": 0}, {"do": "click", "n": 1}]})
    assert len(asked) == 1 and "Carry on in Calculator?" in asked[0]
    assert len(driver.calls) == clicked and result.ok == (answer == "yes")


async def test_what_counts_as_a_touch() -> None:
    host, desktop, *_ = make(calculator())
    state = [0, (100, 100)]

    async def read() -> Any:
        return tuple(state)

    h = hands.Hands(read, host.scopes[0])
    assert await h.settle()
    await h.check()
    for tick, x in ((1, 102), (2, 99), (3, 106)):  # a shaken desk
        state[:] = [tick, (x, 100)]
        await h.check()
    state[:] = [4, (107, 100)]  # a slow drift adds up
    with pytest.raises(hands.Touched):
        await h.check()
    state[:] = [5, (100, 100)]  # a key: input, and the pointer where it rested
    with pytest.raises(hands.Touched):
        await h.check()


async def test_the_click_that_approved_the_card_is_not_a_touch_but_busy_hands_do_not_start() -> None:
    driver = calculator()
    host, desktop, *_ = make(driver)
    confirm = host.scopes[0].confirm

    async def clicked(*args: Any, **kwargs: Any) -> Any:
        desktop.tick += 1
        return await confirm(*args, **kwargs)

    host.scopes[0].confirm = clicked
    assert (await act(host, "Calculator", ("click", 0))).ok

    async def busy() -> Any:
        desktop.tick += 1
        return desktop.tick, (0, 0)

    desktop.owner_input = busy  # type: ignore[method-assign]
    result = await act(host, "Calculator", ("click", 1))
    assert "hands were busy" in result.text and len(driver.calls) == 1


# ---- off by default ------------------------------------------------------------------------


def test_the_trial_is_off_unless_its_python_exists() -> None:
    from swift.backend.__main__ import _make_screen
    from swift.settings import DesktopSettings, Settings

    assert Settings().desktop.screen_control_python == "" and _make_screen(Settings(), FakeDesktop()) is None
    gone = Settings(desktop=DesktopSettings(screen_control_python="C:/nowhere/python.exe"))
    assert _make_screen(gone, FakeDesktop()) is None
    assert not {t.name for t in ALL_TOOLS} & {t.name for t in SCREEN_TOOLS}


async def test_the_helper_answers_dies_when_killed_and_starts_again(tmp_path: Any) -> None:
    """The real process and pipe with a stand-in ``cua_driver``; nothing on the screen."""
    import sys

    from swift.screen import driver as d

    fake = tmp_path / "host.py"
    fake.write_text("import json,sys,time\nfor l in sys.stdin:\n r=json.loads(l)\n if r['op']=='hang': time.sleep(60)\n"
                    " print(json.dumps({'ok':True,'op':r['op']}),flush=True)\n")
    helper = d.HelperDriver(sys.executable)
    real = d.__file__
    try:
        d.__file__ = str(tmp_path / "driver.py")
        await helper.start()
        early = helper._proc
        await helper.start()
        assert early is not None and helper._proc is early
        assert (await helper.call("windows"))["op"] == "windows" and helper._proc is early
        hung = asyncio.create_task(helper.call("hang"))
        await asyncio.sleep(0.05)
        proc = helper._proc
        hung.cancel()
        with pytest.raises(asyncio.CancelledError):
            await hung
        assert proc is not None and await asyncio.wait_for(proc.wait(), 3) != 0
        assert (await helper.call("read"))["op"] == "read"
    finally:
        d.__file__ = real
        last = helper._proc
        helper.kill()
        if last is not None:
            await last.wait()
            await asyncio.sleep(0.05)  # its pipes close on the loop
