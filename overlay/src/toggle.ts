// The one rule for a button that opens or starts something that can be put back (interaction pass, 2026-11):
// pressing it again reverses it, and its label, icon and title say what the next press does. A button is
// never a toggle if reversing would undo an approval or a send: those are drawn with plain `el` buttons.
// The buttons themselves are `toggleButton` / `paintToggle` in dom.ts; this file is only what they say.

export type Face = { icon: string; label: string; title: string };
export type Faces = { off: Face; on: Face };

/** The state a toggle goes to when pressed, from the state it shows now (its aria attribute). */
export const nextOn = (shown: string | null): boolean => shown !== "true";

export const WATCH: Faces = {
  off: { icon: "play", label: "Watch", title: "Watch it work: sources, notes and what it writes" },
  on: { icon: "play", label: "Close watch", title: "Close the watch (the request goes on)" },
};
export const SOURCES: Faces = {
  off: { icon: "external", label: "Check sources", title: "Open the watch to see the sources" },
  on: { icon: "external", label: "Hide sources", title: "Close the watch" },
};
export const EXPAND: Faces = {
  off: { icon: "expand", label: "Expand", title: "Open it beside your work, with room for all of it" },
  on: { icon: "collapse", label: "Minimize", title: "Back to the card (Esc)" },
};
export const PIN: Faces = {
  off: { icon: "pin", label: "Pin", title: "Keep this with your pins, to come back to" },
  on: { icon: "pin", label: "Pinned", title: "Pinned: click to unpin" },
};
