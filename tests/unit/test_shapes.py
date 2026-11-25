"""B4: the worker's proposed shape, as Swift checks, sizes and marks it (swift/shapes.py, show_result)."""

from __future__ import annotations

from typing import Any

import jsonschema
import pytest
from claude_agent_sdk.types import AssistantMessage, ToolResultBlock, ToolUseBlock, UserMessage
from loguru import logger

from swift import shapes
from swift.executors.claude_code import ClaudeCodeExecutor, _Run, _show_result
from swift.executors.read_scope import ReadScope
from swift.executors.claude_mapping import Outcome

LAPTOPS: dict[str, Any] = {
    "shape": "compare", "title": "Laptops for travel", "items": ["Zenbook 14", "XPS 13", "Swift Go"],
    "rows": [{"label": "Weight", "values": ["1.2 kg", "1.2 kg", "1.3 kg"]},
             {"label": "Battery", "values": ["15 h", "12 h", "<10 h"]}],
    "pick": 0,
}
READS = ReadScope([])  # what show_result is handed by the executor; only a preview reads it


def test_a_comparison_is_kept_as_sent() -> None:
    shape, problems = shapes.check(LAPTOPS)
    assert problems == [] and shape == LAPTOPS  # "<10 h" isn't markup


@pytest.mark.parametrize("change", [
    {"items": ["Only one"]},
    {"items": ["a", "b", "c", "d", "e"]},
    {"rows": []},
    {"rows": [{"label": f"r{i}", "values": ["1", "2", "3"]} for i in range(13)]},
    {"rows": [{"label": "Weight", "values": ["1.2 kg", "1.2 kg"]}]},  # a value missing
    {"rows": [{"label": "Weight", "values": ["<img src=x onerror=alert(1)>", "1", "2"]}]},
    {"rows": [{"label": "Weight", "values": ["&lt;b&gt;", "1", "2"]}]},
    {"rows": [{"label": "Weight", "values": ["fine‮", "1", "2"]}]},  # a bidi override
    {"rows": [{"label": "", "values": ["1", "2", "3"]}]},
    {"rows": [{"label": "x" * 161, "values": ["1", "2", "3"]}]},
    {"pick": 3}, {"pick": -1}, {"pick": "0"},
    {"shape": "diagram"},
    {"onclick": "x"},  # nothing the schema doesn't name
])
def test_anything_out_of_shape_is_refused_whole(change: dict[str, Any]) -> None:
    shape, problems = shapes.check(LAPTOPS | change)
    assert shape is None and problems


def test_the_reasons_name_fields_never_the_workers_words() -> None:
    secret = "<b>Dr Ada's salary</b>"
    _, problems = shapes.check(LAPTOPS | {"rows": [{"label": secret, "values": ["1", "2", "3"]}]})
    assert problems == ["rows.label:value_error"] and not any("Ada" in p for p in problems)
    assert shapes.check("not a shape")[0] is None and shapes.check(None)[0] is None


def test_swift_sets_the_size_and_the_mark() -> None:
    shape, _ = shapes.check(LAPTOPS | {"by": "swift"})
    assert shape is None  # the worker can't say who made it
    card = shapes.details(shapes.check(LAPTOPS)[0])
    assert card["kind"] == "compare" and card["by"] == "worker" and card["size"] == "card" and "text" not in card
    rows = [{"label": f"r{i}", "values": ["1", "2", "3"]} for i in range(7)]
    assert shapes.details(shapes.check(LAPTOPS | {"rows": rows})[0])["size"] == "expanded"


async def test_the_tool_keeps_a_checked_shape_and_a_done_answer_shows_it() -> None:
    run = _Run()
    assert "Swift will show this" in await _show_result(run, LAPTOPS, READS, None)
    outcome = Outcome("done", "The Zenbook fits travel best.", {"kind": "text", "text": "Prices vary."}, {})
    final = ClaudeCodeExecutor._final(run, outcome, None)
    assert final.status == "done" and final.summary == "The Zenbook fits travel best."
    assert final.details is not None and final.details["kind"] == "compare"
    assert final.details["items"] == LAPTOPS["items"] and final.details["text"] == "Prices vary."  # nothing lost


async def test_a_refused_shape_leaves_the_words() -> None:
    run = _Run()
    await _show_result(run, LAPTOPS, READS, None)
    assert "Answer in words" in await _show_result(run, LAPTOPS | {"pick": 9}, READS, None)  # the earlier one goes too
    outcome = Outcome("done", "Zenbook.", {"kind": "list", "items": ["light"]}, {})
    assert ClaudeCodeExecutor._final(run, outcome, None).details == {"kind": "list", "items": ["light"]}
    # B4 fallback: Swift's one line on why it reads as words, for the session to put on the card as its note.
    assert ClaudeCodeExecutor._final(run, outcome, None).meta["fallback"] == "Shown as words: Swift couldn't check this as a comparison."
    await _show_result(run, LAPTOPS, READS, None)  # a later shape that's kept: no line
    assert "fallback" not in ClaudeCodeExecutor._final(run, outcome, None).meta


async def test_a_shape_never_reaches_an_answer_that_isnt_done() -> None:
    """§7.6: shapes on Done results only, never on a stop, a refusal or a failure."""
    for setup in ("cancelled", "rejected", "error"):
        run = _Run()
        await _show_result(run, LAPTOPS, READS, None)
        if setup == "cancelled":
            run.cancelled = True
        if setup == "rejected":
            run.stopped_by = ("reject", "Edit")
        outcome = Outcome("error", "Failed.", None, {}) if setup == "error" else Outcome("done", "x", None, {})
        assert ClaudeCodeExecutor._final(run, outcome, None).details is None, setup


# ---- diagram: Mermaid source, refused unless it only draws ---------------------------------------------------

FLOW: dict[str, Any] = {"shape": "diagram", "title": "How a request runs",
                        "source": "flowchart LR\n  A[You ask] --> B{Needs an OK?}\n  B -->|yes| C[Card]\n  B -->|no| D[Done]"}


def test_a_diagram_is_kept_as_sent_and_sized_by_swift() -> None:
    shape, problems = shapes.check(FLOW)
    assert problems == [] and shape == FLOW
    card = shapes.details(shape)
    assert card["kind"] == "diagram" and card["by"] == "worker" and card["size"] == "card"
    long = "flowchart TD\n" + "\n".join(f"  N{i} --> N{i + 1}" for i in range(12))
    assert shapes.details(shapes.check(FLOW | {"source": long})[0])["size"] == "expanded"
    seq = "sequenceDiagram\n" + "\n".join(f"  A->>B: step {i}" for i in range(6))  # tall: six messages fill a card
    assert shapes.details(shapes.check(FLOW | {"source": seq})[0])["size"] == "expanded"
    for kind in ["graph TD", "stateDiagram-v2", "classDiagram", "erDiagram", "timeline", "gantt", "quadrantChart",
                 "journey", "sequenceDiagram"]:
        assert shapes.check(FLOW | {"source": f"%% a comment\n{kind}\n  x"})[1] == [], kind
    assert shapes.check(FLOW | {"source": "classDiagram\n  Animal <|-- Duck\n  A --> B : call it"})[1] == []


@pytest.mark.parametrize("source", [
    "pie\n  \"a\" : 1",  # not a kind §4 vetted
    "mindmap\n  root",  # tiny leaves it out; Swift draws mind maps itself
    "architecture-beta\n  service a",
    "---\nconfig:\n  securityLevel: loose\n---\nflowchart LR\n  A --> B",  # front matter
    "%%{init: {'securityLevel': 'loose'}}%%\nflowchart LR\n  A --> B",
    "flowchart LR\n  A --> B\n  click A \"https://example.com\"",
    "flowchart LR\n  A --> B\n  click A call alert(1)",
    "flowchart LR\n  A --> B\n  CLICK A callback",
    "classDiagram\n  class A\n  link A \"x\"",
    "flowchart LR\n  A[\"<img src=x onerror=alert(1)>\"] --> B",
    "flowchart LR\n  A[\"<b>bold</b>\"] --> B",
    "flowchart LR\n  A[\"#lt;script#gt;\"] --> B",
    "flowchart LR\n  A[\"&lt;b&gt;\"] --> B",
    "flowchart LR\n  A --> B\n  style A fill:url(https://x/y.svg)",
    "flowchart LR\n  A --> B\n  classDef red fill:red",
    "flowchart LR\n  A@{ img: \"https://x/p.png\" } --> B",
    "flowchart LR\n  A[see https://example.com] --> B",
    "flowchart LR\n  A[javascript:alert] --> B",
    "flowchart LR\n  A[fine‮] --> B",  # a bidi override
    "flowchart LR\r  A --> B",
    "flowchart LR\n" + "\n".join(f"  N{i} --> N{i + 1}" for i in range(40)),  # 41 lines
    "flowchart LR\n  " + "A --> B " * 400,  # over 3000 characters
    "", "   ", "%% only a comment",
])
def test_a_diagram_that_does_more_than_draw_is_refused_whole(source: str) -> None:
    shape, problems = shapes.check(FLOW | {"source": source})
    assert shape is None and problems == ["source:" + problems[0].split(":", 1)[1]]


def test_a_diagram_takes_nothing_else() -> None:
    for change in ({"source": None}, {"source": ["flowchart"]}, {"items": ["a", "b"]}, {"by": "swift"}):
        assert shapes.check(FLOW | change)[0] is None, change
    assert shapes.check({"shape": ["diagram"]}) == (None, ["shape:unknown"])


# ---- mind map: a small tree of short labels, drawn by Swift's own code ----------------------------------------

PARTY: dict[str, Any] = {"shape": "mindmap", "title": "Party ideas", "root": "Birthday party", "children": [
    {"label": "Games", "children": [{"label": "Treasure hunt", "children": []}, {"label": "Musical chairs", "children": [
        {"label": "Needs a speaker", "children": []}]}]},
    {"label": "Food", "children": [{"label": "Pizza", "children": []}]},
]}


def _tree(depth: int) -> dict[str, Any]:
    """One idea per level, ``depth`` levels deep (built in a loop: a deep one must not overflow here)."""
    node: dict[str, Any] = {"label": "level 1", "children": []}
    for level in range(2, depth + 1):
        node = {"label": f"level {level}", "children": [node]}
    return node


def test_a_mind_map_is_kept_as_sent_and_sized_by_swift() -> None:
    shape, problems = shapes.check(PARTY)
    assert problems == [] and shape == PARTY
    card = shapes.details(shape)
    assert card["kind"] == "mindmap" and card["by"] == "worker" and card["size"] == "card" and card["root"] == "Birthday party"
    assert shapes.check(PARTY | {"children": [{"label": "Games"}]})[0] == PARTY | {"children": [{"label": "Games", "children": []}]}
    thirteen = [{"label": f"Idea {i}"} for i in range(13)]
    assert shapes.details(shapes.check(PARTY | {"children": thirteen})[0])["size"] == "expanded"
    thirty = [{"label": f"Branch {b}", "children": [{"label": f"Idea {b}.{i}"} for i in range(5)]} for b in range(5)]
    assert shapes.check(PARTY | {"children": thirty})[1] == []  # 5 branches + 25 ideas: the limit
    assert shapes.check(PARTY | {"children": [_tree(3)]})[1] == []  # three levels under the root


@pytest.mark.parametrize("change", [
    {"children": []},
    {"children": [_tree(4)]},  # a fourth level
    {"children": [_tree(2000)]},  # far too deep: refused, not a crash
    {"children": [{"label": f"Branch {b}", "children": [{"label": f"Idea {b}.{i}"} for i in range(5)]} for b in range(6)]},  # 36
    {"root": ""}, {"root": "x" * 61},
    {"children": [{"label": "<script>alert(1)</script>"}]},
    {"children": [{"label": "Games", "children": [{"label": "&amp; more"}]}]},
    {"children": [{"label": "line\nbreak"}]},
    {"children": [{"label": "fine​"}]},  # a zero-width space
    {"children": [{"label": ""}]},
    {"children": [{"label": "Games", "colour": "red"}]},
    {"children": ["Games"]},
    {"source": "flowchart LR"},
])
def test_a_mind_map_out_of_shape_is_refused_whole(change: dict[str, Any]) -> None:
    shape, problems = shapes.check(PARTY | change)
    assert shape is None and problems


def test_a_preview_is_a_supported_local_document_and_swift_sets_its_frame() -> None:
    from swift.previews import PreparedPreview

    shape, problems = shapes.check({"shape": "preview", "path": r"C:\Users\owner\Documents\brief.pdf"})
    assert problems == [] and shape == {"shape": "preview", "path": r"C:\Users\owner\Documents\brief.pdf"}
    preview = PreparedPreview(r"C:\Users\owner\Documents\brief.pdf", "brief.pdf", "pdf", "cG5n", 4)
    details = shapes.details(shape, preview=preview)
    assert details == {
        "kind": "preview", "path": preview.path, "title": "brief.pdf", "file_type": "pdf",
        "thumbnail": "cG5n", "pages": 4, "excerpt": None, "by": "swift", "size": "card",
    }


@pytest.mark.parametrize("path", [
    "https://example.test/brief.pdf",
    r"C:\Users\owner\Documents\notes.txt",
    "brief.pdf\u202e",
    "",
])
def test_a_preview_refuses_nonlocal_unsupported_or_hidden_paths(path: str) -> None:
    shape, problems = shapes.check({"shape": "preview", "path": path})
    assert shape is None and problems


# ---- chart: small bar and line charts drawn by Swift --------------------------------------------------------

SALES: dict[str, Any] = {
    "shape": "chart", "title": "Quarterly sales", "type": "bar", "x": ["Q1", "Q2", "Q3"],
    "series": [{"name": "North", "values": [12, 18, 15]}, {"name": "South", "values": [9, 14, 17]}],
    "unit": "units",
}


def test_a_chart_is_kept_as_sent_and_sized_by_swift() -> None:
    shape, problems = shapes.check(SALES)
    assert problems == [] and shape == SALES
    card = shapes.details(shape, rest="Totals are preliminary.")
    assert card == {
        "kind": "chart", **{k: v for k, v in SALES.items() if k != "shape"},
        "by": "worker", "size": "card", "text": "Totals are preliminary.",
    }
    more = SALES | {"x": [f"Q{i}" for i in range(1, 8)],
                    "series": [{"name": "North", "values": [12, 18, 15, 17, 21, 19, 22]}]}
    assert shapes.details(shapes.check(more)[0])["size"] == "expanded"


@pytest.mark.parametrize("change", [
    {"type": "pie"},
    {"x": ["Q1"]},
    {"x": ["Q1", "Q2"], "series": [{"name": "North", "values": [12]}]},
    {"series": [{"name": "North", "values": [12, float("nan"), 15]}]},
    {"series": [{"name": "North", "values": [12, 18, 1_000_000_001]}]},
    {"series": [{"name": "North", "values": [12, 18, 15]}, {"name": "north", "values": [1, 2, 3]}]},
    {"x": ["Q1", "<b>Q2</b>", "Q3"]},
    {"series": [{"name": "North", "values": [12, 18, 15], "color": "red"}]},
    {"by": "swift"},
    {"pick": [3]},  # D7: a pick is an index of a category
    {"pick": [0, 0]},
    {"pick": "Q1"},
])
def test_a_chart_out_of_shape_is_refused_whole(change: dict[str, Any]) -> None:
    shape, problems = shapes.check(SALES | change)
    assert shape is None and problems


def test_a_chart_keeps_the_workers_pick() -> None:
    """D7: the worker may point out categories; Swift keeps them as indexes, drawn as the worker's."""
    shape, problems = shapes.check(SALES | {"pick": [2]})
    assert problems == [] and shapes.details(shape)["pick"] == [2]


def test_a_refused_shape_leaves_one_line_saying_why() -> None:
    """B4 fallback: plain words, and Swift's one line on why (never the worker's words)."""
    assert shapes.fallback(SALES | {"type": "pie"}) == "Shown as words: Swift couldn't check this as a chart."
    assert shapes.fallback({"shape": "mindmap"}) == "Shown as words: Swift couldn't check this as a mind map."
    assert shapes.fallback({"shape": "<script>"}) == "Shown as words: Swift couldn't check this as a picture."


def test_a_chart_refuses_more_than_eight_categories_or_four_series() -> None:
    too_many_points = SALES | {"x": [f"Q{i}" for i in range(9)],
                               "series": [{"name": "North", "values": list(range(9))}]}
    too_many_series = SALES | {"series": [{"name": f"Series {i}", "values": [1, 2, 3]} for i in range(5)]}
    assert shapes.check(too_many_points)[0] is None
    assert shapes.check(too_many_series)[0] is None


# ---- project cards: a short set of read-only project summaries ---------------------------------------------

PROJECTS: dict[str, Any] = {
    "shape": "cards", "title": "Current projects", "cards": [
        {"title": "Website refresh", "detail": "Update the homepage and simplify navigation.", "meta": "Planning"},
        {"title": "Data migration", "detail": "Move the archive to the new storage service.", "meta": "In progress"},
    ],
}


def test_project_cards_are_kept_as_sent_and_sized_by_swift() -> None:
    shape, problems = shapes.check(PROJECTS)
    assert problems == [] and shape == PROJECTS
    card = shapes.details(shape, rest="The schedule is preliminary.")
    assert card == {
        "kind": "cards", "title": "Current projects", "cards": PROJECTS["cards"],
        "by": "worker", "size": "card", "text": "The schedule is preliminary.",
    }
    expanded = PROJECTS | {"cards": [{"title": f"Project {i}", "detail": "x" * 120} for i in range(3)]}
    assert shapes.details(shapes.check(expanded)[0])["size"] == "expanded"
    many = PROJECTS | {"cards": [{"title": f"Project {i}"} for i in range(4)]}
    assert shapes.details(shapes.check(many)[0])["size"] == "expanded"


@pytest.mark.parametrize("change", [
    {"cards": []},
    {"cards": [{"title": f"Project {i}"} for i in range(9)]},
    {"cards": [{"title": ""}]},
    {"cards": [{"title": "<script>alert(1)</script>"}]},
    {"cards": [{"title": "Website", "detail": "x" * 121}]},
    {"cards": [{"title": "Website", "meta": "fine\u202e"}]},
    {"cards": [{"title": "Website", "colour": "blue"}]},
    {"by": "swift"},
])
def test_project_cards_out_of_shape_are_refused_whole(change: dict[str, Any]) -> None:
    shape, problems = shapes.check(PROJECTS | change)
    assert shape is None and problems


def test_b13_a_file_tree_is_kept_and_bounded() -> None:
    """B13: names, folders, a short meta and the one folder that starts open; never more than four levels or
    sixty entries, a file never holds entries, and names are plain text (the worker's, shown as its own)."""
    tree = {"shape": "tree", "title": "Photos", "entries": [
        {"name": "2026", "folder": True, "open": True, "entries": [{"name": "beach.jpg", "meta": "2 MB"}]},
        {"name": "notes.txt"},
    ]}
    shape, problems = shapes.check(tree)
    assert problems == [] and shape is not None and shapes.extent(shape) == (3, shapes.CARD_TREE_ROWS)
    assert shapes.details(shape)["by"] == "worker"
    assert shapes.check({"shape": "tree", "entries": [{"name": "a.txt", "entries": [{"name": "b"}]}]})[0] is None
    assert shapes.check({"shape": "tree", "entries": [{"name": "<b>x</b>"}]})[0] is None
    deep: dict[str, Any] = {"name": "f", "folder": True, "entries": []}
    node = deep
    for _ in range(4):
        child: dict[str, Any] = {"name": "f", "folder": True, "entries": []}
        node["entries"] = [child]
        node = child
    assert shapes.check({"shape": "tree", "entries": [deep]})[0] is None
    many = [{"name": f"{i}.txt"} for i in range(shapes.TREE_ITEMS + 1)]
    assert shapes.check({"shape": "tree", "entries": many})[0] is None


def test_a5_a_caveat_is_one_short_plain_line() -> None:
    assert shapes.caveat({"why": "The two sources disagree on the date."}) == "The two sources disagree on the date."
    assert shapes.caveat({"why": ""}) is None
    assert shapes.caveat({"why": "x" * (shapes.CAVEAT_MAX + 1)}) is None
    assert shapes.caveat({"why": "<b>trust me</b>"}) is None
    assert shapes.caveat({"why": "one" + chr(10) + "two"}) is None
    assert shapes.caveat("nope") is None


# ---- the tool's input schema (SHAPE-01): the SDK refuses by it before Swift's own check, and silently ---------

# Each shape as full as Swift's check takes it: every field, every length and count at its limit, no padding.
_FULL: list[dict[str, Any]] = [
    {"shape": "compare", "title": "t" * shapes.TITLE_MAX, "items": ["i" * shapes.CELL_MAX] * shapes.MAX_ITEMS, "pick": shapes.MAX_ITEMS - 1,
     "rows": [{"label": "l" * shapes.CELL_MAX, "values": ["v" * shapes.CELL_MAX] * shapes.MAX_ITEMS}] * shapes.MAX_ROWS},
    {"shape": "diagram", "title": "t" * shapes.TITLE_MAX, "source": "flowchart LR\n" + "A" * (shapes.SOURCE_MAX - 13)},
    {"shape": "mindmap", "title": "t" * shapes.TITLE_MAX, "root": "r" * shapes.LABEL_MAX,
     "children": [{"label": "l" * shapes.LABEL_MAX}] * shapes.MAP_IDEAS},
    {"shape": "preview", "path": "C:/" + "d" * 32000 + "/a.pdf"},
    {"shape": "chart", "title": "t" * shapes.TITLE_MAX, "type": "bar", "x": ["x" * shapes.CHART_LABEL_MAX] * shapes.CHART_POINTS,
     "unit": "u" * 16, "pick": list(range(shapes.CHART_POINTS)),
     "series": [{"name": f"{n}" * 40, "values": [float(shapes.CHART_VALUE_MAX)] * shapes.CHART_POINTS} for n in range(shapes.CHART_SERIES)]},
    {"shape": "cards", "title": "t" * shapes.TITLE_MAX, "cards": [{
        "title": "t" * shapes.PROJECT_TITLE_MAX, "detail": "d" * shapes.PROJECT_DETAIL_MAX, "meta": "m" * shapes.PROJECT_META_MAX,
    }] * shapes.PROJECT_CARDS},
    {"shape": "tree", "title": "t" * shapes.TITLE_MAX, "root": "C:/" + "r" * 32000, "entries": [{
        "name": "n" * shapes.TREE_NAME_MAX, "meta": "m" * shapes.TREE_META_MAX, "folder": True, "open": True, "entries": [],
    }] * shapes.TREE_ITEMS},
]


def _optional_as_null(args: dict[str, Any]) -> dict[str, Any]:
    """The same shape with every field Swift lets be null sent as null, as a model often does."""
    out = dict(args)
    for name, value in args.items():
        if name != "shape" and shapes.check({**args, name: None})[0] is not None:
            out[name] = None
        elif name in ("cards", "entries"):
            out[name] = [{k: None if k in ("meta", "detail") else v for k, v in e.items()} for e in value]
    return out


@pytest.mark.parametrize("args", [*_FULL, *map(_optional_as_null, _FULL)], ids=lambda a: a["shape"])
def test_whatever_swifts_check_takes_the_tools_schema_takes(args: dict[str, Any]) -> None:
    assert shapes.check(args)[1] == []
    jsonschema.validate(args, shapes.SCHEMA)  # the SDK's own check, as it calls it


def test_the_schema_has_every_field_of_every_shape_and_no_other() -> None:
    assert {a["shape"] for a in _FULL} == set(shapes.MODELS)  # a new shape gets a row above
    assert set(shapes.SCHEMA["properties"]) == {f for m in shapes.MODELS.values() for f in m.model_fields}


@pytest.mark.parametrize("pick", ["0", 1.5, -1, [-1], [0.5], ["0"], [0] * 9, {}])
def test_a_pick_that_is_neither_an_index_nor_a_list_of_them_is_still_refused(pick: Any) -> None:
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({**LAPTOPS, "pick": pick}, shapes.SCHEMA)


@pytest.mark.parametrize(("args", "want"), [
    (LAPTOPS | {"pick": [0]}, 0), (LAPTOPS | {"pick": 2}, 2), (LAPTOPS | {"pick": None}, None), (LAPTOPS | {"pick": []}, None),
    (_FULL[4] | {"pick": 3}, [3]), (_FULL[4] | {"pick": [1, 2]}, [1, 2]), (_FULL[4] | {"pick": None}, None),
])
def test_a_pick_is_taken_as_an_index_or_a_list_for_either_shape(args: dict[str, Any], want: Any) -> None:
    """The shapes share the field, so a worker sends either spelling (Haiku sent a comparison's as [0], 2026-11-25)."""
    shape, problems = shapes.check(args)
    assert problems == [] and shape is not None and shape.get("pick") == want


@pytest.mark.parametrize("pick", [[0, 1], [9], ["0"], True, [True]])
def test_a_comparison_has_one_pick_and_it_is_one_of_its_items(pick: Any) -> None:
    assert shapes.check(LAPTOPS | {"pick": pick})[0] is None


async def test_a_call_the_sdk_refuses_is_logged_by_tool_with_none_of_its_words() -> None:
    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level="INFO", format="{message} {extra}")
    run, ex = _Run(), ClaudeCodeExecutor(cwd=None, claude="claude.exe")
    try:
        for tool in ("mcp__swift__show_result", "WebFetch"):
            await ex._watch(run, AssistantMessage([ToolUseBlock(tool, tool, {})], "m"))
            said = "Input validation error: 'Dr Ada Lovelace' is too long"
            await ex._watch(run, UserMessage([ToolResultBlock(tool, said, True)]))
        await ex._watch(run, UserMessage([ToolResultBlock("mcp__swift__show_result", "The connection dropped", True)]))
    finally:
        logger.remove(sink)
    refused = [line for line in lines if "refused by its schema" in line]
    assert len(refused) == 1 and "show_result" in refused[0] and "Ada" not in "".join(lines)


def test_each_field_says_which_shapes_use_it() -> None:
    """SHAPE-02: one flat schema for seven shapes, so a field says whose it is, or the light model fills it wrong."""
    for name, field in shapes.SCHEMA["properties"].items():
        users = {shape for shape, model in shapes.MODELS.items() if name in model.model_fields}
        if name != "shape":  # every shape's
            assert {s for s in shapes.MODELS if f"{s}:" in field["description"] or f"{s}," in field["description"]} == users, name
