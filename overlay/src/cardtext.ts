// A file change on a confirm card (X-17): the backend marks every line of the agent's text, so a line
// without the mark is always Swift's own. The mark becomes a bar down the whole line, because a character
// marks only the first row: a long line wrapping would put the agent's words at the edge, unmarked.

import type { Person, PlanStep } from "./protocol";

export const QUOTE = "│ ";

const FILE_CHANGES: ReadonlySet<string> = new Set(["Write", "Edit", "MultiEdit", "NotebookEdit"]);

export const hasMarkedLines = (tool: string): boolean => FILE_CHANGES.has(tool);

export type CardLine = { text: string; agent: boolean };

export function cardLines(detail: string): CardLine[] {
  return detail.split("\n").map((line) =>
    line.startsWith(QUOTE) ? { text: line.slice(QUOTE.length), agent: true } : { text: line, agent: false });
}

// B1: a command card leads with what the agent says the command is for (its own words, marked as its), then
// the command's first line, always in view, so a harmless-sounding sentence never sits over a command nobody
// sees (owner, 2026-11-14); only the rest is folded. With no such words the whole command shows, as before.
const COMMANDS: ReadonlySet<string> = new Set(["Bash", "PowerShell"]);

export const commandFolded = (tool: string, purpose: string | undefined): boolean =>
  COMMANDS.has(tool) && !!purpose?.trim();

/** The command's first line, always shown, and the rest, folded (empty for a one-line command). */
export function commandParts(detail: string): { head: string; rest: string } {
  const at = detail.indexOf("\n");
  return at < 0 ? { head: detail, rest: "" } : { head: detail.slice(0, at), rest: detail.slice(at + 1) };
}

// B2: a step card is a command card whose detail lists the step's commands, one a line. Approving covers
// each of them, so the list starts open: the owner sees what they approve without a click.
export const stepCommands = (tool: string, purpose: string | undefined, step: boolean | undefined, detail: string): string[] | null =>
  step && commandFolded(tool, purpose) ? detail.split("\n") : null;

// Modes §2: the plan card. Rows are numbered from 1 in the plan's order; Swift's own `covered` decides what the
// button approves, so the button and the hint come from the same rows the owner reads.
export function planView(plan: PlanStep[]): { rows: string[]; go: string; hint: string | null } {
  const joined = (n: number[]): string => (n.length < 3 ? n.join(" and ") : `${n.slice(0, -1).join(", ")} and ${n[n.length - 1]}`);
  const covered = plan.flatMap((s, i) => (s.covered ? [i + 1] : []));
  const asking = plan.flatMap((s, i) => (s.covered ? [] : [i + 1]));
  return {
    rows: plan.map((s, i) => [i + 1, s.step, ...(s.covered ? [...s.commands, "covered"] : ["will ask you", s.asks])].filter(Boolean).join(" · ")),
    go: `Go ahead with ${joined(covered)}`,
    hint: asking.length ? `${asking.length === 1 ? "Step" : "Steps"} ${joined(asking)} get${asking.length === 1 ? "s" : ""} their own card` : null,
  };
}

// Foundation decision 6: the worker's text a question's yes would write, every line marked as the worker's and
// none left out, so what the owner approves is exactly what was shown.
export const quoteLines = (quote: string): CardLine[] => (quote ? quote.split("\n").map((text) => ({ text, agent: true })) : []);

// Foundation decision 5: a recipient the owner gave by address, in their own words, is marked on the send card,
// so an address that isn't a contact never passes as one.
export const SAID_MARK = "from your words, not in your contacts";
// PR3-03: an address from the owner's words earlier in the conversation, not this request's.
export const EARLIER_MARK = "from your earlier words, not in your contacts";
// CAMP2-03: saved with the card's Save to contacts; still from their words, so the mark stays, now true.
export const SAVED_MARK = "from your words, saved to your contacts";

/** A recipient as the card shows it: "Ada Lovelace <ada@example.edu>", or the address, with the mark if any. */
export function recipientText(p: Person): string {
  const who = p.name && p.name !== p.email ? `${p.name} <${p.email}>` : p.email;
  return p.said ? `${who} (${p.saved ? SAVED_MARK : p.earlier ? EARLIER_MARK : SAID_MARK})` : who;
}


// ADR-012 Q3 (amended 2026-12-04): Swift's own send card is the default way an email goes. It shows the To line
// (each recipient's mark), the subject and the whole body, which scrolls (O-04); never a cut. Only that card
// offers "Open in Gmail": the owner's own choice to send it from Gmail's compose window instead.
// save: the addresses it offers Save to contacts for (CAMP2-03): from the owner's words, not saved yet.
// CAMP2-02: edit: the card offers Edit (subject and body; not when the card can't show the whole body); write: an empty
// draft the owner writes ("I'll write it"): it opens to edit, and Send stays off, since there's nothing to send.
export type SendCard = { to: string; subject: string; body: string; openInGmail: boolean; save: string[]; edit: boolean; write: boolean };

export function sendCard(tool: string, draft: { to: Person[]; subject: string; body: string; gmail?: boolean; write?: boolean; editable?: boolean }): SendCard {
  // Swift sends gmail: false when the email app isn't Gmail (an Outlook request or setting).
  const send = tool === "send_email";
  return {
    to: draft.to.map(recipientText).join(", "), subject: draft.subject, body: draft.body, openInGmail: send && draft.gmail !== false && !draft.write,
    save: send ? draft.to.filter((p) => p.said && !p.saved).map((p) => p.email) : [],
    edit: send && draft.editable !== false, write: send && !!draft.write,
  };
}

// The backend's limits for the owner's own subject and body (tools.MAX_EDIT_SUBJECT, tools.SHOWN_BODY).
export const MAX_EDIT_SUBJECT = 200;
export const MAX_EDIT_BODY = 16_000;

/** What the edit pane says when the backend didn't take Done (``draft.edit_refused``, PR #6 review 2): the owner's
 * text stays in the pane. */
export const EDIT_REFUSED: Record<string, string> = {
  not_on_card: "That card has closed, so this can't go on it. Your text is still here to copy.",
  empty: "It needs a subject and a message.",
  too_long: `It's too long for the card (subject ${MAX_EDIT_SUBJECT}, message ${MAX_EDIT_BODY.toLocaleString("en")} characters).`,
  unchanged: "Nothing changed from the card.",
};
// The edit pane followed its draft to a newer card (a change said on the card, or the write card asking again).
export const EDIT_MOVED = "The card you were editing was replaced. Your text is kept; Done puts it on the new card.";
// PR #6 review 1: Send is off on the card while its edit pane is open.
export const EDIT_FIRST = "Finish or cancel your edit first: Send sends what this card shows.";
// PR #6 review 9: why Done is off.
export const DONE_WHY = "Done needs a subject and a message, changed from the card.";

/** What Done on the edit pane sends (``draft.edit``), or null when there's nothing to send: a field empty, too long,
 * or nothing changed (then Done is off). The backend checks all of it again. */
export function editToSend(was: { subject: string; body: string }, subject: string, body: string): { subject: string; body: string } | null {
  const s = subject.replace(/\s+/g, " ").trim(), b = body.replace(/\r\n?/g, "\n").trim();
  if (!s || !b || s.length > MAX_EDIT_SUBJECT || b.length > MAX_EDIT_BODY) return null;
  return s === was.subject && b === was.body ? null : { subject: s, body: b };
}
