"""The kept answers' file (ADR-022): what may be in it, its limits, and that nothing in it can stop Swift starting.
Which answers are kept, and what a restart shows: ``test_kept_session.py``, on the real ``Session``."""

import ast
import json
import os
import time
from pathlib import Path

import pytest

import swift.kept_answers as kept_answers
from swift.kept_answers import DAY_MS, MAX_FILE, MAX_PINS, MAX_RECENT, MAX_SUMMARY, KeptAnswers, entry_of, prune

NOW = int(time.time() * 1000)
DONE = {"status": "done", "summary": "s"}


def entry(n: int = 1, *, age_days: float = 0, pinned: bool = False, **data):
    e = entry_of(f"kept-{n}", f"request {n}", f"words {n}", int(NOW - age_days * DAY_MS) - n, {**DONE, **data})
    assert e is not None
    return {**e, "pinned": pinned}


def write(path: Path, *entries, **extra) -> None:
    path.write_text(json.dumps({"version": 1, "answers": list(entries), **extra}), encoding="utf-8")


def saved(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["answers"] if path.exists() else []


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "answers.json"


# ---- what an entry holds ------------------------------------------------------------------------


def test_only_a_done_answer_and_only_its_words():
    assert entry_of("kept-1", "t", "w", 1, {"status": "error", "summary": "x"}) is None
    assert entry_of("kept-1", "t", "w", 1, {"status": "cancelled", "summary": "x"}) is None
    assert entry_of("kept-1", "t", "w", 1, {"status": "done", "summary": "  "}) is None
    e = entry_of("kept-1", "t", "w", 1, {**DONE, "agent": {"name": "w"}, "note": "n", "artifact": "draft", "origin": "away"})
    assert e is not None and e["answer"] == DONE  # no worker label, aside, artifact or origin


def test_long_details_go_whole_and_the_entry_says_so():
    e = entry_of("kept-1", "t" * 999, "w" * 999, 1, {**DONE, "summary": "s" * 9000, "details": {"kind": "text", "text": "y" * 16_000}})
    assert e is not None and "details" not in e["answer"] and e["answer"]["cut"] is True
    assert (len(e["answer"]["summary"]), len(e["title"]), len(e["words"])) == (MAX_SUMMARY, 200, 500)


@pytest.mark.parametrize("details", [
    "a string", ["x"], {"kind": "text"}, {"kind": "text", "text": 3}, {"kind": "script", "text": "x"}, {"kind": ["text"]},
    {"kind": "tree", "entries": "x"}, {"kind": "tree", "entries": [3]}, {"kind": "compare", "items": ["a"], "rows": []},
    {"kind": "diagram", "source": "flowchart TD\n click A href \"https://x\""},
    {"kind": "preview", "path": "C:\\a.pdf", "title": "a", "file_type": "pdf", "by": "swift", "size": "card", "excerpt": "the owner's file"},
])
def test_malformed_details_and_previews_are_not_kept(details):
    e = entry_of("kept-1", "t", "w", 1, {**DONE, "details": details})
    assert e is not None and "details" not in e["answer"]


def test_a_shape_comes_back_as_it_was_and_a_tree_as_names_only():
    compare = {"kind": "compare", "items": ["a", "b"], "rows": [{"label": "cost", "values": ["1", "2"]}], "pick": 0, "by": "worker",
               "size": "card", "text": "the rest"}
    e = entry_of("kept-1", "t", "w", 1, {**DONE, "details": compare})
    assert e is not None and e["answer"]["details"] == compare
    tree = {"kind": "tree", "root": "C:\\docs", "entries": [{"name": "d", "folder": True, "open": True, "found": True,
            "entries": [{"name": "a.txt", "folder": False, "open": False, "found": True, "entries": []}]}], "by": "worker", "size": "card"}
    e = entry_of("kept-1", "t", "w", 1, {**DONE, "details": tree})
    assert e is not None
    text = json.dumps(e["answer"]["details"])
    assert "a.txt" in text and "found" not in text and "docs" not in text  # a dead Open button isn't kept, nor its path


# ---- limits ---------------------------------------------------------------------------------------


def test_age_and_count_limits_and_the_owners_order_of_pins():
    many = [entry(100 + i) for i in range(MAX_RECENT + 5)]
    pins = [entry(i, age_days=80 - i, pinned=True) for i in range(MAX_PINS + 3)]
    out = prune([*pins, entry(99, age_days=8), *many], 7)
    assert [e["id"] for e in out[:MAX_PINS]] == [e["id"] for e in pins[:MAX_PINS]]  # never by age, always in order
    assert [e["id"] for e in out[MAX_PINS:]] == [e["id"] for e in many[:MAX_RECENT]]  # newest first, none too old


def test_the_file_is_never_over_its_cap_and_every_pin_fits(path):
    big = {"summary": "\x01" * MAX_SUMMARY, "caveat": "\x01" * 500, "details": {"kind": "text", "text": "\U0001f600" * 3900}}
    pins = [entry(i, pinned=True, **big) for i in range(MAX_PINS)]
    store = KeptAnswers(path)
    assert all("details" in e["answer"] for e in pins)
    assert store.save([*pins, *(entry(100 + i, **big) for i in range(MAX_RECENT))])
    assert path.stat().st_size <= MAX_FILE
    assert sum(e["pinned"] for e in saved(path)) == MAX_PINS
    assert len(KeptAnswers(path).load()) == len(saved(path))


# ---- starting -------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "{not json", "[" * 200_000, "[]", "3", json.dumps({"version": 99, "answers": []}), json.dumps({"version": 1, "answers": "x"}),
    json.dumps({"version": 1, "answers": {}}), json.dumps({"version": 1, "answers": [], "pad": "x" * 3_000_000}), "\x00\x01", '"\\ud83d',
], ids=range(10))
def test_a_corrupt_wrong_or_oversized_file_is_set_aside_and_swift_starts_with_none(path, text):
    path.write_text(text, encoding="utf-8")
    assert KeptAnswers(path).load() == []
    assert (path.parent / "answers.json.bad").exists() and not path.exists()


def test_a_file_set_aside_has_its_days_from_then(path):
    path.write_text("{corrupt", encoding="utf-8")
    old = time.time() - 30 * 86400
    os.utime(path, (old, old))
    store = KeptAnswers(path)
    store.load()
    store.tidy()
    assert (path.parent / "answers.json.bad").exists()


def test_a_file_that_cant_be_read_or_set_aside_is_never_written_over(path, monkeypatch):
    write(path, entry(1, pinned=True))
    store = KeptAnswers(path)

    def no(*a, **k):
        raise PermissionError("SECRET")

    with monkeypatch.context() as m:
        m.setattr(Path, "read_text", lambda *a, **k: "{corrupt")
        m.setattr(os, "replace", no)
        assert store.load() == [] and store.unread
    assert store.save([entry(2)]) is False and [e["id"] for e in saved(path)] == ["kept-1"]
    assert [e["id"] for e in store.load()] == ["kept-1"] and not store.unread


def test_an_unpinned_answer_counts_its_days_from_the_unpin(path):
    old = {**entry(1, age_days=60), "since_ms": NOW}
    KeptAnswers(path).save([old, *(entry(100 + i) for i in range(MAX_RECENT))])
    assert "kept-1" in [e["id"] for e in saved(path)]


def test_keep_days_zero_deletes_a_file_it_couldnt_at_start(path, monkeypatch):
    write(path, entry())
    store = KeptAnswers(path, 0)
    with monkeypatch.context() as m:
        m.setattr(Path, "unlink", lambda *a, **k: (_ for _ in ()).throw(PermissionError("SECRET")))
        store.load()
    assert path.exists()
    store.tidy()
    assert not path.exists()
    write(path, entry())
    assert store.delete([entry(2)]) and not path.exists()


def test_bytes_that_are_not_text_are_set_aside(path):
    path.write_bytes(b"\xff\xfe\xff")
    assert KeptAnswers(path).load() == [] and not path.exists()


def test_a_missing_file_is_empty_and_an_unreadable_one_never_stops_the_start(path, monkeypatch):
    assert KeptAnswers(path).load() == []
    write(path, entry())

    def no(*a, **k):
        raise PermissionError("SECRET")

    monkeypatch.setattr(Path, "read_text", no)
    monkeypatch.setattr(os, "replace", no)
    assert KeptAnswers(path).load() == []


def test_hostile_entries_are_dropped_or_clamped_one_by_one(path):
    good = entry(5)
    raw = [3, "x", None, {"id": 3}, {"id": "kept-a"}, {**good, "id": "a-1"}, {**good, "started_ms": True}, {**good, "started_ms": "1"},
           {**good, "id": "kept-neg", "started_ms": -(10**15), "pinned": True}, {**good, "answer": "x"}, {**good, "answer": {"status": "done"}},
           {**good, "answer": {"status": "error", "summary": "x"}}, good, good,
           {**good, "id": "kept-9", "started_ms": 10**30, "since_ms": 10**30, "pinned": "yes", "title": 3, "words": ["x"],
            "answer": {**DONE, "agent": {"name": "x"}, "artifact": "a", "origin": "away", "note": "n", "type": "x", "details": "bad"}}]
    write(path, *raw)
    out = KeptAnswers(path).load()
    assert sorted(e["id"] for e in out) == ["kept-5", "kept-9"]
    odd = next(e for e in out if e["id"] == "kept-9")
    assert odd["started_ms"] <= int(time.time() * 1000) and odd["since_ms"] <= int(time.time() * 1000)  # never in the future
    assert odd["pinned"] is False and odd["title"] == "" and odd["words"] == ""
    assert odd["answer"] == {**DONE, "cut": True}  # unknown fields never reach the card
    assert saved(path) == out  # and what isn't Swift's leaves the disk


def test_what_is_too_old_leaves_the_disk_at_start(path):
    write(path, entry(1, age_days=8, summary="SECRET"), entry(2, age_days=8, pinned=True))
    assert [e["id"] for e in KeptAnswers(path).load()] == ["kept-2"]
    assert "SECRET" not in path.read_text(encoding="utf-8")


def test_keep_days_zero_deletes_the_file_and_writes_none(path):
    write(path, entry())
    (path.parent / "answers.json.bad").write_text("x")
    store = KeptAnswers(path, 0)
    assert store.load() == [] and store.save([entry()])
    assert list(path.parent.iterdir()) == []


def test_leftovers_go_a_half_written_file_at_start_a_set_aside_one_after_keep_days(path):
    tmp, bad = path.parent / "answers.json.tmp", path.parent / "answers.json.bad"
    tmp.write_text("SECRET")
    bad.write_text("SECRET")
    KeptAnswers(path).load()
    assert not tmp.exists() and bad.exists()  # set aside, so it can still be looked at
    old = time.time() - 8 * 86400
    os.utime(bad, (old, old))
    KeptAnswers(path).load()
    assert not bad.exists()


# ---- writing --------------------------------------------------------------------------------------


def test_a_lone_surrogate_is_written_as_a_question_mark(path):
    store = KeptAnswers(path)
    assert store.save([entry(summary="half \ud83d pair", details={"kind": "list", "items": ["\ud83d"]})])
    assert saved(path)[0]["answer"]["summary"] == "half ? pair"


def test_a_failed_write_keeps_the_old_file_leaves_no_leftover_and_is_tried_again(path, monkeypatch):
    store = KeptAnswers(path)
    assert store.save([entry(1)])
    before = path.read_text(encoding="utf-8")

    def no(*a, **k):
        raise PermissionError("SECRET")

    with monkeypatch.context() as m:
        m.setattr(os, "replace", no)
        assert store.save([entry(1), entry(2)]) is False
    assert path.read_text(encoding="utf-8") == before and [p.name for p in path.parent.iterdir()] == ["answers.json"]
    assert store.save([entry(1), entry(2)]) and len(saved(path)) == 2  # the same request, tried again


def test_nothing_is_written_when_nothing_changed(path, monkeypatch):
    store = KeptAnswers(path)
    store.save([entry(1)])
    monkeypatch.setattr(os, "replace", lambda *a: pytest.fail("written again"))
    assert store.save([entry(1)])


def test_no_entries_no_file_and_a_failed_delete_is_never_called_done(path, monkeypatch):
    store = KeptAnswers(path)
    store.save([entry(1)])

    def no(*a, **k):
        raise PermissionError("SECRET")

    with monkeypatch.context() as m:
        m.setattr(Path, "unlink", no)
        assert store.save([]) is False and store.delete() is False
    assert path.exists()
    assert store.save([]) and not path.exists()


def test_delete_leaves_only_what_it_is_told_and_nothing_set_aside(path):
    store = KeptAnswers(path)
    store.save([entry(1), entry(2)])
    (path.parent / "answers.json.bad").write_text("SECRET")
    assert store.delete([entry(2)])
    assert [e["id"] for e in saved(path)] == ["kept-2"] and [p.name for p in path.parent.iterdir()] == ["answers.json"]
    assert store.delete() and list(path.parent.iterdir()) == []


# ---- rules ----------------------------------------------------------------------------------------


def test_the_module_can_only_display():
    """It imports nothing that approves, sends, opens or remembers: only the check a shape comes in by (ADR-022)."""
    tree = ast.parse(Path(kept_answers.__file__).read_text(encoding="utf-8"))
    names = {f"{n.module}.{a.name}" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    names |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert {n for n in names if n.startswith("swift")} == {"swift.shapes"}
