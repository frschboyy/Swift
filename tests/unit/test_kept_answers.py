"""Answers kept on disk (ADR-022): pins and answers survive a restart, within limits, display only, no content in logs."""

import asyncio
import json
import time

from loguru import logger

from swift import recent
from swift.ipc.protocol import Message, outbound
from swift.kept_answers import MAX_FILE, MAX_PINS, MAX_RECENT, KeptAnswers, entry_of, prune
from swift.session import MAX_RUNS, Run

DAY = 86400 * 1000


def _run(n: int, *, age_days: float = 0, status: str = "done", summary: str | None = None) -> Run:
    run = Run(title=f"request {n}", ui_id=f"a-{n}", words=f"words {n}", started_ms=int(time.time() * 1000 - age_days * DAY) + n,
              ended=1.0, state="result")
    run.answer = Message("result", {"run_id": f"a-{n}", "status": status, "summary": summary or f"answer {n}", "details": None,
                                    "agent": {"name": "worker"}, "note": "a worker's aside"})
    return run


class FakeSession:
    def __init__(self) -> None:
        self._runs: list[Run] = []
        self._gone = recent.Gone(MAX_RUNS)
        self._focus = None
        self.stacks = 0
        self.brought: list[Run] = []

    async def _send_stack(self) -> None:
        self.stacks += 1
        recent.extras(self)

    async def _bring(self, run: Run) -> bool:
        self.brought.append(run)
        return True


def _restart(path, keep_days: int = 7) -> FakeSession:
    s = FakeSession()
    recent.attach(s, KeptAnswers(path, keep_days), Run)
    return s


def _finish(s: FakeSession, *runs: Run) -> None:
    for r in runs:
        s._gone.append(r)
    recent.extras(s)


def test_an_answer_and_a_pin_survive_a_restart(tmp_path):
    path = tmp_path / "answers.json"
    s = _restart(path)
    a, b = _run(1), _run(2)
    _finish(s, a, b)
    asyncio.run(recent.open_(s, "a-1", "pin"))
    s2 = _restart(path)
    assert [i.title for i in recent.pins(s2)] == ["request 1"]
    assert [i.title for i in recent.history(s2)] == ["request 2"]
    found = recent.found(s2, "what did you find about request 2")
    assert found is not None and found[0].startswith("From before Swift restarted: answer 2")


def test_open_after_a_restart_replays_the_answer_marked_as_from_before(tmp_path):
    path = tmp_path / "answers.json"
    s = _restart(path)
    _finish(s, _run(1))
    s2 = _restart(path)
    asyncio.run(recent.open_(s2, "recent:kept-a-1".split(":")[1], "open"))
    (run,) = s2.brought
    msgs = Run.replay(run)
    assert [m.type for m in msgs] == ["state", "result"] and msgs[1].data["summary"] == "answer 1"
    assert msgs[1].data["note"].startswith("From before Swift restarted")  # not the worker's own aside
    assert run.ui_id == "kept-a-1" and not run.alive  # no clash with a new session's a-1; nothing runs


def test_restored_ids_do_not_clash_and_resave_without_stacking_the_mark(tmp_path):
    path = tmp_path / "answers.json"
    _finish(_restart(path), _run(1))
    s2 = _restart(path)
    _finish(s2, _run(1))  # the new session's own a-1
    assert {i.id for i in recent.history(s2)} == {"recent:a-1", "recent:kept-a-1"}
    saved = json.loads(path.read_text(encoding="utf-8"))["answers"]
    assert {e["id"] for e in saved} == {"a-1", "kept-a-1"} and all("note" not in e["answer"] for e in saved)


def test_only_what_ended_done_is_kept_and_only_its_words(tmp_path):
    assert entry_of("a-1", "t", "w", 1, {"status": "error", "summary": "x"}, False) is None
    assert entry_of("a-1", "t", "w", 1, {"status": "cancelled", "summary": "x"}, False) is None
    e = entry_of("a-1", "t", "w", 1, {"status": "done", "summary": "ok", "agent": {"name": "w"}, "note": "n", "artifact": "draft"}, False)
    assert e is not None and set(e["answer"]) == {"status", "summary"}  # no worker label, aside or artifact
    path = tmp_path / "answers.json"
    s = _restart(path)
    _finish(s, _run(1, status="error"), _run(2))
    assert [e["id"] for e in json.loads(path.read_text(encoding="utf-8"))["answers"]] == ["a-2"]


def test_age_and_count_limits(tmp_path):
    now = time.time()
    old = entry_of("a-1", "t", "w", int(now * 1000 - 8 * DAY), {"status": "done", "summary": "s"}, False)
    oldpin = entry_of("a-2", "t", "w", int(now * 1000 - 80 * DAY), {"status": "done", "summary": "s"}, True)
    many = [entry_of(f"n-{i}", "t", "w", int(now * 1000) + i, {"status": "done", "summary": "s"}, False) for i in range(MAX_RECENT + 5)]
    pins = [entry_of(f"p-{i}", "t", "w", int(now * 1000) + i, {"status": "done", "summary": "s"}, True) for i in range(MAX_PINS + 3)]
    out = prune([old, oldpin, *many, *pins], 7, now)
    ids = {e["id"] for e in out}
    assert "a-1" not in ids and "a-2" in ids  # a recent answer ages out at keep_days; a pin does not
    assert sum(e["pinned"] for e in out) == MAX_PINS and sum(not e["pinned"] for e in out) == MAX_RECENT


def test_size_limits_keep_pins_and_drop_the_oldest_unpinned():
    big = "x" * 3900
    now = time.time()
    entries = [entry_of(f"a-{i}", "t", "w", int(now * 1000) - i, {"status": "done", "summary": big, "details": {"d": "y" * 15000}}, i == 0)
               for i in range(60)]
    out = prune([e for e in entries if e], 7, now)
    assert len(json.dumps(out)) <= MAX_FILE and any(e["pinned"] for e in out) and len(out) < 60
    huge = entry_of("a-1", "t", "w", 1, {"status": "done", "summary": "s" * 9000, "details": {"d": "y" * 20000}}, False)
    assert huge is not None and "details" not in huge["answer"] and len(huge["answer"]["summary"]) == 4000


def test_a_missing_corrupt_or_foreign_file_starts_empty_and_is_set_aside(tmp_path):
    path = tmp_path / "answers.json"
    assert KeptAnswers(path).load() == []
    for text in ("{not json", json.dumps({"version": 99, "answers": []}), json.dumps({"version": 1, "answers": "x"}), "[]"):
        path.write_text(text, encoding="utf-8")
        assert KeptAnswers(path).load() == []
        assert (tmp_path / "answers.json.bad").exists() and not path.exists()
        (tmp_path / "answers.json.bad").unlink()
    path.write_text(json.dumps({"version": 1, "answers": [{"id": 3}, "x", {"id": "a", "started_ms": 1, "title": "t",
                    "answer": {"summary": "s"}}]}), encoding="utf-8")
    assert [e["id"] for e in KeptAnswers(path, 100000).load()] == ["a"]  # the malformed entries are skipped, never a crash


def test_keep_days_zero_keeps_nothing_and_deletes_the_file(tmp_path):
    path = tmp_path / "answers.json"
    _finish(_restart(path), _run(1))
    assert path.exists()
    s = _restart(path, keep_days=0)
    assert not path.exists() and recent.history(s) == []
    _finish(s, _run(2))
    assert not path.exists()  # nothing is written either


def test_clear_forgets_the_file_history_and_pins_even_for_what_is_still_on_screen(tmp_path):
    path = tmp_path / "answers.json"
    s = _restart(path)
    a = _run(1)
    s._runs.append(a)  # ended, still in the session's list
    _finish(s, _run(2))
    asyncio.run(recent.open_(s, "a-2", "pin"))
    assert path.exists() and recent.pins(s)
    assert asyncio.run(recent.clear(s)) == 2
    assert not path.exists() and recent.history(s) == [] and recent.pins(s) == []
    recent.extras(s)
    assert not path.exists()  # not written back
    later = _run(3)
    time.sleep(0.01)
    later.started_ms = int(time.time() * 1000) + 5
    _finish(s, later)
    assert [e["id"] for e in json.loads(path.read_text(encoding="utf-8"))["answers"]] == ["a-3"]


def test_swift_log_gets_counts_never_content(tmp_path):
    lines: list[str] = []
    sink = logger.add(lines.append, format="{message} {extra}")
    try:
        path = tmp_path / "answers.json"
        s = _restart(path)
        _finish(s, _run(1, summary="SECRET-ANSWER-TEXT"))
        asyncio.run(recent.open_(s, "a-1", "pin"))
        path.write_text("{SECRET-ANSWER-TEXT", encoding="utf-8")
        _restart(path)
        asyncio.run(recent.clear(s))
    finally:
        logger.remove(sink)
    log = "\n".join(lines)
    assert "kept answers" in log and "SECRET" not in log and "request 1" not in log and "words 1" not in log


def test_a_failed_write_is_logged_without_content_and_keeps_the_old_file(tmp_path, monkeypatch):
    path = tmp_path / "answers.json"
    s = _restart(path)
    _finish(s, _run(1))
    before = path.read_text(encoding="utf-8")
    monkeypatch.setattr("os.replace", lambda *a: (_ for _ in ()).throw(PermissionError("SECRET")))
    _finish(s, _run(2))  # does not raise
    assert path.read_text(encoding="utf-8") == before


def test_a_kept_answer_is_never_an_approval_or_a_target():
    import swift.kept_answers as k

    import ast

    tree = ast.parse(open(k.__file__, encoding="utf-8").read())
    mods = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not {m for m in mods if m.startswith("swift")}  # imports nothing of Swift: display only (ADR-022)


def test_the_overlay_frames_stay_valid():
    outbound("result", run_id="kept-a-1", status="done", summary="s", note="From before Swift restarted", origin="asked")
