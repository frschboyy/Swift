// A pane window (ADR-015 §3): the waiting stack, the text box, the tray menu, a request's live view,
// or a long answer in the reader.
//
// It draws only what the main window tells it (the ``pane`` event, for its own label) and sends
// clicks back (``pane-action``); the main window keeps the backend connection and the presenter.
// The whole window is the pane, so it is clickable all over: no click-through regions. Pressing
// anywhere but a button drags it (Rust follows the cursor and remembers where it went, per kind);
// a press that doesn't move is a click.
//
// ADR-015 §9, §10: the waiting stack (compressed; a double click expands it, a click anywhere
// else compresses it) and the text box, the one pane that takes the keyboard (Enter sends,
// Esc or clicking away closes it, keeping what was typed).
//
// ADR-017, the Capsule design: the stack as views.ts draws it, the text box with
// "Typing can't approve" while a confirm card is open, and the tray menu (opened by a click on
// the tray icon, folded away by a click anywhere else). Dark or light follows Windows.
//
// ADR-017 §7: a request's live view. Its body keeps its place when an update redraws it, and
// follows the end of what is being written while the owner hasn't scrolled up. A source opens in
// the browser (Rust checks it is a web address); Stop, Show in Word and the answer go to the main window.

import { invoke } from "@tauri-apps/api/core";
import { emitTo, listen } from "@tauri-apps/api/event";
import { getCurrentWindow } from "@tauri-apps/api/window";
import {
  answerTable, cardsBlock, chartBlock, compareBlock, copyButton, detailsText, diagramBlock, mindmapBlock, previewBlock, setTreeOpener, treeBlock,
} from "./blocks";
import { CHOICES, type Display } from "./display";
import { enterAction } from "./keyed";
import { typeWords } from "./typehint";
import { el, icon, keepScroll, keys } from "./dom";
import type { LiveView } from "./live";
import type { EditView, PaneView, TrayView } from "./panes";
import type { ResultDetails } from "./protocol";
import { FIX_KINDS } from "./heardfix";
import { DONE_WHY, MAX_EDIT_BODY, MAX_EDIT_SUBJECT, editToSend } from "./cardtext";
import { EASE, MOVE_MS } from "./shuffle";
import { followTheme } from "./theme";
import * as V from "./views";

const label = getCurrentWindow().label;
const root = document.getElementById("stage")!;
let view: PaneView | null = null;
let lastTouch = 0;
// Waiting for a click outside the expanded stack (or the tray menu).
let watching = false;
// The open stack's row the owner last pointed at.
let selected: string | null = null;
// Something had just joined the stack when it was last drawn: the handoff plays once per arrival.
let hadFresh = false;

document.body.classList.add("pane-body");
root.dataset.pane = "true";
// The reader is at most 70 % of the screen's height; past that its body scrolls.
root.style.setProperty("--reader-max", `${Math.max(240, Math.round(screen.availHeight * 0.7) - 64)}px`);
// A pane's window is at most 70 % of the work area (``panes::max_height``): what it shows fits inside.
root.style.setProperty("--pane-max", `${Math.round(screen.availHeight * 0.7)}px`);
root.style.setProperty("--live-max", `${Math.max(200, Math.min(380, Math.round(screen.availHeight * 0.7) - 200))}px`);
root.replaceChildren();
followTheme(root, { invoke: (cmd) => invoke(cmd), listen: (event, handler) => listen(event, handler) });

const act = (action: string, extra: Record<string, unknown> = {}): void => {
  void emitTo("overlay", "pane-action", { label, action, ...extra }).catch(() => {});
};

// B13: a tree row's Open / Show in folder in the reader goes to the main window, which has the socket.
setTreeOpener((path, how) => act("tree-open", { text: path, value: how }));

function details(d: ResultDetails | null): HTMLElement | null {
  if (!d) return null;
  switch (d.kind) {
    case "text":
      return el("p", { class: "summary" }, d.text);
    case "list":
      return el("ul", { class: "result-list" }, ...d.items.map((i) => el("li", {}, i)));
    case "table":
      return answerTable(d.columns, d.rows);
    case "compare":
      return compareBlock(d, true);
    case "diagram":
      return diagramBlock(d, true);
    case "mindmap":
      return mindmapBlock(d, true);
    case "preview":
      return previewBlock(d, true);
    case "chart":
      return chartBlock(d, true);
    case "cards":
      return cardsBlock(d, true);
    case "tree":
      return treeBlock(d, true);
  }
}

const plain = (v: Extract<PaneView, { kind: "reader" }>): string => [v.summary, detailsText(v.details)].filter(Boolean).join("\n\n");

/** A press anywhere outside the expanded stack or the tray menu folds it away (the owner's design). */
function watchOutside(): void {
  if (watching) return;
  watching = true;
  const open = (): boolean => (view?.kind === "stack" && view.expanded) || view?.kind === "tray" || view?.kind === "history";
  void invoke<boolean>("watch_outside", { label })
    .then((outside) => {
      if (!outside || !open()) return;
      if (view?.kind === "tray") act("tray", { value: "close" });
      else if (view?.kind === "history") act("history-close");
      else act("stack-collapse");
    })
    .catch(() => {})
    .finally(() => {
      watching = false;
      if (open()) watchOutside();  // folded and opened again meanwhile
    });
}

/** The text box: Enter sends, Esc closes; what was typed is kept if it closes unsent. While a
 * confirm card is open it says typing can't approve (Enter sends a change). Tab reaches the card's own
 * buttons, and Enter then presses the one reached, as a click (decision 2, keyed.ts). */
let typeMode = "";
function drawType(v: Extract<PaneView, { kind: "type" }>): void {
  const mode = v.edit ? "edit" : v.fix ? "fix" : "plain";
  if (mode !== typeMode) {
    typeMode = mode;  // overlay.log (OC492-03): the mode and the window's size, never what it shows
    void invoke("log_line", { line: `pane ${label} type view ${mode} ${window.innerWidth}x${window.innerHeight} at ${window.screenX},${window.screenY}` }).catch(() => {});
  }
  if (v.fix) {
    drawFix(v.fix);
    return;
  }
  if (v.edit) {
    drawEdit(v.edit);
    return;
  }
  // Board 9 §2: a note strip only when the mode changes what Enter does.
  const words = typeWords(v);
  const notices = (): HTMLElement[] => ([
    v.notice
      ? el("p", { class: "type-note type-note--warn", role: "alert" }, icon("info"), v.notice)
      : words.note
        ? el("p", { class: `type-note type-note--${words.note.tone === "warn" ? "warn" : "follow"}`, role: "note" },
          icon(words.note.tone === "card" ? "keyboard" : words.note.tone === "warn" ? "shield" : "info"), words.note.text)
        : null,
  ] as (HTMLElement | null)[]).filter((n): n is HTMLElement => n !== null);
  // The key, then what it does now, then how to close and what Tab reaches.
  const hint = (): HTMLElement =>
    el("span", { class: "hint" }, el("kbd", {}, "Enter"), words.enter, ` · ${words.keys.join(" · ")}`);
  const warn = (): void => void root.querySelector(".type-box")?.classList.toggle("type-box--warn", Boolean(v.confirm && !v.onCard));
  const known = root.querySelector<HTMLInputElement>(".type-input");
  if (known) {
    // An update while typing must not wipe what's being typed: only the notice and the hint change.
    const box = root.querySelector<HTMLElement>(".type-box")!;
    box.querySelectorAll(".type-note").forEach((n) => n.remove());
    box.prepend(...notices());
    box.querySelector(".hint")?.replaceWith(hint());
    warn();
    return;
  }
  const input = el("input", {
    class: "type-input", type: "text", value: v.draft, placeholder: "Type to Swift", "aria-label": "Type to Swift",
    autocomplete: "off", spellcheck: "true", maxlength: "2000",
  }) as HTMLInputElement;
  input.value = v.draft;
  // Typed since Tab last reached a button: then Enter sends the text, whatever the view still says (keyed.ts).
  let typedSinceReach = false;
  input.addEventListener("keydown", (ev) => {
    const on = view?.kind === "type" ? view.onCard ?? null : null;  // the latest view: this listener outlives updates
    if (ev.key === "Tab") {
      ev.preventDefault();
      typedSinceReach = false;
      act("type-tab", { value: ev.shiftKey ? "-1" : "1" });
    } else if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) {
      ev.preventDefault();
      if (ev.repeat) return;  // A7-01: a held Enter (the hotkey's own) is never a press or a send
      const what = enterAction(on, typedSinceReach, input.value);
      if (what === "press") act("type-press", { text: input.value });
      else if (what === "send") act("type-send", { text: input.value });
    } else if (ev.key === " " && on && !typedSinceReach) {
      // A card has the keyboard: Space is its mic button (items 4 and 15; main.ts ignores it on a card without one).
      ev.preventDefault();
      if (ev.repeat) return;
      act("type-space", { text: input.value });
    } else if (ev.key === "Escape") {
      ev.preventDefault();
      act("type-close", { text: input.value });
    }
  });
  // Typing again puts the keyboard back in the text.
  input.addEventListener("input", () => {
    typedSinceReach = true;
    act("type-draft", { text: input.value });
    if (view?.kind === "type" && view.onCard) act("type-tab", { value: "0" });
  });
  root.replaceChildren(
    el(
      "section",
      { class: "type-box", role: "dialog", "aria-label": "Type to Swift" },
      ...notices(),
      el("div", { class: "type-row" }, icon("keyboard"), input, hint()),
    ),
  );
  warn();
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
  if (document.hasFocus()) act("type-focus");  // the window was created focused, before this view came
}

/** Fix mode (heardfix.ts): the heard words, all selected, to type over; what kind of mistake; Enter saves
 * a label, Esc closes. Never a request, never a card's answer: Tab moves inside this pane only. */
function drawFix(fix: { clip: string; heard: string }): void {
  if (root.querySelector(`.fix-box[data-clip="${CSS.escape(fix.clip)}"]`)) return;
  let kind: string | null = null;
  const chips = FIX_KINDS.map((k) => {
    const chip = el("button", { class: "fix-kind", type: "button", "aria-pressed": "false" }, k.label) as HTMLButtonElement;
    chip.addEventListener("click", () => {
      kind = kind === k.id ? null : k.id;
      for (const c of root.querySelectorAll(".fix-kind")) c.setAttribute("aria-pressed", String(c === chip && kind !== null));
      input.focus();
    });
    return chip;
  });
  const input = el("input", {
    class: "type-input fix-input", type: "text", "aria-label": "What you said", autocomplete: "off", spellcheck: "true", maxlength: "2000",
  }) as HTMLInputElement;
  input.value = fix.heard;
  input.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) {
      ev.preventDefault();
      act("fix-save", { text: input.value, value: kind ?? "" });
    } else if (ev.key === "Escape") {
      ev.preventDefault();
      act("fix-close");
    }
  });
  root.replaceChildren(
    el(
      "section",
      { class: "type-box fix-box", role: "dialog", "aria-label": "Correct what Swift heard", "data-clip": fix.clip },
      el("p", { class: "type-note type-note--follow" }, icon("flag"), "Select what Swift got wrong and type what you said."),
      el("div", { class: "type-row" }, icon("edit"), input, el("span", { class: "hint" }, el("kbd", {}, "Enter"), "saves ·", el("kbd", {}, "Esc"), "closes")),
      el("div", { class: "fix-kinds", role: "group", "aria-label": "What went wrong" }, ...chips),
      el("p", { class: "card-hint" }, icon("bulb"), "Corrections stay on this PC and help Swift hear you better."),
    ),
  );
  input.focus();
  input.select();
}

/** Edit mode (CAMP2-02): the email on Swift's send card, to change or (``write``) to write. To shows, never editable.
 * Done sends the owner's subject and body (``edit-save``): the backend makes a new version and a new card asks for the
 * OK. No key here sends or approves anything: Enter in the subject moves to the message, Enter in the message is a new
 * line, Tab stays in this pane, Esc cancels. Clicking away keeps it open, so the owner can read the card meanwhile. */
function drawEdit(edit: EditView): void {
  const key = `${edit.request}|${edit.note ?? ""}|${edit.sent ? 1 : 0}`;
  const was = root.querySelector<HTMLElement>(".edit-box");
  if (was?.dataset.key === key) return;  // nothing new to show: the typing stays as it is
  // Redrawn for a note or a new card of the same draft: the fields keep what's typed in them, and the focus.
  const same = was?.dataset.draft === edit.draft;
  const typed = same ? { subject: root.querySelector<HTMLInputElement>("#edit-subject")!.value, body: root.querySelector<HTMLTextAreaElement>("#edit-body")!.value } : edit;
  const focused = same ? document.activeElement?.id : undefined;
  const subject = el("input", {
    id: "edit-subject", class: "edit-input", type: "text", autocomplete: "off", spellcheck: "true", maxlength: String(MAX_EDIT_SUBJECT),
  }) as HTMLInputElement;
  const body = el("textarea", { id: "edit-body", class: "edit-input edit-text", rows: "11", spellcheck: "true", maxlength: String(MAX_EDIT_BODY) }) as HTMLTextAreaElement;
  subject.value = typed.subject;
  body.value = typed.body;
  const done = el("button", { class: "btn btn--primary", type: "button", "aria-describedby": "edit-why", onclick: () => {
    const out = editToSend(edit.was, subject.value, body.value);
    if (out) act("edit-save", { text: out.body, value: out.subject });
  } }, icon("check"), edit.sent ? "Saving…" : "Done") as HTMLButtonElement;
  // PR #6 review 9: why Done is off, said beside it and read with it.
  const why = el("p", { id: "edit-why", class: "edit-why" }, DONE_WHY);
  const sync = (): void => {
    done.disabled = !!edit.sent || editToSend(edit.was, subject.value, body.value) === null;
    why.hidden = !!edit.sent || !done.disabled;
  };
  // The main window keeps the text per draft (PR #6 review 2, 7): a closed pane or a new card doesn't lose it.
  const told = (): void => { sync(); act("edit-draft", { text: body.value, value: subject.value }); };
  subject.addEventListener("input", told);
  body.addEventListener("input", told);
  subject.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.isComposing) { ev.preventDefault(); body.focus(); }
  });
  const box = el(
      "section",
      { class: "type-box edit-box", role: "dialog", "aria-label": edit.write ? "Write the email" : "Edit the email", "data-key": key, "data-draft": edit.draft },
      edit.note
        ? el("p", { class: "type-note type-note--warn", role: "status" }, icon("edit"), edit.note)
        : el("p", { class: "type-note type-note--follow" }, icon("edit"), "Done shows it on a new card for your OK. Typing here never sends."),
      el("dl", { class: "edit-fields" },
        el("dt", {}, "To"), el("dd", { class: "edit-to" }, edit.to),
        el("dt", {}, el("label", { for: "edit-subject" }, "Subject")), el("dd", {}, subject),
        el("dt", {}, el("label", { for: "edit-body" }, "Message")), el("dd", {}, body)),
      el("div", { class: "edit-actions" },
        el("span", { class: "hint" }, el("kbd", {}, "Esc"), "cancels"),
        why,
        el("span", { class: "foot-gap" }),
        el("button", { class: "btn btn--ghost", type: "button", onclick: () => act("edit-close") }, "Cancel"),
        done),
    );
  box.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") { ev.preventDefault(); act("edit-close"); }
  });
  root.replaceChildren(box);
  sync();
  (focused === "edit-subject" ? subject : focused === "edit-body" ? body : edit.write && !typed.subject ? subject : body).focus();
}

const ANCHORS = ["top-left", "top-center", "top-right", "bottom-left", "bottom-center", "bottom-right"];
const anchorName = (a: string): string =>
  a.replace("top", "Top").replace("bottom", "Bottom").replace("-left", " left").replace("-center", " centre").replace("-right", " right");

/** The tray menu: Swift and its status, where it sits, smart placement, then the actions. */
// A8's fold in the tray: open once the owner opened it, while this window lasts.
let displayOpen = false;

function drawTray(v: TrayView): void {
  const tray = (value: string, extra: Record<string, unknown> = {}) => () => act("tray", { value, ...extra });
  const typeKeys = v.typeKey ? (v.typeTaken ? el("span", { class: "hint" }, `${v.typeKey}: used by another app`) : keys(v.typeKey)) : null;
  root.replaceChildren(
    el(
      "section",
      { class: "tray", role: "menu", "aria-label": "Swift" },
      el("div", { class: `tray-head${v.paused ? " tray-head--paused" : ""}` }, el("span", { class: "orb", "aria-hidden": "true" }), el("span", {}, el("b", {}, "Swift"), el("span", { class: "tray-status" }, v.status),
        v.asking ? el("span", { class: "tray-status tray-asking" }, "Asking about everything") : null)),
      el("div", { class: "tray-sep" }),
      el("div", { class: "tray-block" },
        el("div", { class: "tray-row" }, "Position", el("span", {}, anchorName(v.anchor))),
        el("div", { class: "picker", role: "radiogroup", "aria-label": "Position" },
          ...ANCHORS.map((a) => el("button", {
            role: "radio", "aria-checked": String(a === v.anchor), "aria-label": anchorName(a), title: anchorName(a),
            onclick: tray("anchor", { text: a }),
          })))),
      el("div", { class: "tray-block" },
        el("div", { class: "tray-row" }, "Smart placement",
          el("button", { class: "switch", role: "switch", "aria-checked": String(v.smart), "aria-label": "Smart placement", onclick: tray("smart") })),
        el("p", { class: "tray-help" }, "Moves away from the text cursor and full-screen apps.")),
      // A8: how Swift shows things, until the Swift window exists.
      // Folded until opened, so the menu fits a short screen at 150%.
      v.display ? el("details", { class: "tray-block tray-display", open: displayOpen, ontoggle: (ev: Event) => { displayOpen = (ev.currentTarget as HTMLDetailsElement).open; } },
        el("summary", { class: "tray-row" }, "How Swift shows things"),
        ...(Object.keys(CHOICES) as (keyof Display)[]).map((k) => el("div", { class: "tray-seg-row" },
          el("span", {}, { reading: "Reading time", text: "Text size", motion: "Motion", speak: "Speak answers", watch: "Watch opens" }[k]),
          el("div", { class: "seg", role: "radiogroup", "aria-label": k },
            ...CHOICES[k].map((c) => el("button", {
              role: "radio", "aria-checked": String(v.display![k] === c.value), onclick: tray("display", { text: `${k}:${c.value}` }),
            }, c.label)))))) : null,
      el("div", { class: "tray-sep" }),
      v.asking ? el("button", { class: "tray-item", role: "menuitem", onclick: tray("stop-asking") }, icon("shield"), "Stop asking about everything") : null,
      el("button", { class: "tray-item", role: "menuitem", onclick: tray("pause") }, icon(v.paused ? "play" : "pause"), v.paused ? "Resume listening" : "Pause listening"),
      el("button", { class: "tray-item", role: "menuitem", onclick: tray("type") }, icon("keyboard"), "Type to Swift", typeKeys),
      el("button", { class: "tray-item", role: "menuitem", onclick: tray("settings") }, icon("settings"), "Settings"),
      el("button", { class: "tray-item", role: "menuitem", onclick: tray("improve") }, icon("wave"), "Improve speech recognition"),
      el("button", { class: "tray-item", role: "menuitem", onclick: tray("clear-recordings") }, icon("trash"), "Clear saved recordings"),
      el("button", { class: "tray-item", role: "menuitem", onclick: tray("clear-answers") }, icon("trash"), "Clear kept answers"),
      el("div", { class: "tray-sep" }),
      el("button", { class: "tray-item", role: "menuitem", onclick: tray("restart") }, icon("restart"), "Restart Swift"),
      el("button", { class: "tray-item", role: "menuitem", onclick: tray("quit") }, icon("power"), "Quit Swift"),
    ),
  );
  watchOutside();
}

/** The live view, redrawn on every update: the body keeps its scroll place, and what is being
 * written follows its newest paragraph unless the owner scrolled up in it to read. */
function drawLive(v: LiveView): void {
  const top = root.querySelector<HTMLElement>(".live-body")?.scrollTop ?? 0;
  const doc = root.querySelector<HTMLElement>(".live-doc");
  const atEnd = !doc || doc.scrollHeight - doc.scrollTop - doc.clientHeight < 24;
  const docTop = doc?.scrollTop ?? 0;
  const runId = v.runId;
  root.replaceChildren(V.liveCard(v, {
    close: () => act("live-close", { runId }),
    stop: () => act("live-stop", { runId }),
    link: (url) => void invoke("open_link", { url }).catch(() => {}),
    app: () => act("live-app", { runId }),
    answer: () => act("live-answer", { runId }),
    dock: () => act("live-dock", { runId }),
  }));
  const body = root.querySelector<HTMLElement>(".live-body");
  if (!body) return;
  body.scrollTop = top;
  body.addEventListener("scroll", touch, { passive: true });
  const written = root.querySelector<HTMLElement>(".live-doc");
  if (written) written.scrollTop = atEnd ? written.scrollHeight : docTop;
}

let firstDraw = true;
function draw(): void {
  if (!view) return;
  if (firstDraw) {
    firstDraw = false;
    // The text box's first paint is left alone: it is opened to be typed in at once.
    if (view.kind !== "type") {
      root.classList.add("pane-first");
      window.setTimeout(() => root.classList.remove("pane-first"), 320);
    }
  }
  switch (view.kind) {
    case "stack":
      if (view.expanded) {
        const open = view;
        keepScroll(root, ".stack-list", () => root.replaceChildren(V.stackOpen(open, {
          item: (id, item) => act("stack-item", { id, item }),
          collapse: () => act("stack-collapse"),
          history: () => act("history-open"),
          selected,
          unfold: !root.querySelector(".stack-open"),
          select: (id) => {
            selected = id;
            for (const row of root.querySelectorAll<HTMLElement>(".stack-row")) row.setAttribute("aria-selected", String(row.dataset.id === id));
          },
        })));
        watchOutside();
      } else {
        root.replaceChildren(V.stackClosed(view, { "data-click": "stack" }, { item: (id, item) => act("stack-item", { id, item }), history: () => act("history-open") }));
        takeHandoff(view);
      }
      break;
    case "type":
      drawType(view);
      break;
    case "tray":
      drawTray(view);
      break;
    case "history":
      root.replaceChildren(V.historyPanel(view, { item: (id, item) => act("stack-item", { id, item }), close: () => act("history-close") }));
      watchOutside();
      break;
    case "live":
      drawLive(view);
      break;
    case "workspace": {
      const v = view;
      const body = el("div", { class: "reader-body answer workspace-body", tabindex: "0" }, el("p", {}, v.summary), details(v.details));
      root.replaceChildren(
        el("section", { class: "reader workspace", role: "region", "aria-label": v.title },
          el("header", { class: "card-head" }, el("p", { class: "words" }, v.title)),
          body,
          el("footer", { class: "card-foot" }, el("span", { class: "foot-gap" }),
            el("button", { class: "btn btn--ghost", title: "Back to the card (Esc)", onclick: () => act("workspace-minimize") }, icon("collapse"), "Minimize"),
            el("button", { class: "btn btn--ghost pin-btn", "aria-pressed": String(v.pinned), title: v.pinned ? "Pinned: click to unpin" : "Keep this with your pins",
              onclick: () => act("stack-item", { id: `recent:${v.runId}`, item: v.pinned ? "unpin" : "pin" }) }, icon("pin"), v.pinned ? "Pinned" : "Pin"),
            copyButton([v.summary, detailsText(v.details)].filter(Boolean).join("\n\n")))));
      break;
    }
    case "reader":
      if (view.chip) {
        root.replaceChildren(
          el("div", { class: "chip", role: "button", title: "Open the answer again", "data-click": "open" },
            el("span", { class: "chip-icon" }, icon("info")),
            el("span", { class: "chip-text" }, el("span", { class: "chip-title" }, view.title), el("span", { class: "chip-sub" }, "Open the answer"))),
        );
      } else {
        const v = view;
        const body = el("div", { class: "reader-body answer", tabindex: "0" }, el("p", {}, v.summary), details(v.details));
        body.addEventListener("scroll", touch, { passive: true });
        root.replaceChildren(
          el(
            "section",
            { class: "reader", role: "region", "aria-label": v.title },
            el("header", { class: "card-head", title: "Drag to move" },
              el("p", { class: "words" }, v.title),
              el("button", { class: "icon-btn", "aria-label": "Close", title: "Close", onclick: () => act("close") }, icon("x"))),
            body,
            el("footer", { class: "card-foot" }, el("span", { class: "foot-gap" }), copyButton(plain(v))),
          ),
        );
      }
      break;
  }
  fit();
}

/** A card reached the stack: it comes in at the edge facing the main window, while the card leaves
 * towards here (ADR-018 §3: a handoff between windows). Inside this window, so it's clipped at its edge. */
function takeHandoff(v: Extract<PaneView, { kind: "stack" }>): void {
  const fresh = v.items.some((i) => i.fresh);
  const arriving = fresh && !hadFresh;
  hadFresh = fresh;
  const top = root.querySelector<HTMLElement>(".stack-top");
  if (!arriving || !top || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const here = window.screenX + window.innerWidth / 2;
  const toward = (v.mainX ?? here) < here ? -1 : 1;
  top.animate([{ transform: `translateX(${toward * 24}px)`, opacity: 0.4 }, { transform: "none", opacity: 1 }], { duration: MOVE_MS, easing: EASE });
}

/** Where the stack is, so a card leaving for it goes the right way. */
function reportPlace(): void {
  if (view?.kind === "stack") act("stack-at", { value: String(window.screenX + window.innerWidth / 2) });
}

/** The window takes the size of what it shows: its layout size, not getBoundingClientRect, which
 * includes the opening animation's scale(0.9) and left the window 10% too small for good. */
function fit(): void {
  const node = root.firstElementChild as HTMLElement | null;
  if (!node) return;
  void invoke("fit_pane", { label, w: node.offsetWidth, h: node.offsetHeight }).catch(() => {});
  reportPlace();
}
new ResizeObserver(fit).observe(root);

/** The owner is looking at the reader: it doesn't shrink to a chip yet. At most every few seconds. */
function touch(): void {
  if ((view?.kind !== "reader" && view?.kind !== "live") || Date.now() - lastTouch < 3000) return;
  lastTouch = Date.now();
  if (view.kind === "live") act("live-touch", { runId: view.runId });
  else act("touch");
}
root.addEventListener("pointermove", touch, { passive: true });

root.addEventListener("pointerdown", async (ev) => {
  const target = ev.target as HTMLElement;
  if (ev.button !== 0 || target.closest("button, input, textarea, .reader-body, .live-body") || view?.kind === "tray") return;
  // No text selection or native drag while Rust moves the window (check 19, 2026-10-27).
  ev.preventDefault();
  const clicked = target.closest<HTMLElement>("[data-click], .stack-row");
  const click = clicked?.dataset.click ?? (clicked?.classList.contains("stack-row") ? "item" : undefined);
  let moved = false;
  try {
    moved = await invoke<boolean>("drag_pane", { label });
  } catch {
    moved = false;
  }
  reportPlace();
  if (moved || !click) return;
  if (click === "stack") {
    act("stack-expand");  // one click opens the pile (board 9 §1); a drag only moves it
  } else if (click === "item" && clicked?.dataset.id) {
    // A click on a row selects it (its buttons show); Open is one of them.
    selected = clicked.dataset.id;
    for (const row of root.querySelectorAll<HTMLElement>(".stack-row")) row.setAttribute("aria-selected", String(row.dataset.id === selected));
  } else {
    act(click);
  }
});

// The text box tells the overlay when it has the keyboard, so a press of the hotkey can take it, not close the box.
window.addEventListener("focus", () => { if (view?.kind === "type" && !view.fix) act("type-focus"); });

// Clicking away from the text box closes it (it keeps what was typed for next time).
window.addEventListener("blur", () => {
  if (view?.kind === "type" && view.edit) return;  // the edit pane stays: the owner may be reading the card (CAMP2-02)
  const input = root.querySelector<HTMLInputElement>(".type-input");
  if (view?.kind === "type" && view.fix) act("fix-close");
  else if (view?.kind === "type" && input) act("type-close", { text: input.value });
});

void listen<{ label: string; view: PaneView }>("pane", ({ payload }) => {
  if (payload.label !== label) return;  // events reach every window: only ours
  if (!view) void invoke("log_line", { line: `pane ${label} first view ${payload.view.kind} after ${Math.round(performance.now())} ms` }).catch(() => {});
  view = payload.view;
  draw();
}).then(() => askForView());

// The owner resized the workspace by hand: the main window remembers the width for the next Expand.
let resized = 0;
window.addEventListener("resize", () => {
  if (view?.kind !== "workspace") return;
  window.clearTimeout(resized);
  resized = window.setTimeout(() => act("workspace-size", { value: String(window.innerWidth) }), 400);
});

// Elapsed time on a live view.
window.setInterval(() => {
  if (view?.kind !== "live" || !view.running) return;
  const node = root.querySelector<HTMLElement>(".chip-time");
  if (node) node.textContent = V.elapsed(view.startedMs);
}, 1000);

/** OC492-04: the main window sends what to show in reply to "ready", so this asks only once the "pane" listener above
 * is registered (asked before, the reply could reach no listener and was never sent again: Edit, Cancel, Edit showed
 * an empty pane), and asks again while no view has come. */
function askForView(tries = 0): void {
  if (view) return;
  if (tries > 0) void invoke("log_line", { line: `pane ${label} no view after ready: asking again (${tries})` }).catch(() => {});
  act("ready");
  if (tries < 5) window.setTimeout(() => askForView(tries + 1), 1000);
}
