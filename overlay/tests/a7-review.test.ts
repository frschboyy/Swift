// Independent review of A7 (finding A7-01, fixed): the hotkey's own held Enter must never press a card's button.
import { strict as assert } from "node:assert";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const pane = readFileSync(new URL("../src/pane.ts", import.meta.url), "utf8");
const main = readFileSync(new URL("../src/main.ts", import.meta.url), "utf8");

test("A7-01: the text box's Enter ignores key repeat, so the held hotkey's Enter cannot press the card's button", () => {
  const enter = pane.slice(pane.indexOf('ev.key === "Enter" && !ev.shiftKey'), pane.indexOf('} else if (ev.key === " "'));
  assert.match(enter, /if \(ev\.repeat\) return;[^]*act\("type-press"/, "repeat must be dropped before the press");
});

test("A7-01: a held Space is not the mic button's press either", () => {
  const space = pane.slice(pane.indexOf('} else if (ev.key === " "'), pane.indexOf('} else if (ev.key === "Escape"'));
  assert.match(space, /if \(ev\.repeat\) return;[^]*act\("type-space"/);
});

test("A7-01: entering a card from the hotkey leaves the ring on the text, never on a button", () => {
  const body = main.slice(main.indexOf("function enterCard()"), main.indexOf("function closeTyping()"));
  assert.match(body, /keyOn = null;/);
  assert.doesNotMatch(body, /K\.step/, "enterCard must not walk onto a button; only a deliberate Tab does");
});
