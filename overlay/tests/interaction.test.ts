// Interaction pass (2026-11): B5's restart and the one toggle rule's faces.
import { strict as assert } from "node:assert";
import { test } from "node:test";

import { initial, onAnswer, onHold, restart, stays, tick, type Presenter } from "../src/presenter.ts";
import { nextOn } from "../src/dom.ts";
import { EXPAND, PIN, SOURCES, WATCH } from "../src/toggle.ts";

test("B5: an expanded answer doesn't fade; folding restarts its whole reading time", () => {
  let p: Presenter = onAnswer(initial, { kind: "result", runId: "r-1", threadId: "t-1", ms: 6000 }, 0).p;
  p = stays(p);  // a long answer stays until dismissed
  assert.equal(tick(p, 60_000).hide, false);
  p = restart(p, 9000, 60_000);
  assert.equal(tick(p, 68_000).hide, false);
  assert.equal(tick(p, 69_001).hide, true);
});

test("B5: the pointer on a folded card still holds it after the restart", () => {
  let p: Presenter = restart(stays(onAnswer(initial, { kind: "result", runId: "r-1", threadId: "t-1", ms: 6000 }, 0).p), 9000, 1000);
  p = onHold(p, true, 1500);
  assert.equal(tick(p, 100_000).hide, false);
});

test("every toggle says its next press: the two faces differ in label and title", () => {
  for (const f of [WATCH, SOURCES, EXPAND, PIN]) {
    assert.notEqual(f.off.label, f.on.label);
    assert.notEqual(f.off.title, f.on.title);
  }
  assert.equal(WATCH.on.label, "Close watch");
  assert.deepEqual([EXPAND.off.label, EXPAND.on.label], ["Expand", "Minimize"]);
});

test("a toggle goes to the opposite of the state it shows now, so a second press reverses", () => {
  assert.equal(nextOn("false"), true);
  assert.equal(nextOn("true"), false);
  assert.equal(nextOn(null), true);
});
