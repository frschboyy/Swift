// The overlay's extra windows (ADR-015 §3). Run: npm test (node --test, no extra packages).
import { strict as assert } from "node:assert";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import type { LiveView } from "../src/live.ts";
import {
  diffPanes, editDraft, editFollows, editRowEnded, editRunEnded, needsReader, openReader, paneLabel, readerTick, touchReader, wantedPanes, workingQuiet,
  workingStalled, PaneSync, READER_QUIET_MS, STALL_MS, WORKING_QUIET_MS, type PaneSpec,
} from "../src/panes.ts";
import { initialStack, onStack, stackView } from "../src/stack.ts";

const live = (runId: string, doing = "Reading"): LiveView => ({
  kind: "live", runId, title: runId, doing, activity: null, sources: [], notes: [], written: null, hint: null,
  running: true, ended: null, startedMs: 0,
});

test("labels are safe window labels", () => {
  assert.equal(paneLabel("live", "req-ab.12 x"), "pane-live-req-ab_12_x");
  assert.equal(paneLabel("reader"), "pane-reader");
});

test("ADR-018: another request has no window of its own", () => {
  const src = readFileSync(new URL("../src/panes.ts", import.meta.url), "utf8");
  assert.doesNotMatch(src, /"request"/);
  assert.deepEqual(wantedPanes(null), []);
});

test("the reader opens on a long answer, and shrinks to a chip after a quiet minute", () => {
  let r = openReader("Research", "x".repeat(900), null, "a", 0);
  assert.equal(wantedPanes(r)[0].label, "pane-reader");
  r = readerTick(r, READER_QUIET_MS - 1, false);
  assert.equal(r?.chip, false);
  r = readerTick(r, READER_QUIET_MS, false);
  assert.equal(r?.chip, true);
  r = touchReader(r, READER_QUIET_MS + 10);
  assert.equal(r?.chip, false);
  // Hovering keeps it open.
  r = readerTick(r, READER_QUIET_MS * 5, true);
  r = readerTick(r, READER_QUIET_MS * 5 + 1000, false);
  assert.equal(r?.chip, false);
});

test("a working card collapses after a quiet period, not while the pointer is on it", () => {
  assert.equal(workingQuiet(1000, 1000 + WORKING_QUIET_MS, false), true);
  assert.equal(workingQuiet(1000, 1000 + WORKING_QUIET_MS - 1, false), false);
  assert.equal(workingQuiet(1000, 1000 + WORKING_QUIET_MS * 2, true), false);
  assert.equal(workingQuiet(0, WORKING_QUIET_MS * 2, false), false);  // nothing yet
});

test("the one-line card is never stalled, so the second tick doesn't redraw it and restart its spinner (A3)", () => {
  const late = 1000 + STALL_MS + 1;
  assert.equal(workingStalled(false, false, 1, 1000, late), true);
  assert.equal(workingStalled(true, false, 1, 1000, late), false);
  assert.equal(workingStalled(false, true, 1, 1000, late), false);  // an open artifact
  assert.equal(workingStalled(false, false, 0, 1000, late), false);  // no steps yet
  assert.equal(workingStalled(false, false, 1, 1000, 1000 + STALL_MS), false);
});

test("Read all for long answers and long tables only", () => {
  assert.equal(needsReader("short", null), false);
  assert.equal(needsReader("x".repeat(601), null), true);
  const table = (n: number) => ({ kind: "table" as const, columns: ["When", "What", "Where"], rows: Array.from({ length: n }, () => ["a", "b", "c"]) });
  assert.equal(needsReader("3 events", table(6)), false);
  assert.equal(needsReader("9 events", table(9)), true);
  assert.equal(needsReader("", { kind: "list", items: ["a", "b", "c", "d", "e", "f", "g"] }), true);
});

test("windows are created, updated only when what they show changes, and closed", () => {
  const wanted = wantedPanes(null, { live: [live("b"), live("c")] });
  const first = diffPanes(new Map(), wanted);
  assert.deepEqual(first.create.map((s) => s.label), ["pane-live-b", "pane-live-c"]);
  const open = new Map(wanted.map((s) => [s.label, JSON.stringify(s.view)]));
  assert.deepEqual(diffPanes(open, wanted), { create: [], update: [], close: [] });
  const d = diffPanes(open, wantedPanes(null, { live: [live("b", "Writing")] }));
  assert.deepEqual(d.update.map((s) => s.label), ["pane-live-b"]);
  assert.deepEqual(d.close, ["pane-live-c"]);
});

// ---- bug 1 (2026-10-27): a pane can never outlive what it shows -------------------------------

/** A shell whose windows take a while to open, like the real one. */
class SlowShell {
  open = new Set<string>();
  sent: string[] = [];
  private pending: (() => void)[] = [];
  host = {
    open: (spec: PaneSpec) => new Promise<void>((done) => this.pending.push(() => { this.open.add(spec.label); done(); })),
    close: (label: string) => void this.open.delete(label),  // closing one that isn't open yet does nothing
    send: (label: string) => void this.sent.push(label),
  };
  finishOpening(): void {
    this.pending.splice(0).forEach((f) => f());
  }
}

const tick = () => new Promise((r) => setTimeout(r, 0));

test("bug 1: what ends while its window is still opening doesn't leave the window behind", async () => {
  const shell = new SlowShell();
  let views = [live("short")];
  const sync = new PaneSync(shell.host, () => wantedPanes(null, { live: views }));
  const first = sync.sync();  // its window starts opening...
  await tick();
  views = [live("other")];  // ...and it ends, 0 ms later
  void sync.sync();
  shell.finishOpening();
  await tick();
  shell.finishOpening();  // pane-live-other, wanted now, opens
  await first;
  assert.ok(!shell.open.has("pane-live-short"), "the window outlived what it showed");
  assert.ok(!sync.shown.has("pane-live-short"));
  assert.ok(sync.shown.has("pane-live-other"));
});

test("windows Swift doesn't want are strays to close, but not while a sync is opening one", async () => {
  const shell = new SlowShell();
  const sync = new PaneSync(shell.host, () => wantedPanes(null, { live: [live("b")] }));
  const running = sync.sync();
  await tick();
  assert.deepEqual(sync.strays(["pane-live-b", "pane-run-old"]), []);
  shell.finishOpening();
  await running;
  // A request's window left by the version before the Deck is one of them.
  assert.deepEqual(sync.strays(["pane-live-b", "pane-run-old"]), ["pane-run-old"]);
});

test("a shell without pane windows: none, and the caller is told", async () => {
  let told = 0;
  const fail = () => Promise.reject(new Error("dev shim: unhandled command open_pane"));
  const sync = new PaneSync({ open: fail, close: () => {}, send: () => {} }, () => wantedPanes(null, { live: [live("b")] }), () => told++);
  await sync.sync();
  assert.equal(sync.available, false);
  assert.equal(told, 1);
  assert.equal(sync.shown.size, 0);
});

test("a window that can't open just now: pane windows stay on, and it opens on the next change (16b)", async () => {
  let told = 0;
  let opened = 0;
  let fail = true;
  const open = () => (fail ? Promise.reject(new Error("no monitor")) : Promise.resolve(void opened++));
  const sync = new PaneSync({ open, close: () => {}, send: () => {} }, () => wantedPanes(null, { live: [live("b")] }), () => told++);
  await sync.sync();
  assert.equal(sync.available, true);
  assert.equal(told, 0);
  assert.equal(sync.shown.size, 0);
  fail = false;
  await sync.sync();
  assert.equal(opened, 1);
  assert.equal(sync.shown.size, 1);
});

// ---- OC492-03: Edit on the send card opened nothing ------------------------------------------

const editing = (request: string): { kind: "type"; draft: string; follows: null; edit: { request: string; draft: string; to: string; was: { subject: string; body: string }; subject: string; body: string; write: boolean } } => ({
  kind: "type", draft: "", follows: null,
  edit: { request, draft: "run-1/draft-1", to: "t", was: { subject: "s", body: "b" }, subject: "s", body: "b", write: false },
});

test("OC492-03: the edit pane's window is gone but believed open: Edit again opens nothing until it is found lost", async () => {
  const shell = new SlowShell();
  let typing: ReturnType<typeof editing> | null = editing("r1");
  const sync = new PaneSync(shell.host, () => wantedPanes(null, { typing }));
  const first = sync.sync();
  await tick();
  shell.finishOpening();
  await first;
  assert.ok(shell.open.has("pane-type"));
  // Its window went without the overlay closing it (a close_pane that landed after open_pane found it "live").
  shell.open.delete("pane-type");
  typing = editing("r1");  // Edit clicked again: the same view
  await sync.sync();
  assert.ok(!shell.open.has("pane-type"), "a repeated Edit is a no-op: this is the owner's 'nothing shows'");
  assert.deepEqual(sync.lost([...shell.open]), ["pane-type"]);
  const again = sync.sync();
  await tick();
  shell.finishOpening();
  await again;
  assert.ok(shell.open.has("pane-type"), "found lost, it opens again");
});

test("OC492-03: lost() forgets nothing while a sync runs, and nothing that is there", async () => {
  const shell = new SlowShell();
  const sync = new PaneSync(shell.host, () => wantedPanes(null, { typing: editing("r1") }));
  const running = sync.sync();
  await tick();
  assert.deepEqual(sync.lost([]), []);
  shell.finishOpening();
  await running;
  assert.deepEqual(sync.lost(["pane-type"]), []);
  assert.ok(sync.shown.has("pane-type"));
});

test("OC492-03: the trace says what each sync did, with labels only", async () => {
  const lines: string[] = [];
  const typing = editing("r1");
  typing.edit = { ...typing.edit, to: "pat@example.com", subject: "Lunch plans", body: "See you at noon" };
  const sync = new PaneSync({ open: () => Promise.reject(new Error("dev shim: unhandled command open_pane")), close: () => {}, send: () => {} },
    () => wantedPanes(null, { typing }), () => {}, (l) => lines.push(l));
  await sync.sync();
  assert.deepEqual(lines, ["sync close=[] update=[] create=[pane-type]", "open_pane pane-type start", "open_pane pane-type rejected Error: dev shim"]);
  assert.ok(lines.every((l) => !/pat@|Lunch|noon/.test(l)), "no subject, body or address");
});

test("OC492-03 (cause b): an open_pane that never settles holds every later sync; the trace says so", async () => {
  const lines: string[] = [];
  let typing: ReturnType<typeof editing> | null = null;
  const sync = new PaneSync({ open: () => new Promise<void>(() => {}), close: () => {}, send: () => {} },
    () => wantedPanes(null, { typing }), () => {}, (l) => lines.push(l));
  typing = editing("r1");
  void sync.sync();
  await tick();
  void sync.sync();
  void sync.sync();
  assert.ok(sync.busy);
  assert.equal(lines.filter((l) => l === "sync busy: queued").length, 1);
});

// ---- OC492-04: Edit, Cancel, Edit showed an empty edit pane, and every later Edit did nothing -------------

const paneSrc = readFileSync(new URL("../src/pane.ts", import.meta.url), "utf8");
const mainSrc = readFileSync(new URL("../src/main.ts", import.meta.url), "utf8");

test("OC492-04: a pane asks for its view only once it listens for it, and asks again until one comes", () => {
  // "ready" before the listener was registered: the view sent in reply could arrive at no listener, and was never sent again.
  assert.doesNotMatch(paneSrc, /^act\("ready"\);/m, "a bare ready at load races the pane listener");
  assert.match(paneSrc, /listen<\{ label: string; view: PaneView \}>\("pane"[^]*?\}\)\.then\(\(\) => askForView\(\)\)/);
  const ask = paneSrc.match(/function askForView\([^]*?\n\}/)?.[0] ?? "";
  assert.match(ask, /act\("ready"/);
  assert.match(ask, /if \(view\) return/, "it stops once a view came");
  assert.match(ask, /setTimeout\(/, "and asks again otherwise");
});

test("OC492-04: Edit on a box believed open sends its view again, even when nothing changed", () => {
  const open = mainSrc.match(/function openEdit\([^]*?\n\}/)?.[0] ?? "";
  assert.match(open, /there[^]*sendPane\(label/, "a repeated Edit re-sends the view to the window that's there");
});

// ---- OC492-05: the sweep never ran while anything waited in the stack --------------------------------------

test("OC492-05: a sync is busy until its microtasks run, even with nothing to open", async () => {
  const sync = new PaneSync({ open: async () => {}, close: () => {}, send: () => {} }, () => []);
  void sync.sync();
  assert.ok(sync.busy, "a sweep checked right after a sync, in the same tick, is always skipped");
  await tick();
  assert.ok(!sync.busy);
});

test("OC492-05: the once-a-second tick sweeps before it syncs the stack, so the sweep isn't always busy", () => {
  const sweep = mainSrc.indexOf("if (++sweepTick % 3 === 0) void sweepPanes();");
  const stackSync = mainSrc.indexOf("if (paneWindows && stack.items.length) void syncPanes();");
  assert.ok(sweep > 0 && stackSync > 0 && sweep < stackSync);
});

// ---- the stack and the text box are panes too ------------------------------------------------

test("the stack is a pane while something waits; the text box while it's open", () => {
  const items = [{ id: "card:1", kind: "waiting" as const, title: "Add lunch", reason: "waiting", since_ms: 0, thread_id: null }];
  const stack = stackView(onStack(initialStack, items, 0), 0);
  const typing = { kind: "type" as const, draft: "", follows: null };
  const specs = wantedPanes(null, { stack, typing });
  assert.deepEqual(specs.map((s) => [s.label, s.kind]), [["pane-stack", "stack"], ["pane-type", "type"]]);
  assert.deepEqual(wantedPanes(null, { stack: stackView(initialStack, 0) }), []);
});

// ---- ADR-017: the Capsule design's pane sizes, the text box's notice, the tray menu -----------

test("the text box grows a row for 'Typing can't approve', and the tray menu is a pane", async () => {
  const Pn = await import("../src/panes.ts");
  const type = (confirm: boolean) => ({ label: "pane-type", kind: "type" as const, index: 0, view: { kind: "type" as const, draft: "", follows: null, confirm } });
  assert.deepEqual(Pn.paneSize(type(false)), { w: 512, h: 52 });
  assert.deepEqual(Pn.paneSize(type(true)), { w: 512, h: 96 });
  const tray = { kind: "tray" as const, status: "Listening for “Hey Swift”", paused: false, anchor: "bottom-center", smart: true, typeKey: "ctrl+space" };
  const specs = Pn.wantedPanes(null, { tray });
  assert.deepEqual(specs.map((s) => s.label), ["pane-tray"]);
  assert.deepEqual(Pn.paneSize(specs[0]), { w: 280, h: 400 });
  assert.equal(Pn.WORKING_QUIET_MS, 12_000);
});

test("owner 2026-11-24: Expand's width: text a third of the screen (560 at least), a wide block half, the owner's own first", async () => {
  const { workspaceWidth } = await import("../src/panes.ts");
  assert.equal(workspaceWidth({ kind: "text", text: "x" }, 1920, null), 640);
  assert.equal(workspaceWidth(null, 1366, null), 560);
  assert.equal(workspaceWidth({ kind: "table", columns: ["a"], rows: [] }, 1920, null), 960);
  assert.equal(workspaceWidth({ kind: "table", columns: ["a"], rows: [] }, 1920, 720), 720);  // resized by hand
  assert.equal(workspaceWidth(null, 1920, 120), 640);  // too narrow to be a choice: the rule again
});

// Owner check 492, 2026-12-06: the edit pane outlived its run, and the next request's card ("draft-1" again) took it,
// so Edit there did nothing visible and its Send stayed off.
test("an edit pane's draft is its run's: the next request's draft-1 is another email", () => {
  assert.notEqual(editDraft("run-a", "draft-1"), editDraft("run-b", "draft-1"));
  const edit = { draft: editDraft("run-a", "draft-1"), request: "swift:6" };
  assert.equal(editFollows(edit, { run_id: "run-a", artifact_id: "draft-1", request_id: "swift:7" }), true);  // its new card
  assert.equal(editFollows(edit, { run_id: "run-b", artifact_id: "draft-1", request_id: "swift:7" }), false);  // another request
  assert.equal(editFollows(edit, { run_id: "run-a", artifact_id: "draft-1", request_id: "swift:6" }), false);  // the same card
  assert.equal(editFollows(edit, { run_id: "run-a", artifact_id: null, request_id: "swift:7" }), false);
});

test("an edit pane closes when its run ends, not when another does", () => {
  const edit = { draft: editDraft("run-a", "draft-1"), request: "swift:6" };
  assert.equal(editRunEnded(edit, "run-a"), true);
  assert.equal(editRunEnded(edit, "run-b"), false);
  assert.equal(editRunEnded(edit, null), false);
  assert.equal(editRunEnded(undefined, "run-a"), false);
});

test("main.ts closes the edit pane when its run ends, and keys it by run", () => {
  const main = readFileSync(new URL("../src/main.ts", import.meta.url), "utf8");
  assert.match(main, /case "result":[^]*?Panes\.editRunEnded\(typing\?\.edit, msg\.data\.run_id\)\) closeEdit\(\)/);
  assert.match(main, /case "error":[^]*?Panes\.editRunEnded\(typing\?\.edit, pres\.runId\)\) closeEdit\(\)/);
  assert.match(main, /!Panes\.editFollows\(e, data\)/);
  assert.doesNotMatch(main, /openEdit\(data\.request_id, data\.artifact_id/);
});

// PR #9 review 1: a run that ends behind another sends no result, only a row; its pane closes on that row.
test("an edit pane closes when its run's row says it ended behind the card in front", () => {
  const edit = { draft: editDraft("run-a", "draft-1") };
  const row = (run_id: string, state: string) => ({ run_id, state });
  assert.equal(editRowEnded(edit, [row("run-a", "result")]), true);
  assert.equal(editRowEnded(edit, [row("run-a", "error")]), true);
  assert.equal(editRowEnded(edit, [row("run-a", "done")]), true);
  assert.equal(editRowEnded(edit, [row("run-a", "working")]), false);  // a change said on it: its run goes on
  assert.equal(editRowEnded(edit, [row("run-a", "asking")]), false);
  assert.equal(editRowEnded(edit, [row("run-b", "done")]), false);
  assert.equal(editRowEnded(edit, []), false);  // not a row: in front, or its card set aside in the stack
  assert.equal(editRowEnded(undefined, [row("run-a", "done")]), false);
});

test("main.ts closes the edit pane on its run's ended row, and on a reconnect", () => {
  const main = readFileSync(new URL("../src/main.ts", import.meta.url), "utf8");
  assert.match(main, /function onRuns[^]*?Panes\.editRowEnded\(typing\?\.edit, data\.rows\)\) closeEdit\(\)/);
  assert.match(main, /function onStatus[^]*?was === "lost" \|\| was === "failed"[^]*?typing\?\.edit[^]*?closeTyping\(\)/);
});
