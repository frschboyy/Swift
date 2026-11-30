import { strict as assert } from "node:assert";
import { test } from "node:test";
import { digest, held, lasted, pillText, visible } from "../src/calls.ts";
import * as S from "../src/stack.ts";

const ok = { id: "card:a", kind: "held", title: "Add Sam to Friday", reason: "held", since_ms: 0, thread_id: "t" } as const;
const note = { id: "due:b", kind: "due", title: "Tea research", reason: "due", since_ms: 0, thread_id: null } as const;
const view = (items: S.Stack["items"]) => S.stackView(S.onStack(S.initialStack, items, 0), 0);

test("A3: the pill counts what waits; amber OK only when one needs an OK; nothing, no pill", () => {
  assert.deepEqual(held(null), { n: 0, ok: false });
  assert.deepEqual(held(view([note])), { n: 1, ok: false });
  assert.deepEqual(held(view([note, ok])), { n: 2, ok: true });
  assert.equal(pillText({ n: 3, ok: false }), "Holding 3 till your call ends");
});

test("A3: the stack is not drawn while holding, so nothing held can be opened", () => {
  const v = view([ok]);
  assert.equal(visible(true, v), null);
  assert.equal(visible(false, v), v);
});

test("A3: the digest names the call's length, marks an OK and leads with it; none when nothing waited", () => {
  assert.equal(digest(null, 60), null);
  const d = digest(view([note, ok]), 2520)!;
  assert.equal(d.origin, "While you were in your call · 42 min");
  assert.deepEqual(d.rows.map((r) => r.ok), [false, true]);
  assert.equal(d.rows[1].line, "Still needs your OK");
  assert.equal(d.first, "card:a");
  assert.equal(lasted(20), "under a minute");
});

test("ADR-023: watching holds the same way, in its own words", () => {
  assert.equal(pillText({ n: 2, ok: true }, "watching"), "Holding 2 while you watch");
  assert.equal(digest(view([ok]), 1800, "watching")!.origin, "While you were watching · 30 min");
  assert.equal(digest(view([ok]), 1800)!.origin, "While you were in your call · 30 min");
});
