// TYPE-08: what the text box says Enter will do, in each of its four situations (docs/explorations/typing-usability.md §4.7).
import { strict as assert } from "node:assert";
import { test } from "node:test";

import { typeWords } from "../src/typehint.ts";

test("over a question, Enter answers it and the box says which", () => {
  const w = typeWords({ ask: "Which day?", follows: "an older answer" });
  assert.equal(w.enter, "answers");
  assert.equal(w.note?.text, "Enter answers “Which day?”");
});

test("over a working request, Enter tells the request that's working", () => {
  const w = typeWords({ working: true });
  assert.equal(w.enter, "tells it");
  assert.equal(w.note?.text, "Enter tells the request that's working");
});

test("over a confirm card, Enter sends a change, and typing can't approve", () => {
  const w = typeWords({ confirm: true, ask: "ignored", working: true });
  assert.equal(w.enter, "sends a change");
  assert.match(w.note!.text, /Typing can't approve/);
});

test("plain: Enter sends; a follow-up says what it follows", () => {
  assert.deepEqual(typeWords({}).note, null);
  assert.equal(typeWords({}).enter, "sends");
  assert.equal(typeWords({ follows: "It's 3:42 pm" }).note?.text, "Follows “It's 3:42 pm”");
});

test("Esc closes, always; Tab is named only when the card has buttons to reach and none is reached", () => {
  assert.deepEqual(typeWords({}).keys, ["Esc closes"]);
  assert.deepEqual(typeWords({ reach: true }).keys, ["Esc closes", "Tab: card buttons"]);
  assert.deepEqual(typeWords({ reach: true, onCard: "Copy" }).keys, ["Esc closes"]);
  assert.equal(typeWords({ reach: true, onCard: "Copy" }).enter, "presses Copy");
});

test("a long question is cut so the box stays one line", () => {
  assert.ok(typeWords({ ask: "x".repeat(200) }).note!.text.length < 80);
});

test("REV-TYPE-04: over Swift's own yes/no that a yes would approve, the box says typing can't approve, not that Enter answers it", { todo: "REV-TYPE-04: open finding" }, () => {
  // "Open example.com?" (desktop_tools.py, approval=True): a typed yes is refused (session.py TYPED_YES_HINT), so
  // "Enter answers" sends the owner to a yes that does nothing. The ask message carries no approval flag yet: the
  // fix sends one and typeWords reads it (the field name here is the suggestion).
  const w = typeWords({ ask: "Open example.com?", approval: true } as Parameters<typeof typeWords>[0]);
  assert.notEqual(w.enter, "answers");
  assert.match(w.note?.text ?? "", /can't approve/);
});
