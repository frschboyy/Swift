"""Measure whether the worker picks the tool that fits the request (docs/explorations/intent-to-tools.md).

Usage:  PYTHONPATH=src python eval/toolmap/score.py --mode tool [--reps 2] [--only compare,combo-2] [--model light]

Unlike ``eval/intent`` this calls the real model, through the real executor with Swift's fakes, so it costs money
(about a cent a case) and isn't a test. The files are made up, in a temporary folder: nothing of the owner's is read
or sent. Every card is refused, so no command runs. Each case says which shapes would fit (``want``; "words" is
none), and a run scores ``fit`` (one of them), ``words`` (an answer with no shape where one fits), ``over`` (a shape
where words fit), ``other`` (another shape) or the status it ended with. ``cards`` counts approval cards the owner
would have seen. Each ``show_result`` call is counted too, by what became of it: ``accepted``, ``schema`` (refused before
Swift saw it, so the worker retries) or ``swift`` (refused by Swift's own check, so the worker answers in words).

Modes: ``base`` (as before list_folder: the tool isn't offered), ``tool`` (the code as it is), ``map`` (plus MAP in
the system prompt), ``hint`` (the code as it is, plus a note naming the fitting tool: what a perfect per-request
mapping could reach), ``suggest`` (the code as it is, plus ``swift.suggest``'s note read from the request's words:
P2) and ``wrong`` (plus a note in ``suggest``'s words naming a form that doesn't fit, on purpose: what a misread
costs). ``--cases heldout`` runs the phrasings written before ``suggest``'s cues.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

# The CLI signs in as Swift's does, not as a Claude Code session this may be started from.
for name in [n for n in os.environ if n.startswith(("CLAUDE", "ANTHROPIC"))]:
    del os.environ[name]

from swift.connectors.fake import FakeMailConnector  # noqa: E402
from swift import suggest  # noqa: E402
from swift.executors import claude_code as cc  # noqa: E402
from swift.executors.base import Budget, ContextPack, WorkerTask  # noqa: E402
from swift.workflows.tools import ToolHost  # noqa: E402

HERE = Path(__file__).parent
MAP = (
    " Before you answer, decide what the user is trying to get and which of your tools would make that answer best: "
    "one, or several together (read two files, then compare them). What's in a folder, or show files: list_folder. "
    "Choosing between options, or how things differ on several points: show_result compare. How something works, its "
    "steps, or events in order: show_result diagram. Numbers across categories or over time: show_result chart. Ideas "
    "to explore: show_result mindmap. A document they want to see: Read it, then show_result preview. A short fact, a "
    "yes or no, a translation or a chat: words only, no shape."
)
HINT = {
    "tree": "list_folder", "compare": "show_result with shape compare", "diagram": "show_result with shape diagram",
    "chart": "show_result with shape chart", "mindmap": "show_result with shape mindmap",
    "preview": "Read, then show_result with shape preview",
}

# A form that doesn't fit each wanted one, for ``wrong``: words get a diagram, a folder a comparison.
WRONG = {"tree": "compare", "compare": "diagram", "diagram": "chart", "chart": "mindmap", "mindmap": "folder",
         "preview": "chart", "words": "diagram"}


def make_files(root: Path) -> None:
    for name in ("Documents/Recipes", "Documents/Garden", "Documents/Taxes", "Downloads"):
        (root / name).mkdir(parents=True)
    for name, size in {"Documents/budget.xlsx": 18000, "Documents/letter.docx": 22000, "Downloads/setup.exe": 900000,
                       "Downloads/photo.jpg": 310000, "Downloads/song.mp3": 4200000, "Downloads/notes.txt": 900}.items():
        (root / name).write_bytes(b"x" * size)
    (root / "Documents/plan-a.md").write_text("Plan A: move in June, cost 2000, two helpers, one day.", encoding="utf-8")
    (root / "Documents/plan-b.md").write_text("Plan B: move in August, cost 1200, no helpers, three days.", encoding="utf-8")
    (root / "Downloads/invoice.pdf").write_bytes(
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj "
        b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF")


def count_calls(ex: cc.ClaudeCodeExecutor) -> list[dict[str, Any]]:
    """Each show_result call with what became of it, read from the run's messages as the executor watches them."""
    calls: list[dict[str, Any]] = []
    open_: dict[str, dict[str, Any]] = {}
    real = ex._watch

    async def watch(run: Any, message: Any) -> None:
        for block in message.content if isinstance(getattr(message, "content", None), list) else []:
            if getattr(block, "name", "") == "mcp__swift__show_result":
                call = open_[block.id] = {"got": "unanswered", "args": block.input}
                calls.append(call)
            elif (call := open_.pop(getattr(block, "tool_use_id", ""), None)) is not None:
                said = str(block.content)
                call["got"] = "schema" if block.is_error else "swift" if "in words instead" in said else "accepted"
                if call["got"] != "accepted":
                    call["why"] = said[:300]
        await real(run, message)

    ex._watch = watch  # type: ignore[method-assign]
    return calls


async def one(case: dict[str, Any], mode: str, model: str, root: Path) -> dict[str, Any]:
    ex = cc.ClaudeCodeExecutor(
        cwd=str(root / "Documents"), read_dirs=[str(root / "Downloads")], prewarm=False, max_budget_usd=0.25,
        tools=ToolHost(FakeMailConnector(contacts=()), ()),
    )
    calls = count_calls(ex)
    # Every mode is told where the made-up folders are; the worker would otherwise look in the owner's own.
    notes = [f"(The user's Documents folder is {root / 'Documents'}; Downloads is {root / 'Downloads'}.)"]
    if mode == "hint" and case["want"][0] in HINT:
        notes.append(f"For this request, use {HINT[case['want'][0]]}.")
    elif mode == "suggest" and (said := suggest.note(case["text"])):
        notes.append(said)
    elif mode == "wrong":
        notes.append(suggest.line(frozenset({WRONG[case["want"][0]]})))
    run_id = await ex.start(WorkerTask(case["text"], ContextPack(notes=tuple(notes)), budget=Budget(model)))
    cards, steps = 0, []
    async for event in ex.events(run_id):
        if event.type == "confirm":
            cards += 1
            await ex.reply(event.request_id, False)
        elif event.type == "step" and event.activity != "thinking":
            steps.append(event.text[:60])
    result = await ex.result(run_id)
    details = result.details or {}
    shape = details.get("kind") if details.get("by") in ("worker", "swift") else "words"
    return {"id": case["id"], "status": result.status, "shape": shape, "cards": cards, "steps": steps,
            "calls": calls, "moved": [e.get("reason", "") for e in result.meta.get("escalations", [])],
            "ms": result.meta.get("duration_ms"), "cost": result.meta.get("cost_usd") or 0, "said": result.summary[:160]}


def score(case: dict[str, Any], got: dict[str, Any]) -> str:
    if got["status"] != "done":
        return got["status"]
    if got["shape"] in case["want"]:
        return "fit"
    if got["shape"] == "words":
        return "words"
    return "over" if "words" in case["want"] else "other"


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="tool", choices=["base", "tool", "map", "hint", "suggest", "wrong"])
    ap.add_argument("--cases", default="cases", choices=["cases", "heldout"])
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--only", default="")
    ap.add_argument("--model", default="light", choices=["light", "standard"])
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    if args.mode == "base":
        import claude_agent_sdk as sdk

        real = sdk.create_sdk_mcp_server
        sdk.create_sdk_mcp_server = lambda name, tools: real(name, tools=[t for t in tools if t.name != "list_folder"])
    if args.mode == "map":
        cc.SYSTEM_PROMPT += MAP
    cases = [c for c in map(json.loads, (HERE / f"{args.cases}.jsonl").read_text(encoding="utf-8").splitlines()) 
             if any(part in c["id"] for part in args.only.split(","))]
    gate, rows = asyncio.Semaphore(4), []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp).resolve()
        make_files(root)

        async def run(case: dict[str, Any]) -> None:
            async with gate:
                if any("limit" in r["said"] and r["status"] == "error" for r in rows):
                    return  # the account's usage limit: it is Swift's too, so stop rather than try the rest
                try:
                    got = await asyncio.wait_for(one(case, args.mode, args.model, root), 150)
                except Exception as exc:  # a failed run is a row, not the end of the measurement
                    got = {"id": case["id"], "status": f"broke:{type(exc).__name__}", "shape": "", "cards": 0,
                           "steps": [], "calls": [], "moved": [], "cost": 0, "ms": 0, "said": str(exc)[:160]}
            got |= {"kind": case["kind"], "score": score(case, got)}
            rows.append(got)
            print(f"{got['id']:10} {got['score']:9} {got['shape'] or '':8} cards={got['cards']} {got['ms']}ms "
                  f"calls={[c['got'] for c in got['calls']]} moved={got['moved']} {got['steps']} | {got['said'][:90]}", flush=True)

        await asyncio.gather(*(run(c) for c in cases for _ in range(args.reps)))
    for kind in dict.fromkeys(c["kind"] for c in cases):
        print(f"{kind:8}", dict(Counter(r["score"] for r in rows if r["kind"] == kind)))
    print(f"mode {args.mode}, {args.model}: fit {sum(r['score'] == 'fit' for r in rows)}/{len(rows)}, cards "
          f"{sum(r['cards'] for r in rows)}, cost ${sum(r['cost'] for r in rows):.3f}")
    made = Counter(c["got"] for r in rows for c in r["calls"])
    print(f"show_result calls: {dict(made)}; runs with more than one {sum(len(r['calls']) > 1 for r in rows)}, "
          f"moved to a stronger model {sum(bool(r['moved']) for r in rows)}, mean "
          f"{sum(r['ms'] or 0 for r in rows) / max(1, len(rows)) / 1000:.1f} s")
    if args.out:
        args.out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
