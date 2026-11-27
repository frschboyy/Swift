// A request behind the card as an edge (ADR-018), and the waiting stack as elements (ADR-017), shared
// by the pane windows (pane.ts) and the main window's inline fallback where there are no pane windows
// (the dev harness). Text goes through textContent only (dom.ts ``el``).
// ADR-017 §7: the live view of a running request, the same way.

import { el, icon } from "./dom";
import { watchable as longWork, type LiveView, type Source } from "./live";
import { countLine, freshNeedsOk, hasHistory, needsOk, nextLine, SHELF_PINS, waitingOnly, waits, type HistoryView, type StackView } from "./stack";
import type { StackAction } from "./protocol";

export const elapsed = (startedMs: number, now = Date.now()): string => {
  const s = Math.max(0, Math.floor((now - startedMs) / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

/** A request behind the card, as an edge (ADR-018). */
export type EdgeView = {
  title: string; words: string; label: string; startedMs: number; running: boolean; state: string; more: number;
  // Just arrived: it says "Got it: …" in the owner's words.
  saying: boolean;
  // Asked this many times, folded into this edge (F5).
  times?: number;
  // Steps taken: Watch only from live.WATCH_STEPS.
  steps?: number;
  // Its watch is open: the same button closes it (toggle.ts).
  watching?: boolean;
};

function edgeMark(v: EdgeView): HTMLElement {
  if (v.state === "confirm") return el("span", { class: "edge-mark" }, el("span", { class: "needs-icon" }, icon("shield")));
  if (v.state === "result") return el("span", { class: "edge-mark" }, el("span", { class: "ready-icon" }, icon("check")));
  if (v.state === "queued") return el("span", { class: "edge-mark" }, el("span", { class: "wait-icon" }));
  if (v.running) return el("span", { class: "edge-mark" }, el("span", { class: "spinner spinner--small" }));
  return el("span", { class: "edge-mark" }, el("span", { class: "ended-icon" }));
}

/** What an edge says on its one line: its state's word, its title and what it's doing, then its time
 * ("+N" on the last edge). Hovered: Watch while it works, and Open. */
export function edgeContent(v: EdgeView, watch: () => void): HTMLElement[] {
  if (v.saying) {
    return [
      el("span", { class: "edge-mark" }, el("span", { class: "ready-icon" }, icon("check"))),
      el("span", { class: "edge-title" }, "Got it:"),
      el("span", { class: "edge-sub edge-said" }, `“${v.words}”`),
    ];
  }
  const watchable = v.running && v.state !== "confirm" && v.state !== "queued" && (v.watching || longWork(v.steps));
  return [
    edgeMark(v),
    el("span", { class: "edge-title" }, v.title),
    v.times && v.times > 1 ? el("span", { class: "edge-times", title: `Asked ${v.times} times` }, `×${v.times}`) : null,
    el("span", { class: "edge-sub" }, v.label),
    v.more ? el("span", { class: "edge-time edge-more" }, `+${v.more}`) : v.running ? el("span", { class: "edge-time", "aria-hidden": "true", "data-started": String(v.startedMs) }, elapsed(v.startedMs)) : null,
    watchable
      ? el("span", { class: "edge-watch", role: "button", "aria-pressed": String(!!v.watching), title: v.watching ? "Close the watch" : "Watch it work", onclick: (ev: Event) => { ev.stopPropagation(); watch(); } }, v.watching ? "Close watch" : "Watch")
      : null,
    el("span", { class: "edge-open" }, "Open"),
  ].filter((n): n is HTMLElement => n !== null);
}

/** The edges' clocks. */
export function edgeTimes(list: HTMLElement, now = Date.now()): void {
  for (const node of list.querySelectorAll<HTMLElement>(".edge-time[data-started]")) {
    const text = elapsed(Number(node.dataset.started), now);
    if (node.textContent !== text) node.textContent = text;
  }
}

/** Pins (owner, 2026-11-24): finished work kept on purpose, a pill each above the stack, the newest first. A click
 * brings it back to the front, where it can be read and replied to; its × unpins it. */
export function shelf(v: StackView, item: StackHandlers["item"]): HTMLElement | null {
  const pins = v.items.filter((i) => i.kind === "pinned");
  if (!pins.length) return null;
  const more = pins.length - SHELF_PINS;
  return el("div", { class: "pins", role: "list", "aria-label": "Pinned" },
    ...pins.slice(0, SHELF_PINS).map((p) => el("div", { class: "pin-pill", role: "listitem" },
      el("button", { class: "pin-open", title: `Open “${p.title}”`, onclick: (ev: Event) => { ev.stopPropagation(); item(p.id, "open"); } },
        icon("pin"), el("b", {}, p.title), p.line ? el("span", { class: "pin-hint" }, p.line) : null),
      el("button", { class: "pin-x", "aria-label": `Unpin “${p.title}”`, title: "Unpin", onclick: (ev: Event) => { ev.stopPropagation(); item(p.id, "unpin"); } }, icon("x")))),
    more > 0 ? el("span", { class: "pin-more" }, `+${more} pinned`) : null);
}

/** History's way in (owner, 2026-11-24): one quiet underlined word under the stack, there when History has something,
 * even with nothing waiting (Q3). */
const historyLink = (v: StackView, open?: () => void): HTMLElement | null =>
  open && hasHistory(v) ? el("button", { class: "history-link", title: "What you asked Swift, and its answers", onclick: (ev: Event) => { ev.stopPropagation(); open(); } }, "History") : null;

/** The corner: the pins shelf, the stack, the History link (any may be missing). */
const corner = (top: HTMLElement | null, stack: HTMLElement | null, link: HTMLElement | null = null): HTMLElement =>
  top || link ? el("div", { class: "stack-corner" }, top, stack, link) : stack ?? el("div", {});

/** The closed stack: two layers behind the top one, the count and what comes next; the pins shelf above it, History
 * under it. */
export function stackClosed(v: StackView, attrs: Record<string, string | boolean | ((ev: Event) => void)> = {}, h?: Pick<StackHandlers, "item" | "history">): HTMLElement {
  const n = waitingOnly(v).items.length;  // finished ones aren't waiting
  return corner(h ? shelf(v, h.item) : null, n ? pile(v, n, attrs) : null, historyLink(v, h?.history));
}

function pile(v: StackView, n: number, attrs: Record<string, string | boolean | ((ev: Event) => void)>): HTMLElement {
  const look = [
    needsOk(v) ? " stack--ok" : "",
    v.items.some((i) => i.fresh) ? " stack--fresh" : "",
    freshNeedsOk(v) ? " stack--fresh-ok" : "",
  ].join("");
  return el(
    "div",
    {
      class: `stack${look}`, role: "button",
      title: "Click to see what needs you", "aria-label": `${countLine(n)}. ${nextLine(v)}`, ...attrs,
    },
    // Board 9 §1, Stack · Pile: three offset sheets, whatever the count.
    el("span", { class: "stack-layer stack-layer--1" }),
    el("span", { class: "stack-layer stack-layer--2" }),
    el("div", { class: "stack-top" },
      el("span", { class: "badge" }, needsOk(v) ? icon("shield") : null, String(n)),
      el("span", { class: "stack-text" }, el("span", { class: "stack-count" }, countLine(n)), el("span", { class: "stack-next" }, nextLine(v)))),
  );
}

export type StackHandlers = {
  item: (id: string, action: StackAction) => void;
  // Opens History (owner, 2026-11-24).
  history?: () => void;
  collapse: () => void;
  // The row the owner last pointed at (its buttons show).
  selected?: string | null;
  select?: (id: string) => void;
  // It has just opened: the layers unfold into its rows. Not on every redraw.
  unfold?: boolean;
};

/** A row's Cancel or Dismiss. With ``confirm``, the first click turns it into "Cancel?" for 3 s (Esc puts it back);
 * the second does it. shortcut: the asking state is the button's own, so a redraw of the list within those 3 s
 * resets it; move it into the stack's state if the owner sees that happen. */
function secondButton(id: string, a: NonNullable<StackView["items"][number]["second"]>, h: StackHandlers): HTMLElement {
  let timer = 0;
  const reset = (b: HTMLElement): void => { window.clearTimeout(timer); b.textContent = a.label; b.classList.remove("stack-confirm"); delete b.dataset.asking; };
  return el("button", {
    class: "btn btn--ghost btn--small", title: a.tip, "aria-label": a.tip,
    onkeydown: (ev: Event) => { if ((ev as KeyboardEvent).key === "Escape" && (ev.currentTarget as HTMLElement).dataset.asking) { ev.stopPropagation(); reset(ev.currentTarget as HTMLElement); } },
    onclick: (ev: Event) => {
      ev.stopPropagation();
      const b = ev.currentTarget as HTMLElement;
      if (!a.confirm || b.dataset.asking) { reset(b); h.item(id, "end"); return; }
      b.dataset.asking = "1";
      b.textContent = `${a.label}?`;
      b.classList.add("stack-confirm");
      timer = window.setTimeout(() => reset(b), 3000);
    },
  }, a.label);
}

/** The open stack: every card, its whole title, why it waits, and Open / Cancel. */
export function stackOpen(v: StackView, h: StackHandlers): HTMLElement {
  const selected = h.selected && v.items.some((i) => i.id === h.selected) ? h.selected : v.items[0]?.id;
  const row = (i: StackView["items"][number], at: number): HTMLElement =>
    el(
      "li",
      {
        class: `stack-row stack-row--${i.icon}${i.fresh ? " stack-row--fresh" : ""}`, "data-id": i.id, style: `--i:${at}`,
        "aria-selected": String(i.id === selected), onpointerenter: () => h.select?.(i.id),
      },
      // Its mark (board 9 §1, Stack · Row); a subtle ring round it is the time left before it leaves (2026-11-09).
      i.left === null || i.left === undefined
        ? el("span", { class: "stack-mark" }, icon(i.icon))
        : el("span", { class: "stack-mark stack-ring", style: `--left:${i.left.toFixed(3)}`, title: i.leftText ?? "", "aria-label": i.leftText ?? "" }, icon(i.icon)),
      el("span", { class: "stack-title" }, i.title),
      el("button", { class: "btn btn--small stack-open-btn", onclick: () => h.item(i.id, i.kind === "timer" ? "end" : "open") }, i.open),
      el("span", { class: "stack-reason" }, i.line),
      // One other action, named for what it does (no Skip: it only reordered the list). Where it can't be undone,
      // it asks in place, "Cancel?", for 3 s: no card opens and nothing moves.
      !i.second ? null : el("span", { class: "stack-actions" }, secondButton(i.id, i.second, h)),
    );
  // Board 9 §1: section labels once there is more than one kind of thing (B14: RUNNING, A1: EARLIER TODAY).
  const running = v.items.filter((i) => i.kind === "timer");
  const waiting = v.items.filter(waits);
  const label = (text: string): HTMLElement => el("li", { class: "stack-section", role: "presentation" }, text);
  return corner(shelf(v, h.item), el(
    "section",
    { class: `stack-open${h.unfold ? " stack-open--unfold" : ""}`, role: "region", "aria-label": "Waiting for you" },
    el("header", { class: "stack-head", title: "Drag to move" },
      el("b", {}, "Waiting for you"),
      el("span", {}, `· ${waiting.length}`),
      el("button", { class: "icon-btn", "aria-label": "Fold up", title: "Fold up (Esc)", onclick: () => h.collapse() }, icon("collapse"))),
    el("ul", { class: "stack-list" },
      ...(running.length ? [label("Running"), ...running.map(row)] : []),
      ...(running.length ? [label("Waiting for you")] : []), ...waiting.map((i, n) => row(i, running.length + n))),
    el("footer", { class: "stack-foot" }, icon("mic"), "Or say “what's waiting?”"),
  ), historyLink(v, h.history));
}

export type HistoryHandlers = { item: (id: string, action: StackAction) => void; close: () => void };

/** The History sidebar (owner, 2026-11-24): pins, then every finished request Swift can still reopen, by day, newest
 * first. A click on a row brings it back to the front; its pin button pins or unpins it. It slides in from the right
 * edge (styles.css). */
export function historyPanel(v: HistoryView, h: HistoryHandlers): HTMLElement {
  const row = (id: string, title: string, line: string, mark: string, pinned: boolean): HTMLElement =>
    el("li", { class: "history-row" },
      el("button", { class: "history-open", title: `Open “${title}”`, onclick: () => h.item(id, "open") },
        el("span", { class: `stack-mark history-mark history-mark--${mark}` }, icon(mark)),
        el("span", { class: "history-text" }, el("b", {}, title), el("span", {}, line))),
      el("button", { class: "icon-btn history-pin", "aria-pressed": String(pinned), "aria-label": pinned ? `Unpin “${title}”` : `Pin “${title}”`,
        title: pinned ? "Unpin" : "Pin", onclick: () => h.item(id, pinned ? "unpin" : "pin") }, icon("pin")));
  const label = (text: string): HTMLElement => el("li", { class: "stack-section", role: "presentation" }, text);
  const days: HTMLElement[] = [];
  let day = "";
  for (const p of v.past) {
    if (p.day !== day) days.push(label((day = p.day)));
    days.push(row(p.id, p.title, p.line, p.icon, false));
  }
  const empty = !v.pins.length && !v.past.length;
  return el("aside", { class: "history", role: "region", "aria-label": "History" },
    el("header", { class: "history-head" }, el("b", {}, "History"),
      el("button", { class: "icon-btn", "aria-label": "Close History", title: "Close (Esc)", onclick: () => h.close() }, icon("x"))),
    el("ul", { class: "history-list" },
      ...(v.pins.length ? [label("Pinned"), ...v.pins.map((p) => row(p.id, p.title, p.line, "pin", true))] : []),
      ...days),
    empty ? el("p", { class: "history-empty" }, "Nothing yet.") : null,
    el("footer", { class: "stack-foot" }, "Researched answers can stay after a restart; Swift's own don't"));
}

// ---- the live view (ADR-017 §7) ----------------------------------------------------------

export type LiveHandlers = {
  close: () => void;
  stop: () => void;
  link: (url: string) => void;
  app: () => void;
  answer: () => void;
  copy?: () => void;
  // B9: the Dock button (beside → docked → mini).
  dock?: () => void;
};

// B9: what the Dock button does next.
const DOCK_NEXT = { beside: "Dock to the side of the screen", docked: "Make it small", mini: "Back beside the card" } as const;

const SOURCE_STATE: Record<Source["state"], string> = { found: "Found", reading: "Reading", read: "Read", failed: "Couldn't read" };

function sourceIcon(s: Source): HTMLElement {
  if (s.state === "reading") return el("span", { class: "src-state src-state--reading" }, el("span", { class: "spinner spinner--small" }));
  if (s.state === "read") return el("span", { class: "src-state src-state--read" }, icon("check"));
  if (s.state === "failed") return el("span", { class: "src-state src-state--failed" }, icon("x"));
  return el("span", { class: "src-state src-state--found" }, el("span", { class: "src-dot" }));
}

function sourceRow(s: Source, link: (url: string) => void): HTMLElement {
  return el(
    "li",
    {},
    el(
      "button",
      { class: `live-src live-src--${s.state}`, title: `${s.url}\nOpen in your browser`, "aria-label": `${s.title || s.site}, ${s.site}: ${SOURCE_STATE[s.state]}. Open in your browser`, onclick: () => link(s.url) },
      sourceIcon(s),
      el("span", { class: "src-text" }, el("span", { class: "src-title" }, s.title || s.site), el("span", { class: "src-site" }, `${s.site} · ${SOURCE_STATE[s.state]}`)),
      icon("external"),
    ),
  );
}

/** A request's live view: what it does now, what it wrote, the sources so far, its notes; Stop, or
 * once it ended the answer linked. The body scrolls; the caller keeps its place across updates. */
export function liveCard(v: LiveView, h: LiveHandlers, now = Date.now()): HTMLElement {
  const sections: HTMLElement[] = [];
  if (v.written) {
    const doc = el("div", { class: "live-doc", "aria-label": `What Swift wrote in ${v.written.app}` },
      ...v.written.text.split("\n").map((p) => el("p", {}, p)));
    // B6: the paper view keeps one console line under the page: what it's doing now.
    sections.push(el("section", { class: "live-sec" }, el("h3", { class: "section-title" }, `Writing in ${v.written.app}`), doc,
      el("p", { class: "paper-console", "aria-hidden": "true" }, `${v.running ? "› " : ""}${v.doing}`)));
  }
  if (v.steps.length > 1) {
    // B6: Watch · Step rows: ✓ done, › the one it's on (while it runs), each with when it started.
    sections.push(el("section", { class: "live-sec" },
      el("h3", { class: "section-title" }, "Steps"),
      el("ol", { class: "watch-steps" }, ...v.steps.map((s, i) => {
        const now = v.running && i === v.steps.length - 1;
        return el("li", { class: now ? "watch-step watch-step--now" : "watch-step" },
          el("span", { class: "watch-step-mark", "aria-hidden": "true" }, now ? "›" : "✓"),
          el("span", { class: "watch-step-text" }, s.text),
          el("span", { class: "watch-step-time" }, elapsed(v.startedMs, s.atMs)));
      }))));
  }
  if (v.sources.length) {
    const read = v.sources.filter((s) => s.state === "read").length;
    sections.push(el("section", { class: "live-sec" },
      el("h3", { class: "section-title" }, `Sources · ${v.sources.length}${read ? ` · ${read} read` : ""}`),
      el("ul", { class: "live-sources" }, ...v.sources.map((s) => sourceRow(s, h.link)))));
  }
  if (v.notes.length) {
    sections.push(el("section", { class: "live-sec" },
      el("h3", { class: "section-title" }, "Notes"),
      el("ul", { class: "live-notes" }, ...v.notes.map((n) => el("li", {}, n)))));
  }
  if (!sections.length) {
    sections.push(el("p", { class: "muted live-empty" }, v.running ? "Sources, notes and what it writes show up here as they come." : "Nothing was found or written."));
  }
  const status = v.running
    ? el("span", { class: "spinner", "aria-hidden": "true" })
    : v.ended?.status === "done"
      ? el("span", { class: "ok-dot" }, icon("check"))
      : el("span", { class: "ended-icon" });
  // B6: Stop first, then what the run made.
  const foot: (HTMLElement | null)[] = v.running
    ? [
        el("button", { class: "btn btn--ghost", title: "Stop this request only", onclick: () => h.stop() }, icon("stop"), "Stop"),
        el("span", { class: "foot-gap" }),
        v.written ? el("button", { class: "btn btn--ghost", title: `Bring ${v.written.app} to the front`, onclick: () => h.app() }, icon("external"), `Show in ${v.written.app}`) : null,
      ]
    : [
        el("span", { class: "hint foot-gap" }, "Closes by itself"),
        v.written ? el("button", { class: "btn btn--ghost", onclick: () => h.app() }, icon("external"), `Show in ${v.written.app}`) : null,
        v.ended?.answer ? el("button", { class: "btn btn--primary", onclick: () => h.answer() }, "Open the answer") : null,
      ];
  // B6, the watch as a monitor: Watch · Title bar (LIVE / FINISHED / ENDED, the title, the clock, ×), a 2 px
  // progress line that never goes back (sources read of found), a mono meta line, then the steps.
  const read = v.sources.filter((s) => s.state === "read" || s.state === "failed").length;
  const progress = v.running ? (v.sources.length ? read / v.sources.length : 0) : 1;
  // "Step 4": the steps it has been on (how many are left isn't known until a plan says so).
  const meta = [
    v.steps.length ? (v.running ? `Step ${v.steps.length}` : `${v.steps.length} steps`) : null,
    v.sources.length ? `${read} of ${v.sources.length} sources read` : null,
  ].filter((m): m is string => m !== null);
  return el(
    "section",
    { class: `live${v.running ? " live--running" : " live--ended"}${v.ended?.answer ? " live--finished" : ""} live--${v.place ?? "beside"}`, role: "region", "aria-label": `Live: ${v.title}` },
    el("header", { class: "card-head watch-bar", title: "Drag to move" },
      el("span", { class: "live-badge" }, v.running ? "LIVE" : v.ended?.answer ? "FINISHED" : "ENDED"),  // a stop isn't done
      el("p", { class: "words" }, v.title),
      el("span", { class: "mon-clock elapsed chip-time" }, elapsed(v.startedMs, now)),
      h.dock ? el("button", { class: "icon-btn watch-dock", "aria-label": `Dock: ${DOCK_NEXT[v.place ?? "beside"]}`, title: DOCK_NEXT[v.place ?? "beside"], onclick: () => h.dock!() }, icon(v.place === "mini" ? "expand" : "collapse")) : null,
      el("button", { class: "icon-btn", "aria-label": "Close", title: "Close", onclick: () => h.close() }, icon("x"))),
    el("div", { class: "watch-progress", style: `--p:${progress.toFixed(3)}`, "aria-hidden": "true" }),
    meta.length ? el("p", { class: "watch-meta" }, meta.join(" · ")) : null,
    el("div", { class: "status live-now" }, status,
      el("span", { class: "status-verb live-doing", "aria-live": "polite" }, `${v.running ? "› " : ""}${v.doing}`)),
    v.ended && v.ended.summary ? el("p", { class: "live-summary" }, v.ended.summary) : null,
    el("div", { class: "live-body", tabindex: "0" }, ...sections),
    v.hint ? el("p", { class: "voice-hint live-hint", "data-phase": "hint", "aria-live": "polite" }, v.hint) : null,
    el("footer", { class: "card-foot" }, ...foot),
  );
}
