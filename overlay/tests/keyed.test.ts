import { test } from "node:test";
import assert from "node:assert/strict";
import { enterAction, step } from "../src/keyed.ts";

test("Tab from the text box reaches the card's first button, then the next, then back to the text", () => {
  const keys = ["r1:approve", "r1:reject"];
  assert.equal(step(keys, null, 1), "r1:approve");
  assert.equal(step(keys, "r1:approve", 1), "r1:reject");
  assert.equal(step(keys, "r1:reject", 1), null);
  assert.equal(step(keys, null, -1), "r1:reject");
  assert.equal(step(keys, "r1:approve", -1), null);
});

test("a card with no buttons, or a button from another card, starts again from the text", () => {
  assert.equal(step([], null, 1), null);
  assert.equal(step([], "r1:approve", 1), null);
  // The card changed under the ring: the next card's Approve is reached afresh, never kept.
  assert.equal(step(["r2:approve", "r2:reject"], "r1:approve", 1), "r2:approve");
});

test("typed text then Enter sends the text and never presses the card's button (A7, decision 2)", () => {
  // The button reached and nothing typed since: Enter presses it.
  assert.equal(enterAction("Approve", false, ""), "press");
  // Typed after reaching it: the text is sent, even while the view still says the button is reached.
  assert.equal(enterAction("Approve", true, "make it Friday"), "send");
  assert.equal(enterAction("Approve", true, "   "), null);  // typed then cleared: nothing, never the button
  assert.equal(enterAction(null, true, "make it Friday"), "send");
  assert.equal(enterAction(null, false, ""), null);
});


// OVL-01: enterAction is right only if the text box's listeners feed it. drawType needs a window (no DOM package here),
// so this reads pane.ts: typing must set the flag, Tab must clear it, Enter must hand the flag to enterAction.
import { readFileSync } from "node:fs";

test("the text box feeds enterAction: typing sets the flag, Tab clears it, Enter reads it (OVL-01)", () => {
  const src = readFileSync(new URL("../src/pane.ts", import.meta.url), "utf8");
  const input = src.match(/addEventListener\("input", \(\) => \{([\s\S]*?)\n  \}\);/)?.[1] ?? "";
  assert.match(input, /typedSinceReach = true/);
  const tab = src.match(/ev\.key === "Tab"\) \{([\s\S]*?)\} else if/)?.[1] ?? "";
  assert.match(tab, /typedSinceReach = false/);
  assert.match(src, /enterAction\(on, typedSinceReach, input\.value\)/);
});
