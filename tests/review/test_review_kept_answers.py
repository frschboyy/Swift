"""Independent review (kept answers, ADR-022, ANS-01 to ANS-03): reproductions. An xfail(strict) is an open finding
in docs/audit/findings.yaml; it turns red when the fix lands, so remove the mark then."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "unit"))
from test_clear_answers import reply, tray  # noqa: E402
from test_kept_session import boot, path, saved, worked  # noqa: E402,F401 (path is a fixture)
from test_runs import say  # noqa: E402
from virtual_clock import VIRTUAL, event_loop_policy, one_clock  # noqa: E402,F401 (fixtures)

pytestmark = VIRTUAL


async def test_a_cleared_request_that_had_left_the_screen_is_never_named_again(path):  # noqa: F811
    t = boot(path)
    session, out, _, stt = t
    run = worked(session, 1)  # Gone.append: as _forget_row moves a finished row off screen
    run.title = "research the history of tea"
    await session._send_stack()
    assert len(saved(path)) == 1
    assert await reply(t, await tray(t), "approve") == "Cleared 1 kept answer."
    before = len(out.messages)
    await say(session, stt, "Hey Swift, stop the tea one")
    await asyncio.sleep(0.5)
    # Nothing is named by those words any more, so they go on as a request of their own, as for any unknown name.
    said = [str(m.data) for m in out.messages[before:]]
    assert said and not any("history of tea" in s for s in said), said


async def test_the_clear_card_shows_the_set_aside_file_it_deletes(path):  # noqa: F811
    t = boot(path)
    worked(t[0], 1)
    await t[0]._send_stack()
    bad = path.parent / "answers.json.bad"
    bad.write_text('{"version": 1, "answers": [ ... fifty earlier answers, unreadable', encoding="utf-8")
    rid = await tray(t)
    card = t[1].last("confirm.request")
    assert rid and card["title"] == "Delete 1 kept answer?"
    await reply(t, rid, "approve")
    assert not bad.exists()  # deleted under that approval
    assert "set aside" in card["detail"] or "couldn't be read" in card["detail"], card["detail"]


async def test_a_file_set_aside_while_the_clear_card_waits_voids_it(path):  # noqa: F811
    t = boot(path)
    worked(t[0], 1)
    await t[0]._send_stack()
    rid = await tray(t)
    bad = path.parent / "answers.json.bad"
    bad.write_text("earlier answers", encoding="utf-8")  # not on the card, so not under its approval
    assert await reply(t, rid, "approve") == "They changed while the card was up, so nothing was deleted. Ask again."
    assert bad.exists()
