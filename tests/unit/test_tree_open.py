"""B13: a file tree's Open / Show in folder act only on what the file system has under a folder Swift verified
(files.py), never on the worker's words. Nothing real is opened: the openers are fakes."""

from __future__ import annotations

import ctypes
import stat
from pathlib import Path
from typing import Any, ClassVar

import pytest

from swift import files, folders, frames, shapes
from swift.executors.claude_code import ClaudeCodeExecutor, _list_folder, _Run, _show_result
from swift.executors.claude_mapping import Outcome
from swift.executors.read_scope import ReadScope
from swift.routing.local import LocalOpener
from swift.settings import Settings


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, Path]]:
    done: list[tuple[str, Path]] = []
    monkeypatch.setattr(files, "OPENERS", {"open": lambda p: done.append(("open", p)), "reveal": lambda p: done.append(("reveal", p))})
    monkeypatch.setattr(files, "_VERIFIED", [])
    return done


def _tree(tmp_path: Path) -> dict[str, Any]:
    (tmp_path / "2026").mkdir(exist_ok=True)
    (tmp_path / "2026" / "beach.jpg").write_bytes(b"x")
    (tmp_path / "setup.exe").write_bytes(b"x")
    shape, problems = shapes.check({"shape": "tree", "root": str(tmp_path), "entries": [
        {"name": "2026", "folder": True, "entries": [{"name": "beach.jpg"}, {"name": "made-up.jpg"}]},
        {"name": "setup.exe"}, {"name": "..\\..\\outside.txt"}]})
    assert not problems and shape is not None
    return shape


def test_rows_are_found_only_where_the_file_system_has_them(tmp_path: Path, opened: list[Any]) -> None:
    tree = files.verify_tree(_tree(tmp_path), lambda _: "read")
    assert tree["root"] == str(tmp_path.resolve())
    year, exe, outside = tree["entries"]
    assert year["found"] and [e["found"] for e in year["entries"]] == [True, False]  # the worker's made-up name: no
    assert exe["found"] and outside["found"] is False


def test_a_root_outside_the_read_folders_or_not_there_gives_no_actions(tmp_path: Path, opened: list[Any]) -> None:
    assert "root" not in files.verify_tree(_tree(tmp_path), lambda _: "ask")
    assert "root" not in files.verify_tree({**_tree(tmp_path), "root": str(tmp_path / "nope")}, lambda _: "read")
    assert "root" not in files.verify_tree({**_tree(tmp_path), "root": "relative\\folder"}, lambda _: "read")


async def test_open_acts_only_under_a_verified_folder_and_never_runs_code(tmp_path: Path, opened: list[Any]) -> None:
    files.verify_tree(_tree(tmp_path), lambda _: "read")
    handle = frames.HANDLERS["tree.open"]
    await handle(None, {"path": str(tmp_path / "2026" / "beach.jpg"), "how": "open"})
    await handle(None, {"path": str(tmp_path / "setup.exe"), "how": "open"})  # code: shown in its folder instead
    await handle(None, {"path": str(tmp_path / "2026"), "how": "reveal"})
    await handle(None, {"path": str(tmp_path.parent), "how": "open"})  # above the verified folder: refused
    await handle(None, {"path": str(tmp_path / "gone.txt"), "how": "open"})  # not there: refused
    await handle(None, {"path": str(tmp_path / "2026" / ".." / ".." / "x"), "how": "open"})
    assert [(how, p.name) for how, p in opened] == [("open", "beach.jpg"), ("reveal", "setup.exe"), ("reveal", "2026")]


async def test_nothing_is_opened_before_swift_has_verified_a_folder(tmp_path: Path, opened: list[Any]) -> None:
    (tmp_path / "a.txt").write_text("x")
    await frames.HANDLERS["tree.open"](None, {"path": str(tmp_path / "a.txt"), "how": "open"})
    assert opened == []


async def test_a_workers_tree_with_a_verified_root_reaches_the_done_card(tmp_path: Path, opened: list[Any]) -> None:
    """The whole way: the check, the root, the size and the result's details. ``found`` is Swift's own field, and
    sizing the tree through the worker's strict model refused it, so the run ended with no answer (TREE-01)."""
    (tmp_path / "Photos").mkdir()
    (tmp_path / "Photos" / "beach.jpg").write_bytes(b"x")
    run = _Run()
    said = await _show_result(run, {"shape": "tree", "root": str(tmp_path), "entries": [
        {"name": "Photos", "folder": True, "entries": [{"name": "beach.jpg"}]}]}, ReadScope([str(tmp_path)]), None)
    assert "Swift will show this" in said
    details = ClaudeCodeExecutor._final(run, Outcome("done", "In Photos."), None).details
    assert details is not None and details["kind"] == "tree" and details["entries"][0]["entries"][0]["found"]


# ---- list_folder: the tree Swift lists itself -----------------------------------


def _reads(tmp_path: Path) -> ReadScope:
    for name in ("Downloads", "Documents/Taxes", "Elsewhere"):
        (tmp_path / name).mkdir(parents=True)
    (tmp_path / "Downloads" / "song.mp3").write_bytes(b"x" * 2_500_000)
    (tmp_path / "Downloads" / "Old").mkdir()
    (tmp_path / "Downloads" / ".env").write_bytes(b"secret")
    (tmp_path / "Downloads" / f"a{chr(0x202E)}gpj.exe").write_bytes(b"x")  # a name that reads as another: no row
    hidden = tmp_path / "Downloads" / "desktop.ini"
    hidden.write_bytes(b"x")
    ctypes.windll.kernel32.SetFileAttributesW(str(hidden), stat.FILE_ATTRIBUTE_HIDDEN)
    (tmp_path / "Elsewhere" / "private.txt").write_bytes(b"x")
    return ReadScope([str(tmp_path / "Documents"), str(tmp_path / "Downloads")], home=str(tmp_path))


async def test_list_folder_shows_what_is_on_disk_and_says_swift_listed_it(tmp_path: Path, opened: list[Any]) -> None:
    run = _Run()
    said = await _list_folder(run, {"folder": "downloads", "show": True}, _reads(tmp_path))  # a read folder, by its name
    assert run.shape is not None
    assert run.shape["root"] == str((tmp_path / "Downloads").resolve()) and run.shape["title"] == "Downloads"
    assert [(e["name"], e["folder"], e.get("meta")) for e in run.shape["entries"]] == [
        ("Old", True, None), ("song.mp3", False, "2.4 MB")]
    assert all(e["found"] for e in run.shape["entries"])  # every row can be opened: it is on the disk
    assert shapes.details(run.shape)["by"] == "swift"
    assert "song.mp3 (2.4 MB)" in said and ".env" not in said  # the worker can answer from it, never from a secret


@pytest.mark.parametrize("folder", ["Elsewhere", "{tmp}/Elsewhere", "Downloads/../Elsewhere", "Downloads/nope", "", None, 5])
async def test_list_folder_lists_only_the_read_folders(tmp_path: Path, opened: list[Any], folder: Any) -> None:
    reads, run = _reads(tmp_path), _Run()
    asked = folder.replace("{tmp}", str(tmp_path)) if isinstance(folder, str) else folder
    assert "Swift can list only" in await _list_folder(run, {"folder": asked, "show": True}, reads)
    assert run.shape is None and not files._VERIFIED


async def test_list_folder_goes_into_a_folder_and_says_when_it_is_empty(tmp_path: Path, opened: list[Any]) -> None:
    reads, run = _reads(tmp_path), _Run()
    assert "empty" in await _list_folder(run, {"folder": "Documents/Taxes", "show": True}, reads) and run.shape is None
    (tmp_path / "Documents" / "Taxes" / "2026.pdf").write_bytes(b"x")
    await _list_folder(run, {"folder": str(tmp_path / "Documents" / "Taxes"), "show": True}, reads)
    assert run.shape is not None and [e["name"] for e in run.shape["entries"]] == ["2026.pdf"]


async def test_a_listing_for_another_step_is_not_put_on_the_card(tmp_path: Path, opened: list[Any]) -> None:
    """"Compare the two notes in my documents": the list is a step, so it neither shows nor replaces the answer."""
    reads, run = _reads(tmp_path), _Run()
    said = await _list_folder(run, {"folder": "Downloads", "show": False}, reads)
    assert "song.mp3" in said and "Swift will show" not in said and run.shape is None
    await _show_result(run, {"shape": "mindmap", "root": "r", "children": [{"label": "a"}]}, reads, None)
    await _list_folder(run, {"folder": "Downloads", "show": False}, reads)
    assert run.shape is not None and run.shape["shape"] == "mindmap"


@pytest.mark.parametrize(("said", "name"), [
    ("show me files in downloads", "downloads"), ("What in my documents folder?", "documents folder"),
    ("Hey Swift, what's in my documents folder", "documents folder"), ("list the files in my documents.", "documents"),
    ("what files are in my downloads", "downloads"), ("show me my downloads folder", "downloads folder"),
    ("how big is my downloads folder", None), ("tidy my downloads folder", None), ("open my downloads folder", None),
    ("delete the files in downloads", None), ("how many files are in my documents folder", None),
])
def test_only_a_request_to_see_a_folder_names_one(said: str, name: str | None) -> None:
    assert folders.asked(said) == name


async def test_swift_answers_only_for_a_folder_it_knows_and_may_read(tmp_path: Path, opened: list[Any]) -> None:
    class Session:
        opener = LocalOpener(Settings())
        kept: ClassVar[list[str]] = []

        def _local_answer(self, _record: Any, _request: str, said: str, _moment: Any) -> None:
            self.kept.append(said)

    session, opener, record = Session(), Session.opener, {}
    opener.folders.update(downloads=str(tmp_path / "Downloads"), elsewhere=str(tmp_path / "Elsewhere"))
    opener.projects["notes"] = str(tmp_path / "Downloads")
    assert await folders.show(session, "show me files in downloads", record) is None  # no read scope: the worker's
    opener.reads = _reads(tmp_path)
    for other in ("what's in the fridge", "what's on my calendar", "show me files in elsewhere", "what's in notes",
                  "what's in my downloads and which file is the biggest", "what's in my downloads folder about taxes"):
        assert await folders.show(session, other, record) is None, other
    assert record == {} and session.kept == []
    said, details = await folders.show(session, "what's in my download folder", record) or ("", None)
    assert said == "Downloads has 1 folder and 1 file." and details is not None and details["kind"] == "tree"
    assert record == {"route": "local", "action": "folder"} and session.kept == [said]  # a follow-up goes on with it
    assert (await folders.show(session, "what's in the notes project", record) or ("", None))[1] is not None


async def test_a_long_folder_says_how_much_of_it_is_shown(tmp_path: Path, opened: list[Any]) -> None:
    reads, run = _reads(tmp_path), _Run()
    for i in range(70):
        (tmp_path / "Documents" / f"f{i:02}.txt").write_bytes(b"x")
    said = await _list_folder(run, {"folder": "Documents", "show": True}, reads)
    assert run.shape is not None and run.shape["title"] == "Documents: 60 of 71" and "holds 71 items" in said


def test_the_worker_cannot_say_swift_listed_its_tree() -> None:
    assert shapes.check({"shape": "tree", "by": "swift", "entries": [{"name": "a"}]})[0] is None
    shape, _ = shapes.check({"shape": "tree", "entries": [{"name": "a"}]})
    assert shape is not None and shapes.details(shape)["by"] == "worker"
