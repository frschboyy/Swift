// Independent review of A7 (finding A7-01). Marked todo: it fails on main today; drop `todo` when fixed.
import { strict as assert } from "node:assert";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const pane = readFileSync(new URL("../src/pane.ts", import.meta.url), "utf8");

test("A7-01: the text box's Enter ignores key repeat, so the held hotkey's Enter cannot press the card's button", { todo: "A7-01" }, () => {
  const enter = pane.slice(pane.indexOf('ev.key === "Enter" && !ev.shiftKey'), pane.indexOf('} else if (ev.key === " "'));
  assert.match(enter, /ev\.repeat/, "Enter handler never looks at ev.repeat");
});
