// A3 (Explore, ``explore.hold_during_calls``, off by default): what the overlay shows while Swift holds cards during a
// call or a presentation, or while the owner watches a film or plays full screen (ADR-023 stage 2, ``presence.watching``),
// and the digest after it. Pure. The backend holds (calls.py, ``presence.call``); this only
// draws. While held, nothing here can be clicked: the pill and its OK badge are read-only, and the stack stays hidden,
// so a held card can't be opened, let alone approved, until the call ends.
import type { StackView } from "./stack";

// What waits (stack.ts ``waits``, ``waitingOnly``, ``needsOk``; no value imports here, so Node can run this file alone).
const waiting = (v: StackView): StackView["items"] => v.items.filter((i) => i.kind !== "past" && i.kind !== "timer" && i.kind !== "pinned");
const needsOk = (items: StackView["items"]): boolean => items.some((i) => i.icon === "shield");

export type Held = { n: number; ok: boolean };

/** What waits behind the call: the count, and whether any of it needs an OK (the amber Badge · OK). */
export function held(view: StackView | null): Held {
  const w = view ? waiting(view) : [];
  return { n: w.length, ok: needsOk(w) };
}

/** Why Swift holds: a call (A3) or watching (ADR-023). */
export type Why = "call" | "watching";

/** The moon pill on the orb; none when nothing waits. */
export const pillText = (h: Held, why: Why = "call"): string =>
  why === "watching" ? `Holding ${h.n} while you watch` : `Holding ${h.n} till your call ends`;

/** "42 min", or "under a minute". */
export const lasted = (seconds: number): string => {
  const min = Math.round(seconds / 60);
  return min < 1 ? "under a minute" : `${min} min`;
};

export type Digest = {
  origin: string;
  rows: { id: string; title: string; line: string; ok: boolean }[];
  /** "Go through them" opens this one: an OK first, as the stack's next line does. */
  first: string;
};

/** The one card after the call: what waited, an OK marked. Null when nothing waited. */
export function digest(view: StackView | null, seconds: number, why: Why = "call"): Digest | null {
  const w = view ? waiting(view) : [];
  if (!w.length) return null;
  const rows = w.map((i) => ({ id: i.id, title: i.title, line: i.icon === "shield" ? "Still needs your OK" : i.line, ok: i.icon === "shield" }));
  const origin = why === "watching" ? `While you were watching · ${lasted(seconds)}` : `While you were in your call · ${lasted(seconds)}`;
  return { origin, rows, first: (rows.find((r) => r.ok) ?? rows[0]).id };
}

/** The stack the corner draws: none while holding, so a held card can't be opened (or approved) until the call ends. */
export const visible = (holding: boolean, view: StackView | null): StackView | null => (holding ? null : view);
