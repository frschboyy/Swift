// What the text box says Enter will do (TYPE-08): one place, so the box, the harness and the seam test agree. Pure.
// Typing never approves: over a confirm card Enter sends a change, and nothing here says otherwise.

export type TypeWords = {
  /** The line above the input (null: none). ``tone`` picks its look. */
  note: { tone: "warn" | "follow" | "card"; text: string } | null;
  /** The verb after the Enter key. */
  enter: string;
  /** The rest of the key line: "Esc closes", and the Tab line when the card has buttons to reach. */
  keys: string[];
};

export type TypeState = {
  confirm?: boolean; follows?: string | null; onCard?: string | null; reach?: boolean;
  /** Swift's question the box would answer (null: none). */
  ask?: string | null;
  /** A request is working, so Enter tells it something. */
  working?: boolean;
};

const short = (s: string, max = 60): string => (s.length <= max ? s : `${s.slice(0, max - 1).trimEnd()}…`);

export function typeWords(v: TypeState): TypeWords {
  const keys = ["Esc closes", ...(v.reach && !v.onCard ? ["Tab: card buttons"] : [])];
  if (v.onCard) return { note: { tone: "card", text: `Enter presses “${v.onCard}” on the card · Tab for the next` }, enter: `presses ${v.onCard}`, keys: ["Esc closes"] };
  if (v.confirm) return { note: { tone: "warn", text: "Typing can't approve. Enter sends this as a change." }, enter: "sends a change", keys };
  if (v.ask) return { note: { tone: "follow", text: `Enter answers “${short(v.ask)}”` }, enter: "answers", keys };
  if (v.working) return { note: { tone: "follow", text: "Enter tells the request that's working" }, enter: "tells it", keys };
  return { note: v.follows ? { tone: "follow", text: `Follows “${short(v.follows)}”` } : null, enter: "sends", keys };
}
