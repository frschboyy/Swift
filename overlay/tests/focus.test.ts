// "Swift never takes focus; the text box is the only exception" (CLAUDE.md), and A7's keyboard entry goes through
// it. These read the code: the only place a window takes the keyboard is the text box's creation, and the text box
// opens only from the owner's own hotkeys, the tray, or a click on Change, never because a card appeared.
import { strict as assert } from "node:assert";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const read = (path: string): string => readFileSync(new URL(path, import.meta.url), "utf8");
const lines = (src: string, re: RegExp): string[] => src.split(/\r?\n/).filter((l) => re.test(l)).map((l) => l.trim());

test("only the text box's window takes the keyboard (Rust)", () => {
  const rust = read("../src-tauri/src/lib.rs") + read("../src-tauri/src/win.rs");
  const focus = lines(rust, /set_focus\(\)|SetForegroundWindow\(|SetFocus\(/).filter((l) => !l.startsWith("//"));
  // Two places, both the text box: its creation, and open_pane asked again for a box that is already up (TYPE-07).
  assert.deepEqual(focus, ["let _ = window.set_focus();", "let _ = window.set_focus();"]);
  assert.match(rust, /if typing \{\s*\/\/[^\n]*\n\s*let _ = window\.set_focus\(\);/);
  assert.match(rust, /Existing::Live => \{\s*\/\/[^\n]*\n\s*if kind == PaneKind::Type \{\s*if let Some\(window\) = app\.get_webview_window\(&label\) \{\s*let _ = window\.set_focus\(\);/);
});

test("A7: keyboard entry opens only from its hotkey; the text box only from a hotkey, the tray, Change or a click on the capsule", () => {
  const main = read("../src/main.ts");
  assert.deepEqual(lines(main, /enterCard\(\);/), ["enterCard();"]);
  assert.match(main, /payload\.name === "card" && payload\.state === "down"\) \{\s*enterCard\(\);/);
  const opens = lines(main, /toggleTyping\(\)/).filter((l) => !l.startsWith("function") && !l.startsWith("/**"));
  assert.equal(opens.length, 5, opens.join("\n"));  // the type hotkey, the tray, Change, A7's enterCard, the capsule (seams 4)
  assert.ok(opens.some((l) => l.includes("seams decision 4")));
  assert.ok(opens.some((l) => l.includes('"Change"')) && opens.some((l) => l.startsWith("if (!typing) toggleTyping();")));
});

test("CAMP2-02: the edit pane opens from Edit, and on its own only for the write card (the A7 exception, PR #6 review 8)", () => {
  // The edit pane is the text box in edit mode, so it takes the keyboard. A card appearing never opens it, except
  // the write card the owner just asked for ("I'll write it"): that one exception, nowhere else.
  const main = read("../src/main.ts");
  const opens = lines(main, /openEdit\(data\.request_id/);
  assert.equal(opens.length, 2, opens.join("\n"));
  assert.ok(opens.some((l) => l.includes('onclick: () => openEdit(')));  // a click on Edit (or Write)
  assert.ok(opens.some((l) => l.startsWith("if (sent?.write && !again && !typing?.edit) openEdit(")));  // the write card
});
