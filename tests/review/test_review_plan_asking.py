"""Independent review (plan card, ask-about-everything): reproductions. Each xfail(strict) is an open finding in
docs/audit/findings.yaml; it turns red when the fix lands, so remove the mark then."""
from __future__ import annotations

from swift import asking, memory
from swift.memory import Store


def _on(tmp_path):
    store = Store(tmp_path)
    asking.answer(store, "ask_all", "ask me about everything", "r1", "voice")
    assert asking.is_on(store)
    return store


import pytest


@pytest.mark.xfail(strict=True, reason="ASK-01: typed forget removes the setting")
@pytest.mark.parametrize("phrase", ["forget ask me about everything", "forget everything", "forget about everything"])
def test_typed_forget_cannot_turn_it_off(tmp_path, phrase):
    store = _on(tmp_path)
    memory.answer(store, phrase, "typed", "r2")  # FINDING ASK-01: _matching() finds the setting's record
    assert asking.is_on(store), f"typed '{phrase}' turned off ask-me-about-everything"


# ---- plan card -------------------------------------------------------------------------------------------------
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "unit"))
from test_b2_step_grant import _asks, _executor  # noqa: E402

from swift.executors.claude_mapping import WRITE_MAX  # noqa: E402


async def _plan(ex, run, steps, approve=True, between=None):
    proposing = asyncio.create_task(ex._propose_plan(run, "cc-1", {"steps": steps}))
    card = await asyncio.wait_for(run.queue.get(), 5)
    if between:
        between()
    await ex.reply(card.request_id, approve)
    return card, await asyncio.wait_for(proposing, 5)


@pytest.mark.xfail(strict=True, reason="PLAN-03/PLAN-05: no cap on a plan card's commands")
async def test_plan_card_is_as_short_as_any_other_card_can_be_read(tmp_path):
    """PLAN-05: a single file-change card over WRITE_MAX is refused (X-17); a plan card has no cap on its commands."""
    ex, run = _executor(tmp_path)
    steps = [{"step": f"Step {i}.", "commands": [f"git add file{i}_{j}.txt" + " " * 0 for j in range(150)]} for i in range(8)]
    card, _ = await _plan(ex, run, steps)
    assert len(card.detail) <= WRITE_MAX, f"the card the owner approves is {len(card.detail)} characters long"


async def test_turned_on_while_the_plan_card_is_open_the_yes_covers_nothing(tmp_path):
    ex, run = _executor(tmp_path)
    flag = {"on": False}
    ex.ask_everything = lambda: flag["on"]
    steps = [{"step": "Make it.", "commands": ["mkdir a"]}, {"step": "Add it.", "commands": ["git add a"]}]
    await _plan(ex, run, steps, between=lambda: flag.update(on=True))
    assert await _asks(ex, run, "mkdir a"), "a plan approved after 'ask me about everything' still covered a command"


def test_unreadable_setting_counts_as_on(tmp_path):
    for junk in (b"", b"\xff\xfe\x00", b"---\n---\n", b"---\nsource: x\n---\nbody", b"not a record"):
        (tmp_path / "asking-everything.md").write_bytes(junk)
        assert asking.is_on(Store(tmp_path)), junk
