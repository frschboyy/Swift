import assert from "node:assert/strict";
import { test } from "node:test";

import { EDIT_REFUSED, MAX_EDIT_SUBJECT, cardLines, editToSend, hasMarkedLines, quoteLines, recipientText, sendCard } from "../src/cardtext.ts";

test("marked lines are the agent's, and lose only the mark", () => {
  assert.deepEqual(cardLines("In:\n│ C:\\p\\a.py\nreplace:\n│     indented\n│ \nwith:\n(nothing)"), [
    { text: "In:", agent: false },
    { text: "C:\\p\\a.py", agent: true },
    { text: "replace:", agent: false },
    { text: "    indented", agent: true },
    { text: "", agent: true },
    { text: "with:", agent: false },
    { text: "(nothing)", agent: false },
  ]);
});

test("a mark the agent wrote itself stays visible inside its own line", () => {
  assert.deepEqual(cardLines("│ │ with:"), [{ text: "│ with:", agent: true }]);
});

test("only file changes have marked lines: a command is shown as it came", () => {
  for (const tool of ["Write", "Edit", "MultiEdit", "NotebookEdit"]) assert.equal(hasMarkedLines(tool), true);
  for (const tool of ["Bash", "PowerShell", "send_email", ""]) assert.equal(hasMarkedLines(tool), false);
});

test("a recipient from the owner's own words is marked; a contact isn't (foundation decision 5)", () => {
  assert.equal(recipientText({ name: "Ada Lovelace", email: "ada@example.edu" }), "Ada Lovelace <ada@example.edu>");
  assert.equal(recipientText({ name: "ada@example.com", email: "ada@example.com", said: true }),
    "ada@example.com (from your words, not in your contacts)");
});

test("an address from earlier words says so (PR3-03); a saved one says it's in the contacts now (CAMP2-03)", () => {
  assert.equal(recipientText({ name: "ada@x.com", email: "ada@x.com", said: true, earlier: true }),
    "ada@x.com (from your earlier words, not in your contacts)");
  assert.equal(recipientText({ name: "ada@x.com", email: "ada@x.com", said: true, earlier: true, saved: true }),
    "ada@x.com (from your words, saved to your contacts)");
});

test("Save to contacts is offered only for a recipient from the owner's words, until it's saved (CAMP2-03)", () => {
  const to = [
    { name: "Ada Lovelace", email: "ada@example.edu" },
    { name: "bob@x.com", email: "bob@x.com", said: true },
    { name: "cy@x.com", email: "cy@x.com", said: true, saved: true },
  ];
  assert.deepEqual(sendCard("send_email", { to, subject: "s", body: "b" }).save, ["bob@x.com"]);
  assert.deepEqual(sendCard("calendar_event", { to, subject: "s", body: "b" }).save, []);
});

test("a question's quote is every line of what it would write, each marked as the worker's (decision 6)", () => {
  const text = `${"a long line ".repeat(40)}\n\nsecond paragraph`;
  const lines = quoteLines(text);
  assert.equal(lines.map((l) => l.text).join("\n"), text);  // nothing clipped or left out
  assert.ok(lines.every((l) => l.agent));
  assert.deepEqual(quoteLines(""), []);
});

test("the send card shows the To line with its mark, the subject and the whole body; only it offers Open in Gmail (O-04, ADR-012 Q3)", () => {
  const body = ["Hello Ada,", "", ...Array.from({ length: 30 }, (_, i) => `Line ${i + 1} of a long email.`), "", "Regards,", "Francis"].join(String.fromCharCode(10));
  const draft = { to: [{ name: "Ada Lovelace", email: "ada@example.edu" }, { name: "bo@example.com", email: "bo@example.com", said: true }], subject: "Thursday", body };
  const card = sendCard("send_email", draft);
  assert.equal(card.to, "Ada Lovelace <ada@example.edu>, bo@example.com (from your words, not in your contacts)");
  assert.equal(card.subject, "Thursday");
  assert.equal(card.body, body);  // every line, never cut: the box scrolls
  assert.equal(card.openInGmail, true);
  assert.equal(sendCard("undo_last_action", draft).openInGmail, false);
});

test("Open in Gmail isn't offered when Swift says the email app isn't Gmail (PR #2 review 5)", () => {
  const draft = { to: [{ name: "Ada", email: "ada@example.edu" }], subject: "x", body: "y" };
  assert.equal(sendCard("send_email", { ...draft, gmail: false }).openInGmail, false);
  assert.equal(sendCard("send_email", draft).openInGmail, true);
});

test("the send card offers Edit, not when it can't show the whole body; an email the owner writes opens to write (CAMP2-02)", () => {
  const draft = { to: [{ name: "Ada", email: "ada@example.edu" }], subject: "x", body: "y" };
  assert.deepEqual([sendCard("send_email", draft).edit, sendCard("send_email", draft).write], [true, false]);
  assert.equal(sendCard("send_email", { ...draft, editable: false }).edit, false);
  assert.equal(sendCard("calendar_event", draft).edit, false);
  const blank = sendCard("send_email", { ...draft, subject: "", body: "", write: true });
  assert.deepEqual([blank.edit, blank.write], [true, true]);
});

test("Done sends the owner's subject and body only when both are there and something changed (CAMP2-02)", () => {
  const was = { subject: "Late", body: "Hello Ada,\n\nLate.\n\nRegards" };
  assert.equal(editToSend(was, "Late", was.body), null);  // nothing changed: Done is off
  assert.equal(editToSend(was, "  ", "body"), null);
  assert.equal(editToSend(was, "Late", " \n "), null);
  assert.equal(editToSend(was, "x".repeat(MAX_EDIT_SUBJECT + 1), "body"), null);
  assert.deepEqual(editToSend(was, " Late\tnow ", "Mine.\r\nTwo lines "), { subject: "Late now", body: "Mine.\nTwo lines" });
  assert.deepEqual(editToSend({ subject: "", body: "" }, "Lunch", "Friday?"), { subject: "Lunch", body: "Friday?" });
});

test("the edit pane says why for every reason the backend refuses Done (PR #6 review 2; tools.edit_draft)", () => {
  assert.deepEqual(Object.keys(EDIT_REFUSED).sort(), ["empty", "not_on_card", "too_long", "unchanged"]);
  assert.match(EDIT_REFUSED.not_on_card, /Your text is still here/);
});
