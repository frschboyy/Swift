// Overlay renderer. The backend owns the state machine; this file draws it,
// forwards hotkeys, manages Esc registration and click-through regions. What is on screen and
// for how long is decided by the presenter (presenter.ts, ADR-013): no fade timers here.
// Failure cards, connection status, placement and dragging: ADR-009.
// Run artifacts and the "show me" detail view: ADR-010 §7. The detail view replaces the
// working card's body in place (the card never moves mid-run); Swift picks what it shows.
// Several requests (ADR-018, the Deck): the others are labelled edges behind the card (``runs``,
// deck.ts); a click on one, or the card in front fading while one still runs, brings it forward.
// ADR-015: the backend hears when a confirm card is actually on screen (``card.seen``): its countdown
// runs only then. Without pane windows (the dev harness), the stack is drawn beside the card.
// ADR-015 §9, §10 (the owner checks of 2026-10-27): what waits for the owner is a stack of cards in
// a bottom corner (stack.ts), and a hotkey or the tray opens a text box to type to Swift. Pane
// windows are opened and closed one change at a time, and a pane Swift doesn't want is closed
// whatever it shows.
//
// ADR-017, the owner's Capsule design (docs/design/swift-overlay): a small pill at the anchor is
// Swift's body (capsule.ts: heard, listening, working, speaking, not listening), and every card
// grows out of it. Cards: working (status and steps), answers (one line, paragraphs, a table, a
// long one opened in place), failed, stopped / not done in one row, the amber confirm card, Swift's
// question, and timers and reminders that stay until handled. Dark or light follows Windows.
//
// ADR-017 §7: a request's live view (live.ts). ``live`` items arrive for every request; "show
// me" (the backend's ``watch``) or Watch on the working card or an edge opens a pane window per
// request, beside the card. Without pane windows (the dev harness) it is drawn beside the card.

import { invoke } from "@tauri-apps/api/core";
import { emitTo, listen } from "@tauri-apps/api/event";
import { activityLabel, byline, handoffLabel } from "./agents";
import * as A from "./answer";
import * as Q from "./ask";
import { copyButton, detailsText, DIAGRAM_DRAWN, renderBlocks, renderDetails, setTreeOpener } from "./blocks";
import * as C from "./capsule";
import * as Card from "./card";
import { el, hotkeyParts, icon, keepScroll, keys, paintToggle, toggleButton, withKeys } from "./dom";
import { describeBackendProblem } from "./engine";
import { EDIT_FIRST, EDIT_MOVED, EDIT_REFUSED, cardLines, commandFolded, commandParts, editToSend, hasMarkedLines, planView, quoteLines, recipientText, sendCard, stepCommands, type SendCard } from "./cardtext";
import * as D from "./deck";
import { DeckDraw } from "./deckdraw";
import { BackendClient, type ConnectionStatus } from "./ipc";
import { Orb } from "./orb";
import { DECK_AFTER_DRAIN_MS, EDGE_MS, leaveTo, morph, moveFrom } from "./shuffle";
import * as Panes from "./panes";
import * as H from "./heard";
import * as F from "./heardfix";
import * as K from "./keyed";
import * as L from "./live";
import * as P from "./presenter";
import { bump, nextChips } from "./learn";
import { SCENARIOS, type Activity, type Agent, type Artifact, type ErrorData, type Explore, type Hints, type Inbound, type Meeting, type Origin, type PlanStep, type Scenario, type StackAction, type TimerRow, type UiState } from "./protocol";
import { wantsRaise } from "./raise";
import * as S from "./stack";
import * as Hold from "./calls";
import { dressCards } from "./dress";
import { endRun, saysReady, startRun } from "./ready";
import * as T from "./timers";
import { glanceLines } from "./glance";
import * as Dsp from "./display";
import { getVersion } from "@tauri-apps/api/app";
import { followTheme } from "./theme";
import * as V from "./views";
import { EXPAND, PIN, SOURCES, WATCH } from "./toggle";

const INFO_FADE_MS = 5000;
const ERROR_FADE_MS = 12000;
// An error with "Try again" waits longer: the button is an answer the owner may want to give.
const RETRY_FADE_MS = 20000;
const READY_FADE_MS = 4000;
// Stopped / Not done: one row, gone after 4 s (the reply window can keep it longer).
const ROW_FADE_MS = 4000;
const MAX_STEPS = 5;
// Show the elapsed time once a run takes longer than this; say it's still going after Panes.STALL_MS without news.
const ELAPSED_AFTER_MS = 3000;
const ACTIVE: ReadonlySet<UiState> = new Set(["listening", "transcribing", "working", "confirm"]);
// Failures where the log has the cause.
const LOGGED: ReadonlySet<string> = new Set(["internal", "crashed", "executor_failed", "service"]);

const stage = document.getElementById("stage")!;
const card = document.getElementById("card")!;
const rowsEl = document.getElementById("rows")!;
const capsuleEl = document.getElementById("capsule")!;
const capLabel = document.getElementById("cap-label")!;
const capSub = document.getElementById("cap-sub")!;
const capBtn = document.getElementById("cap-btn") as HTMLButtonElement;
const capRing = capsuleEl.querySelector<HTMLElement>(".cap-ring")!;
const orb = new Orb(capsuleEl);

/** The one state of the screen: what the presenter says is on it. Never kept apart from it, so a
 * frame the presenter ignored can't change it (review 2026-11-05, M3). */
const stageNow = (): UiState => P.stageOf(pres);
let steps: string[] = [];
let request = "";
// The request was typed (the card's keyboard icon), not said.
let typed = false;
// The saved recording of the words on the card, when Swift kept one: its flag corrects them (heardfix.ts).
let heardClip: string | null = null;
// The clip the hint on the card was last counted for (Halo SPEC §3: at most 3 times).
let hintClip: string | null = null;
// The live words on the capsule while listening.
let transcriptText = "";
// The provider working on the current run, and what it last reported doing.
let agent: Agent | null = null;
let current: { activity?: Activity; agent: Agent | null; subagent: boolean; app?: string | null } | null = null;
let runStarted = 0;
// A card coming forward from an edge: whose, and when its request really started.
let forward: D.Forward | null = null;
let lastStepAt = 0;
let compact = readPref("swift.compact") === "1";
let hovering = false;
let dragging = false;
// The answer on the card is opened with "Read more": it holds, like hover, until "Read less".
let expanded = false;
// What is on screen and until when (ADR-013 §3). Changed only through present*().
let pres: P.Presenter = P.initial;
// The last messages, for the debug-build invariant report.
const recent: string[] = [];
let escapeActive = false;
let debugEnabled = false;
let pttSpec = "";
let typeSpec = "";
/** Another app has the typing key (TYPE-09): kept in the tray, tried again each minute until it is free. */
let typeTaken = false;
let typeRetry: number | null = null;
const TYPE_RETRY_MS = 60_000;
let scenarioIndex = 0;
let lastRegions = "";
// Startup times, measured once per launch and reported to every backend this overlay connects to.
let readyTimes: { startup_ms: number; backend_ms: number | null } | null = null;
// The backend this overlay last talked to (``hello.ok`` instance): a new one put nothing on screen (O-02).
let backendInstance: string | null = null;
let connection: ConnectionStatus = { phase: "starting" };
let everConnected = false;
let listenStarted = 0;
let loudest = 0;
// Listening, and nothing above room noise for C.QUIET_MS: "I can't hear you".
let quietNow = false;
// Swift is talking (``speech``): the capsule says so, with Stop.
let speaking = false;
// Whether hands-free listening is on, and why not (``presence``).
let presence: Extract<Inbound, { type: "presence" }>["data"] | null = null;
// The current run's artifacts (latest version of each), and what the detail view shows:
// undefined closed, null the steps, else an artifact id.
let artifacts = new Map<string, Artifact>();
let viewing: string | null | undefined;
let lastConfirm: Extract<Inbound, { type: "confirm.request" }>["data"] | null = null;
let fullDraft = false;
// A folded command on the confirm card (B1) was opened: a redraw of the same card keeps it open.
let commandShown = false;
// The row last asked to come forward, so the clock asks once.
let promoted: string | null = null;
// Push-to-talk on the working card (mid-run grammar).
let runVoice: { phase: string; text: string } | null = null;
let runVoiceTimer = 0;
// The "Listening…" pulse (heard.ts): the capsule's heard state until it fades.
let heardNow: H.Heard | null = null;
let heardTimer = 0;
const DRAFT_LINES = 8;
// A card that goes within this long of something joining the stack went there.
const HANDOFF_MS = 400;
// What the backend was last told is drawn (screen.ts), and the last frame it sent.
let told = "";
let frameN = 0;
let inFrame = false;
// Pane windows (ADR-015 §3): what each open one shows. False once opening one failed: rows instead.
let paneWindows = true;
let reader: Panes.Reader = null;
// A working card with no news for a while collapses to its line (ADR-015 §3.3); the pointer on it opens it.
let quiet = false;
let lastLookAt = 0;
// The waiting stack (ADR-015 §9) and the text box (§10): null while closed.
let stack: S.Stack = S.initialStack;
// Where the stack's window is (its middle on the screen), and when something last joined it.
let stackAt: number | null = null;
let joinedStackAt = 0;
let stackSelected: string | null = null;
let typing: Panes.TypeView | null = null;
// CAMP2-02: the edit pane's text per draft (artifact id), until Done's card arrives or the owner cancels.
const editKept = new Map<string, { subject: string; body: string }>();
// renderConfirm is drawing: what it calls doesn't draw it again.
let drawingConfirm = false;
let typedDraft = "";
// The tray menu pane (ADR-017): null while closed.
let tray: Panes.TrayView | null = null;
// What each request's live view shows, and which are open (ADR-017 §7).
let live: L.Live = L.initialLive;
// The other requests, behind the card (ADR-018).
let deck: D.Deck = D.initialDeck;
// The answer on screen asked something (``followup`` with question): Swift's question card.
let question: { data: Extract<Inbound, { type: "result" }>["data"]; words: string; typed: boolean } | null = null;
// Swift's question while a request runs (ask.ts): shown on its working card until the backend closes it.
let asked: Q.Ask | null = null;
// Screen position of the last press on the card: a press that moved was a drag, not a click.
let pressAt: { x: number; y: number } | null = null;

const client = new BackendClient(onFrame, onStatus);
// B13: a tree row's Open / Show in folder on a card goes straight to the backend, which checks the path again.
setTreeOpener((path, how) => client.send({ type: "tree.open", data: { path, how } }));
// Rust reloads this page if it stops saying so while the backend is up (watchdog.rs).
window.setInterval(() => {
  if (connection.phase === "connected") void invoke("overlay_alive").catch(() => {});
}, 10000);

followTheme(stage, { invoke: (cmd) => invoke(cmd), listen: (event, handler) => listen(event, handler) });
// Halo's anatomy on every card, the tail on the orb and the compact rule (ADR-019 Step B).
dressCards(stage);
new MutationObserver(() => drawRows()).observe(stage, { attributes: true, attributeFilter: ["data-fold-deck"] });

/** The push-to-talk hotkey for sentences: "Ctrl+Shift+Space". */
const pttText = (): string => (pttSpec ? hotkeyParts(pttSpec).join("+") : "the push-to-talk hotkey");
const pttKeys = (): Node => (pttSpec ? keys(pttSpec) : document.createTextNode("the push-to-talk hotkey"));

function readPref(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writePref(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Preferences are a convenience; without storage they last until restart.
  }
}

// ---- the capsule (capsule.ts) ------------------------------------------------------------

/** Long live words: the end of them, which is what is being said now. */
const tail = (text: string, max = 60): string => (text.length <= max ? text : `…${text.slice(-max + 1).trimStart()}`);

function drawCapsule(): void {
  const paused = C.pausedBy(presence);
  const cardOpen = card.classList.contains("card--in") && !card.classList.contains("card--held");
  const p = C.presence({ state: stageNow(), heard: H.heardVisible(heardNow, stageNow(), Date.now()), quiet: quietNow, speaking, paused, cardOpen, asking: asked !== null, typing: !!typing && !typing.fix && !typing.edit });
  const elapsed = stageNow() === "working" && runStarted && Date.now() - runStarted > ELAPSED_AFTER_MS ? V.elapsed(runStarted) : "";
  const v = C.view(p, transcriptText, elapsed, paused);
  // A6: with captions on, the speaking pill shows the words being said, and how to hide them.
  const captioned = p === "speaking" && caption !== "";
  if (captioned) Object.assign(v, { label: caption, sub: "Captions · say “captions off” to hide" });
  capsuleEl.toggleAttribute("data-captions", captioned);
  const was = capsuleEl.dataset.p;
  capsuleEl.dataset.p = p;
  stage.dataset.presence = p;
  if (capLabel.textContent !== v.label) capLabel.textContent = v.label;
  const sub = tail(v.sub);
  if (capSub.textContent !== sub) capSub.textContent = sub;
  if (was !== p) {
    capRing.replaceChildren(p === "paused-mic" ? icon("slash") : p === "paused-locked" ? icon("lock") : "");
    if (v.button === "stop") capBtn.replaceChildren(icon("stop"), "Stop", el("kbd", {}, "Esc"));
    else if (v.button === "resume") capBtn.replaceChildren(icon("play"), "Resume");
    capBtn.hidden = v.button === null;
    capBtn.dataset.action = v.button ?? "";
    scheduleRegions();
  }
  // A12: the glance needs the pointer on the orb; otherwise only a capsule with a button takes it.
  const hit = v.clickable || explore.orb_glance;
  if (hit !== capsuleEl.hasAttribute("data-hit")) {
    capsuleEl.toggleAttribute("data-hit", hit);
    scheduleRegions();
  }
}

capsuleEl.addEventListener("click", (ev) => {
  if ((ev.target as HTMLElement).closest("button")) return;  // Stop / Resume act on their own
  if (expanded) foldExpanded();
  else if (!typing) toggleTyping();  // seams decision 4: a click on the capsule opens the text box; the hotkey stays
});

capBtn.addEventListener("click", () => {
  if (capBtn.dataset.action === "stop") stopSpeaking();
  else if (capBtn.dataset.action === "resume") client.send({ type: "listen", data: { on: true } });
});

function stopSpeaking(): void {
  client.send({ type: "speech.stop", data: {} });
}

// ---- rendering ---------------------------------------------------------------

/** A new request: forget the last one's steps, artifacts and timers. */
function resetRun(keepRequest: boolean): void {
  steps = [];
  if (!keepRequest) {
    request = "";  // the transcript of a request that skipped "listening" arrived just before
    typed = false;
    heardClip = null;
    agent = null;  // the "state" message that starts a run sets it just before
  }
  current = null;
  runStarted = 0;
  artifacts = new Map();
  viewing = undefined;
  lastConfirm = null;
  fullDraft = false;
  runVoice = null;
  quiet = false;
  question = null;
}

/** Debug builds: a broken presenter rule is reported with the messages that led to it. */
function checkPresenter(): void {
  syncStage();
  if (!inFrame) reportScreen();
  syncTypingNotice();
  if (!debugEnabled) return;
  const broken = P.violations(pres);
  if (broken.length) console.warn("[overlay] presenter rule broken:", broken, "after", recent.slice(-12));
}

/** The stage, Esc and the capsule follow the presenter, whatever changed it. */
function syncStage(): void {
  const now = stageNow();
  if (stage.dataset.state === now) return;
  stage.dataset.state = now;
  void syncEscape();
  drawCapsule();
}

/** The card's time bar and sticky state follow the presenter's deadline. */
function showDeadline(): void {
  const fadeAt = pres.card.fadeAt;
  card.classList.toggle("card--sticky", fadeAt === null && !ACTIVE.has(stageNow()));
  if (fadeAt !== null) card.style.setProperty("--fade-ms", `${Math.max(0, fadeAt - Date.now())}ms`);
  card.classList.toggle("card--paused", pres.pausedLeft !== null);
  // The confirm card's bar is its countdown, the question card's is in its pill: not this one.
  const own = card.classList.contains("card--confirm") || card.classList.contains("card--question");
  const bar = card.querySelector<HTMLElement>(":scope > .timebar");
  if (bar && !own) bar.hidden = fadeAt === null;
}

/** An answer, error or notice is being drawn: ``false`` means it mustn't be (busy screen, or stale). */
function presentAnswer(kind: "result" | "error" | "notice", ms: number | null, runId?: string, threadId?: string, summary?: string): boolean {
  const r = P.onAnswer(pres, { kind, runId, threadId, summary, ms }, Date.now());
  pres = r.p;
  checkPresenter();
  return r.shown;
}

/** Tell the backend what is drawn (screen.ts) when it changed, or ``always`` after a card frame. */
function reportScreen(always = false): void {
  const now = P.drawn(pres, frameN, Q.askVisible(asked, stageNow(), pres.focus) ? asked!.id : "");
  const key = JSON.stringify({ ...now, n: 0 });
  if (!always && key === told) return;
  told = key;
  client.send({ type: "screen", data: now });
}

// ---- other requests: edges behind the card (ADR-018) ----------------------------------

const ROW_STATE: Record<string, string> = {
  queued: "Waiting to start",
  idle: "Starting",
  listening: "Listening",
  transcribing: "Transcribing",
  confirm: "Needs your OK",
  // Swift asked and listens for the answer: never "Working on it" (owner check 144, 2026-11-09).
  asking: "Waiting for your answer",
  result: "Ready to read",
  error: "Didn't finish",
  done: "Stopped",
};

function onRuns(data: Extract<Inbound, { type: "runs" }>["data"]): void {
  const rows: P.Row[] = data.rows.map((r) => ({
    runId: r.run_id, threadId: r.thread_id, title: r.title, state: r.state, activity: r.activity, app: r.app,
    startedMs: r.started_ms, summary: r.summary, words: r.words, steps: r.steps,
  }));
  // The card on screen, if this sends it behind: its edge starts there.
  const onCard = pres.focus ?? pres.card.runId;
  if (onCard && onCard !== data.focus && card.classList.contains("card--in")) deckDraw.frontLeaving(onCard, card.getBoundingClientRect());
  // Another request's card comes next: its words and its clock, and nothing left of the last one's.
  const words = D.wordsComingForward(pres.rows, onCard, data.focus);
  if (words !== null) {
    const started = pres.rows.find((r) => r.runId === data.focus)!.startedMs;
    resetRun(true);
    request = words;
    typed = false;
    heardClip = null;  // another request's words: its clip isn't known here
    forward = { runId: data.focus!, startedMs: started };
  }
  if (Panes.editRowEnded(typing?.edit, data.rows)) closeEdit();  // its run ended behind, so no result comes (PR #9 review 1)
  pres = P.onRuns(pres, data.focus, rows, data.waiting);
  checkPresenter();
  setLive(L.onRows(live, rows, Date.now()));
  if (pres.focus !== promoted) promoted = null;
  deck = D.onRows(deck, pres.focus, pres.rows, Date.now(), onCard);
  window.setTimeout(drawRows, D.EDGE_DELAY_MS);  // a young request's edge is due then...
  window.setTimeout(drawRows, D.EDGE_DELAY_MS + D.ACK_MS + 20);  // ...and settles then
  drawRows();
}

function rowLabel(r: P.Row): string {
  if (r.state === "working") return activityLabel(null, (r.activity ?? undefined) as Activity | undefined, false, r.app);
  const label = ROW_STATE[r.state] ?? "Working on it";
  return r.summary && (r.state === "error" || r.state === "done") ? `${label}: ${r.summary}` : label;
}

const deckDraw = new DeckDraw({
  list: rowsEl,
  label: rowLabel,
  focus: askFocus,
  watch: (r) => (L.find(live, r.runId)?.open ? liveAction("live-close", r.runId) : openLive(r.runId, r.title, r.words ?? "")),
  watching: (r) => !!L.find(live, r.runId)?.open,
  unfold: () => card.querySelector<HTMLElement>('.show-all[aria-expanded="true"]')?.click(),
  landingFrom: () => capsuleEl.getBoundingClientRect(),
});

/** The one way the other requests are drawn: the harness shows what the owner sees. */
function drawRows(): void {
  // Read more folds the deck; so does a compact confirm that still doesn't fit (ADR-019 §8.6, dress.ts).
  // Expanded into the workspace, the card has left the deck's space: it doesn't fold (owner, 2026-11-24).
  const view = D.deckView(deck, pres.rows, Date.now(), (expanded && !workspace) || stage.hasAttribute("data-fold-deck"));
  // The card gives way, so it never pushes the deck off the window.
  stage.style.setProperty("--deck-h", `${view.height}px`);
  deckDraw.draw(view, D.keyOf(deck, pres.focus));
  scheduleRegions();
}

/** A3: on a call (or, ADR-023, watching) with Swift holding, nothing waiting is shown or can be opened: the moon pill
 * counts it instead. */
const holding = (): boolean => !!presence?.call || !!presence?.watching;
const holdWhy = (): Hold.Why => (presence?.call ? "call" : "watching");
const shownStack = (): S.StackView | null => Hold.visible(holding(), S.stackView(stack, Date.now()));

/** The panes wanted now: the reader, the stack, the text box, the tray menu and the live views. */
const wanted = (): Panes.PaneSpec[] => {
  const view = shownStack();
  return Panes.wantedPanes(reader, {
    stack: view && { ...view, mainX: Math.round(window.screenX + window.innerWidth / 2) }, typing, tray, live: L.openRuns(live).map((r) => ({ ...L.view(r), place: watchPlace })),
    history: historyOpen && !holding() ? S.historyView(stack, Date.now()) : null,
    workspace: workspace && { ...workspace, pinned: stack.items.some((i) => i.id === `pinned:${workspace?.runId}`) },
  });
};

// One change at a time, and a window nobody wants is closed even if it opened late (bug 1).
const paneHost: Panes.PaneHost = {
    open: (spec) => {
      const { w, h } = Panes.paneSize(spec);
      // The text box opens clear of the card on screen ("Change" on a confirm card, owner checks 2026-11-04).
      const r = spec.kind === "type" && card.classList.contains("card--in") ? card.getBoundingClientRect() : null;
      const edges = rowsEl.hidden ? r : rowsEl.getBoundingClientRect();  // the deck is part of the card
      const at = r && edges && r.height > 0 ? [Math.min(r.top, edges.top), Math.max(r.bottom, edges.bottom)] : null;
      if (spec.kind === "type") typeOpening = true;
      return invoke("open_pane", { label: spec.label, kind: spec.kind, index: spec.index, w, h, card: at })
        .finally(() => { if (spec.kind === "type") typeOpening = false; })
        // B9: a new watch opens where the last one was put (D3); beside is open_pane's own place.
        .then(() => (spec.kind === "live" && watchPlace !== "beside" ? invoke("place_watch", { label: spec.label, place: watchPlace }) : undefined));
    },
    close: (label) => void invoke("close_pane", { label }).catch(() => {}),
    send: (label, view) => sendPane(label, view),
};
/** overlay.log (OC492-03): structure only (labels, ids, modes, error classes), never what a pane shows. */
function trace(line: string): void {
  void invoke("log_line", { line }).catch(() => {});
}

const paneSync = new Panes.PaneSync(
  paneHost,
  wanted,
  (err) => {
    // No pane windows here (the dev harness, or an older shell): the stack beside the card instead.
    console.warn("[overlay] pane windows unavailable:", err);
    trace(`panes unavailable ${Panes.errorClass(err)}`);
    paneWindows = false;
    reader = null;
    if (workspace) {
      workspace = null;  // Expand stays in place, on the card, as Show all did
      card.classList.remove("card--away");
    }
    typing = null;
    redrawConfirm();  // an edit pane that couldn't open leaves the card's Send on
    tray = null;
    drawRows();
    drawStackInline();
    drawLiveInline();
  },
  (line) => trace(`panes ${line}`),
);
const panes = paneSync.shown;

/** Open, update and close pane windows to match the presenter, the reader, the stack and the text box. */
function syncPanes(): Promise<void> {
  return paneWindows ? paneSync.sync() : Promise.resolve();
}

/** A pane window Swift doesn't want (left over from an older shell or a lost close): closed. */
async function sweepPanes(): Promise<void> {
  if (!paneWindows) return;
  if (paneSync.busy) {
    trace("panes sweep skipped: busy");
    return;
  }
  try {
    const open = await invoke<string[]>("pane_labels");
    for (const label of paneSync.strays(open)) {
      trace(`panes stray ${label}`);
      void invoke("close_pane", { label }).catch(() => {});
    }
    // OC492-03: and the reverse, a window believed open that is gone (else the next view goes to no window).
    const lost = paneSync.lost(open);
    if (lost.length) {
      trace(`panes lost [${lost.join(",")}]`);
      void syncPanes();
    }
  } catch {
    // An older shell without pane_labels: nothing to sweep.
  }
}

function sendPane(label: string, view: Panes.PaneView): void {
  void emitTo(label, "pane", { label, view }).catch(() => {});
}

type PaneAction = {
  label: string; action: string; runId?: string; id?: string; item?: StackAction; text?: string; value?: string;
};

void listen<PaneAction>("pane-action", ({ payload }) => {
  if (payload.action === "ready" || payload.action.endsWith("-close")) trace(`pane-action ${payload.label} ${payload.action}`);
  switch (payload.action) {
    case "ready": {
      const view = panes.get(payload.label);
      if (view && payload.label === Panes.paneLabel("type") && typeKeyAt) {
        // How long the owner waited: the key to the box's page being up (owner check C).
        void invoke("log_line", { line: `typing box up ${Math.round(performance.now() - typeKeyAt)} ms after the key` }).catch(() => {});
        typeKeyAt = 0;
      }
      trace(`pane-action ${payload.label} ready: ${view ? `view ${view.kind} sent` : "nothing to show: closing"}`);
      if (view) sendPane(payload.label, view);
      else void invoke("close_pane", { label: payload.label }).catch(() => {});  // nothing for it to show
      break;
    }
    case "stack-expand":
      stack = S.expand(stack);
      void syncEscape();
      void syncPanes();
      break;
    case "stack-collapse":
      collapseStack();
      break;
    case "history-open":
      setHistory(true);
      break;
    case "history-close":
      setHistory(false);
      break;
    case "workspace-minimize":
      foldExpanded();
      break;
    case "workspace-size":
      try { localStorage.setItem(WORKSPACE_W_KEY, String(Number(payload.value) || "")); } catch { /* not kept: the content's width next time */ }
      break;
    case "stack-at":
      stackAt = Number(payload.value);
      break;
    case "stack-item":
      if (payload.id && payload.item) stackAction(payload.id, payload.item);
      break;
    case "type-send": {
      // TYPE-05: only an open box sends; the dying window's second Enter finds none.
      if (!typing) break;
      const text = payload.text ?? "";
      if (text.trim() && !client.send({ type: "text", data: { text, thread_id: typing.follows ? typingThread : null } })) {
        // TYPE-04: not connected. The box stays, the words are kept, and it says so.
        typedDraft = text;
        typing = { ...typing, draft: text, notice: "Reconnecting. Your words are kept." };
        void syncPanes();
        break;
      }
      typedDraft = "";
      closeTyping();
      break;
    }
    case "type-focus":
      if (typing) {
        typeFocused = true;
        typeKeyAt = 0;  // it has drawn: only a page with its view says this
      }
      break;
    case "type-draft":
      // TYPE-03: the box tells its words as they change, so nothing depends on a dying window's last report.
      if (!typing) break;
      typedDraft = payload.text ?? "";
      if (typing.notice) {
        typing = { ...typing, notice: undefined };
        void syncPanes();
      }
      break;
    case "type-close":
      if (!typing) break;  // TYPE-03: a late report from a window already gone brings nothing back
      typedDraft = payload.text ?? typedDraft;
      closeTyping();
      break;
    // The fix pane (heardfix.ts): a correction saved, a label only; or closed unsaved.
    case "fix-save":
      if (typing?.fix) saveFix(typing.fix.clip, typing.fix.heard, payload.text ?? "", payload.value || null);
      closeTyping();
      break;
    case "fix-close":
      closeTyping();
      break;
    // The edit pane (CAMP2-02): Done sends the owner's subject and body for its card; the backend makes a new version.
    // The pane's text as it changes: kept per draft, so a closed pane or a new card doesn't lose it (PR #6 review 2, 7).
    case "edit-draft":
      if (typing?.edit) editKept.set(typing.edit.draft, { subject: payload.value ?? "", body: payload.text ?? "" });
      break;
    // Done: the pane stays, waiting, until the new card arrives (it closes then) or the backend says why not.
    case "edit-save":
      if (!typing?.edit) break;
      editKept.set(typing.edit.draft, { subject: payload.value ?? "", body: payload.text ?? "" });
      client.send({ type: "draft.edit", data: { request_id: typing.edit.request, subject: payload.value ?? "", body: payload.text ?? "" } });
      setEdit({ sent: true, note: undefined });
      break;
    // Cancel or Esc: the edit is dropped.
    case "edit-close":
      closeEdit();
      break;
    case "type-tab":
      // "0": typing again puts the keyboard back in the text.
      keyOn = payload.value === "0" ? null : K.step(keyedButtons().map((b) => b.dataset.key!), keyOn, payload.value === "-1" ? -1 : 1);
      syncKeyed();
      break;
    case "type-space": {
      // Space on a card that has the keyboard: its mic button, if it has one (items 4, 15); never another button.
      const mic = card.querySelector<HTMLButtonElement>(".card-mic");
      if (!mic || !keyOn) break;
      keyOn = null;
      typedDraft = payload.text ?? typedDraft;
      mic.click();
      closeTyping();
      break;
    }
    case "type-press": {
      // Enter on the button Tab reached presses it: the mouse's own click, with its guards (decision 2).
      const pressed = keyedButtons().find((b) => b.dataset.key === keyOn);
      keyOn = null;
      if (!pressed) {
        syncKeyed();
        break;
      }
      typedDraft = payload.text ?? typedDraft;
      pressed.click();
      if (!typing?.edit) closeTyping();  // Edit turns this box into the edit pane (CAMP2-02)
      break;
    }
    case "live-close":
    case "live-stop":
    case "live-app":
    case "live-answer":
    case "live-touch":
    case "live-dock":
      if (payload.runId) liveAction(payload.action, payload.runId);
      break;
    case "open":
    case "touch":
      reader = Panes.touchReader(reader, Date.now());
      void syncPanes();
      break;
    case "close":
      reader = null;
      void syncPanes();
      break;
    case "tray":
      void trayAction(payload.value ?? "", payload.text);
      break;
    case "tree-open":  // B13, from the reader: the backend checks the path against what it verified
      if (payload.text && (payload.value === "open" || payload.value === "reveal")) client.send({ type: "tree.open", data: { path: payload.text, how: payload.value } });
      break;
  }
});

function collapseStack(): void {
  stack = S.collapse(stack);
  void syncEscape();
  void syncPanes();
  drawStackInline();
}

/** Open, skip or end something in the waiting stack (or the card on screen, from its buttons). */
function stackAction(id: string, action: StackAction): void {
  stack = S.afterAction(stack, action);
  if (id.startsWith("failed:")) return failedAction(id, action);
  client.send({ type: "stack.action", data: { id, action } });
  void syncEscape();
  void syncPanes();
  drawStackInline();
}

/** Without pane windows (the dev harness): the stack is drawn under the card, as its pane would. */
const stackEl = document.getElementById("stack");
function drawStackInline(): void {
  if (!stackEl) return;
  const view = paneWindows ? null : shownStack();
  stackEl.hidden = !view;
  if (!view) {
    stackEl.replaceChildren();
    scheduleRegions();
    return;
  }
  keepScroll(stackEl, ".stack-list", () => stackEl.replaceChildren(
    view.expanded
      ? el("div", { "data-hit": true }, V.stackOpen(view, {
          item: stackAction, collapse: collapseStack, selected: stackSelected, unfold: !stackEl.querySelector(".stack-open"), history: () => setHistory(true),
          select: (id) => { stackSelected = id; for (const row of stackEl.querySelectorAll<HTMLElement>(".stack-row")) row.setAttribute("aria-selected", String(row.dataset.id === id)); },
        }))
      : el("div", { "data-hit": true }, V.stackClosed(view, {
          tabindex: "0",
          onclick: () => {
            stack = S.expand(stack);
            void syncEscape();
            drawStackInline();
          },
        }, { item: stackAction, history: () => setHistory(true) })),
    ...(historyOpen ? [el("div", { "data-hit": true, class: "history-inline" }, V.historyPanel(S.historyView(stack, Date.now()), { item: stackAction, close: () => setHistory(false) }))] : []),
  ));
  scheduleRegions();
}

// History (owner, 2026-11-24): the sidebar from the right edge, opened by the link under the stack or "show my history".
let historyOpen = false;
function setHistory(open: boolean): void {
  if (historyOpen === open) return;
  historyOpen = open;
  void syncPanes();
  drawStackInline();
}

// The backend's stack, before the timers still counting join it as RUNNING rows (B14).
let backendStack: S.Stack["items"] = [];
function onStackMessage(items: S.Stack["items"]): void {
  backendStack = items;
  const before = new Set(stack.items.map((i) => i.id));
  if (items.some((i) => !before.has(i.id) && S.waits(i))) joinedStackAt = Date.now();
  const now = Date.now();
  stack = S.onStack(stack, [...timers.filter((t) => t.due_ms > now).map(S.timerEntry), ...items, ...failedStack.map((f) => f.entry)], now);
  void syncEscape();
  void syncPanes();
  drawStackInline();
  drawHold();
}

// ---- typing to Swift (ADR-015 §10) ----------------------------------------------------------

// The conversation the open text box follows up (the one on screen when it opened).
let typingThread: string | null = null;
/** The text box's window has told us it has the keyboard (TYPE-07). Until it does, a press asks for it. */
let typeFocused = false;
/** When the typing key last arrived (performance.now), until the box's page is up: for the log. */
let typeKeyAt = 0;
const TYPE_UNSEEN_MS = 10_000;
/** The text box's window is being built: a press now is the same press again, not "close". */
let typeOpening = false;

/** A confirm card is open (and on screen): the text box says typing can't approve it. */
const confirmOpen = (): boolean => pres.pendingConfirm !== null && pres.held === null;

/** The hotkey or the tray: open the text box (or close it, if it's open). */
function toggleTyping(): void {
  // TYPE-11: what a press found, so a box that "didn't show" can be read back from overlay.log.
  trace(`type toggle open=${!!typing} building=${typeOpening} up=${!typeKeyAt} focused=${typeFocused}`);
  if (typing) {
    if (typeOpening) return;  // TYPE-02: the window is still being built; a second press isn't "close"
    // TYPE-07: open without the keyboard (Windows refused it, or the window died): this press takes it. The next closes.
    const takeKeyboard = (): void => {
      typeFocused = true;
      const spec = wanted().find((s) => s.kind === "type");
      if (spec) void paneHost.open(spec).catch(() => { typeFocused = false; });
    };
    if (typing.fix || typing.edit || !paneWindows) closeTyping();
    // TYPE-11: open_pane answers before the box is drawn (1-4 s on a first open), and until then it can't be seen: a
    // press takes the keyboard, never closes. Bounded, so a page that never loads can still be closed.
    else if (!typeFocused || (typeKeyAt && performance.now() - typeKeyAt < TYPE_UNSEEN_MS)) takeKeyboard();
    else {
      // REV-TYPE-01: it had the keyboard, but its window may have gone without a blur (Alt+F4): look before closing.
      typeOpening = true;  // a press while we look is this press again
      const label = Panes.paneLabel("type");
      void invoke<string[]>("pane_labels")
        .then((open) => open.includes(label), () => true)  // an older shell can't say: close, as before
        .then((there) => {
          typeOpening = false;
          if (!typing) return;
          if (there) closeTyping();
          else takeKeyboard();  // open_pane forgets the stale entry and builds a new box
        });
    }
    return;
  }
  typeFocused = false;
  typeKeyAt = performance.now();
  const onScreen = ["result", "error", "confirm", "working"].includes(pres.card.kind) ? pres.card.threadId ?? pres.threadId : null;
  typingThread = onScreen;
  const follows = onScreen && pres.lastAnswer?.threadId === onScreen ? pres.lastAnswer.text : null;
  typing = { kind: "type", draft: typedDraft, follows, confirm: confirmOpen(), ...typeContext() };
  drawCapsule();  // the orb answers the key at once, before any window exists
  syncKeyed();
  if (!paneWindows) {
    // The dev harness has no pane windows: a prompt stands in for the text box.
    const text = window.prompt(confirmOpen() ? "Type a change (typing can't approve)" : "Type to Swift");
    typing = null;
    drawCapsule();
    if (text?.trim()) client.send({ type: "text", data: { text, thread_id: follows ? onScreen : null } });
    return;
  }
  void syncEscape();  // Esc belongs to the text box while it's open
  void syncPanes();
}

/** What Enter does besides send (TYPE-08): Swift's question on screen, or a request working. */
const typeContext = (): { ask: string | null; working: boolean } => ({
  ask: Q.askVisible(asked, stageNow(), pres.focus) ? asked!.question : question && stageNow() === "result" ? A.plainText(question.data.summary) : null,
  working: stageNow() === "working",
});

/** The box's "Typing can't approve" row, and what Enter does, follow the card. */
function syncTypingNotice(): void {
  if (!typing || typing.fix || typing.edit) return;
  const next = { confirm: confirmOpen(), ...typeContext() };
  if (!!typing.confirm === next.confirm && (typing.ask ?? null) === next.ask && !!typing.working === next.working) return;
  typing = { ...typing, ...next };
  void syncPanes();
}

/** A7, keyboard entry: the owner's hotkey (and only it, never a card appearing) opens the text box with the
 * ring on the text, never on a button (A7-01: the chord ends in Enter, held or repeating, and the first button is
 * Approve). The text box is the one window that takes the keyboard (CLAUDE.md); a deliberate Tab walks onto the
 * card's buttons, Enter presses the one reached as its own click (Approve keeps its 400 ms guard), and the box
 * closes after the press or on Esc, so Windows gives the keyboard back to the app it came from. */
function enterCard(): void {
  const keys = keyedButtons().map((b) => b.dataset.key!);
  if (!keys.length || !paneWindows) return;  // nothing to press, or no text box here: nothing takes the keyboard
  if (!typing) toggleTyping();
  keyOn = null;  // on the text: a second, deliberate key (Tab) is what reaches a button
  syncKeyed();
}

function closeTyping(): void {
  if (!typing) return;
  const editing = !!typing.edit;
  typing = null;
  typeFocused = false;
  typingThread = null;
  keyOn = null;
  drawCapsule();
  syncKeyed();
  void syncEscape();
  void syncPanes();
  if (editing) redrawConfirm();  // its Send comes back
}

// ---- the keyboard on the card's own buttons (foundation decision 2, keyed.ts) ----------------

// The card button the text box's Tab reached (``data-key``: the card's id and the button), or null: the text.
let keyOn: string | null = null;

/** The card's buttons Tab reaches, in Tab order (``data-tab``, then as drawn): only ones shown and pressable. */
const keyedButtons = (): HTMLButtonElement[] =>
  [...card.querySelectorAll<HTMLButtonElement>("button[data-key]")]
    .filter((b) => !b.disabled && b.getClientRects().length > 0)
    .sort((a, b) => Number(a.dataset.tab ?? 0) - Number(b.dataset.tab ?? 0));

/** The ring follows the card: drawn again, the same button keeps it; gone (or another card), it's back to
 * the text. The text box says what Enter will press. */
function syncKeyed(): void {
  const buttons = typing && !typing.fix && !typing.edit ? keyedButtons() : [];  // fix and edit mode: Tab never reaches the card
  const on = buttons.find((b) => b.dataset.key === keyOn) ?? null;
  keyOn = on?.dataset.key ?? null;
  card.querySelectorAll(".btn--keyed").forEach((b) => b.classList.remove("btn--keyed"));
  on?.classList.add("btn--keyed");
  if (!typing) return;
  const onCard = on?.textContent?.trim() || null;
  const reach = buttons.length > 0;
  if ((typing.onCard ?? null) === onCard && !!typing.reach === reach) return;
  typing = { ...typing, onCard, reach };
  void syncPanes();
}

// ---- the live view of a request (ADR-017 §7) -----------------------------------------------

const watchedNow = (id: string | null | undefined): boolean => !!id && !!L.find(live, id)?.open;
function setLive(next: L.Live): void {
  if (next === live) return;
  const watched = (l: L.Live): boolean => !!pres.runId && !!L.find(l, pres.runId)?.open;
  const toggled = watched(next) !== watched(live);
  const openIds = (l: L.Live): string => l.runs.filter((r) => r.open).map((r) => r.runId).join();
  const anyToggled = openIds(next) !== openIds(live);
  live = next;
  if (anyToggled) {
    // One rule (toggle.ts): every Watch / Check sources button says what its next press does.
    for (const b of card.querySelectorAll<HTMLElement>(".caveat-sources")) paintToggle(b, watchedNow(pres.runId), SOURCES);
    drawRows();
  }
  if (toggled && stageNow() === "working") renderWorking();  // its Watch button comes and goes
  // B10: while its watch is open the card never fades; its reading time starts once the watch closes.
  if (toggled) setHold(!watched(next));
  if (paneWindows) void syncPanes();
  else drawLiveInline();
}

/** When a request started, by the clock its card or row shows (0: unknown), so its live view counts from the same time. */
function runStart(runId: string): number {
  return runId === pres.runId && runStarted ? runStarted : pres.rows.find((r) => r.runId === runId)?.startedMs ?? 0;
}

// B9: where the watch sits, the last place chosen (D3).
let watchPlace: L.WatchPlace = (() => {
  try {
    const kept = localStorage.getItem("swift.watchPlace");
    return kept === "docked" || kept === "mini" ? kept : "beside";
  } catch {
    return "beside";
  }
})();

// A8, "Watch opens": requests whose watch was opened or closed once; it never opens by itself again for them.
const watchSeen = new Set<string>();
// A row still working (not waiting its turn, not on an OK card, not ended).
const WORKING_ROW = (state: string): boolean => !["queued", "confirm", "listening", "result", "error", "done"].includes(state);

/** A8: each second, a running request's watch opens by itself as the owner chose ("When it writes", "Long
 * requests"); "When I ask" (the default) never does. */
function autoWatch(now: number): void {
  if (display.watch === "ask") return;
  const running = [
    ...(pres.runId && stageNow() === "working" && L.watchable(steps.length) ? [{ runId: pres.runId, title: clipLine(request, 60), words: request, startedMs: runStarted }] : []),
    ...pres.rows.filter((r) => WORKING_ROW(r.state) && L.watchable(r.steps)).map((r) => ({ runId: r.runId, title: r.title, words: r.words ?? "", startedMs: r.startedMs })),
  ];
  for (const r of running) {
    if (r.startedMs && Dsp.watchOpens(display, !!L.find(live, r.runId)?.written, now - r.startedMs, watchSeen.has(r.runId))) openLive(r.runId, r.title, r.words);
  }
}

/** A8, "Speak answers": the owner's choice on this PC, or config.yaml's ("default"). The backend keeps config's
 * own "never" (speech off) whatever this says. */
const sendSpeak = (): void => void client.send({ type: "speak", data: { replies: display.speak } });

/** Watch: the live view of a request, beside the card. The backend hears of it for the log only. */
function openLive(runId: string, title: string, words: string): void {
  watchSeen.add(runId);
  setLive(L.since(L.watch(live, runId, title, words, Date.now()), runId, runStart(runId)));
  client.send({ type: "watch", data: { run_id: runId, open: true } });
}

function liveAction(action: string, runId: string): void {
  const r = L.find(live, runId);
  switch (action) {
    case "live-close":
      watchSeen.add(runId);
      setLive(L.close(live, runId));
      client.send({ type: "watch", data: { run_id: runId, open: false } });
      break;
    case "live-stop":
      client.send({ type: "run.stop", data: { run_id: runId } });
      break;
    case "live-app":
      client.send({ type: "live.app", data: { run_id: runId } });
      break;
    case "live-touch":
      setLive(L.touch(live, runId, Date.now()));
      break;
    case "live-dock":
      // B9: the next place, kept for the next watch too (D3: reuse the last).
      watchPlace = L.nextPlace(watchPlace);
      try { localStorage.setItem("swift.watchPlace", watchPlace); } catch { /* kept until restart */ }
      void invoke("place_watch", { label: Panes.paneLabel("live", runId), place: watchPlace }).catch(() => {});
      void syncPanes();
      break;
    case "live-answer":
      // The whole answer when this window has it; else that request forward.
      if (r?.ended && L.answerOpens(r, runId === pres.runId, pres.rows.some((row) => row.runId === runId)) === "reader") {
        if (paneWindows) {
          reader = Panes.openReader(r.title, r.ended.summary, r.ended.details, runId, Date.now());
        } else askFocus(runId);
      } else askFocus(runId);
      setLive(L.close(live, runId));
      client.send({ type: "watch", data: { run_id: runId, open: false } });
      break;
  }
}

/** Without pane windows (the dev harness): the open live views beside the card. */
const liveEl = document.getElementById("live");
function drawLiveInline(): void {
  if (!liveEl) return;
  const views = paneWindows ? [] : L.openRuns(live).map((r) => ({ ...L.view(r), place: watchPlace }));
  liveEl.hidden = views.length === 0;
  const tops = new Map([...liveEl.querySelectorAll<HTMLElement>("[data-run]")].map((n) => [n.dataset.run, n.querySelector<HTMLElement>(".live-body")?.scrollTop ?? 0]));
  const docs = new Map([...liveEl.querySelectorAll<HTMLElement>("[data-run] .live-doc")].map((d) => [d.closest<HTMLElement>("[data-run]")!.dataset.run,
    d.scrollHeight - d.scrollTop - d.clientHeight < 24 ? null : d.scrollTop]));
  liveEl.replaceChildren(...views.map((v) => {
    const node = el("div", { "data-hit": true, "data-run": v.runId }, V.liveCard(v, {
      close: () => liveAction("live-close", v.runId),
      stop: () => liveAction("live-stop", v.runId),
      link: (url) => void invoke("open_link", { url }).catch(() => window.open(url, "_blank", "noopener")),
      app: () => liveAction("live-app", v.runId),
      answer: () => liveAction("live-answer", v.runId),
      dock: () => { liveAction("live-dock", v.runId); drawLiveInline(); },
    }));
    return node;
  }));
  for (const node of liveEl.querySelectorAll<HTMLElement>("[data-run]")) {
    const body = node.querySelector<HTMLElement>(".live-body");
    if (body) body.scrollTop = tops.get(node.dataset.run) ?? 0;
    // What is being written follows its newest paragraph, unless the owner scrolled up in it.
    const doc = node.querySelector<HTMLElement>(".live-doc");
    const kept = docs.get(node.dataset.run);
    if (doc) doc.scrollTop = kept ?? doc.scrollHeight;
  }
  scheduleRegions();
}

function askFocus(runId: string): void {
  promoted = runId;
  client.send({ type: "focus", data: { run_id: runId } });
}

// ---- the tray menu (ADR-017) --------------------------------------------------------------------

/** One line for the tray: whether Swift is listening, and why not. */
function trayStatus(): string {
  if (connection.phase === "starting") return "Starting…";
  if (connection.phase === "lost") return "Reconnecting…";
  if (connection.phase === "failed") return "Stopped. The logs say why.";
  const paused = C.pausedBy(presence);
  if (presence?.call) return "Holding · You're on a call";  // A3: cards and speech wait until it ends
  if (presence?.watching) return "Holding · You're watching";  // ADR-023: until it ends, or you ask Swift
  if (paused === "mic") return "Not listening · Mic off";
  if (paused === "locked") return "Not listening · Screen locked";
  if (paused === "asleep") return "Not listening · PC was asleep";
  if (presence?.wake && presence.listening) return "Listening for “Hey Swift”";
  return `Hold ${pttText()} to talk`;
}

async function openTray(): Promise<void> {
  if (!paneWindows) return;
  try {
    const prefs = await invoke<{ anchor: string; smart: boolean }>("get_prefs");
    tray = { kind: "tray", status: trayStatus(), paused: !!presence?.paused, asking: !!presence?.asking, anchor: prefs.anchor, smart: prefs.smart, typeKey: typeSpec || null, typeTaken, display };
  } catch {
    return;  // an older shell: its native menu
  }
  void syncPanes();
}

function refreshTray(): void {
  if (!tray) return;
  tray = { ...tray, typeTaken, status: trayStatus(), paused: !!presence?.paused, asking: !!presence?.asking };
  void syncPanes();
}

async function trayAction(op: string, value?: string): Promise<void> {
  switch (op) {
    case "anchor":
      if (value) await invoke("set_anchor", { anchor: value }).catch(() => {});
      if (tray && value) tray = { ...tray, anchor: value };
      break;
    case "smart": {
      const on = !(tray?.smart ?? true);
      await invoke("set_smart", { on }).catch(() => {});
      if (tray) tray = { ...tray, smart: on };
      break;
    }
    case "stop-asking":
      // Modes §3: a click turns "ask me about everything" off; presence then says so (the tray shows it now).
      client.send({ type: "asking", data: { on: false } });
      if (tray) tray = { ...tray, asking: false };
      break;
    case "pause":
      client.send({ type: "listen", data: { on: !!presence?.paused } });
      tray = null;
      break;
    case "type":
      tray = null;
      toggleTyping();
      break;
    case "display":
      // A8: how Swift shows things, chosen in the tray (kept on this PC).
      display = Dsp.choose(display, value ?? "");
      Dsp.save(display, localStorage);
      applyDisplay();
      if (value?.startsWith("speak:")) sendSpeak();
      if (tray) tray = { ...tray, display };
      break;
    case "settings":
      tray = null;
      void invoke("open_settings").catch(() => {});
      break;
    case "restart":
      tray = null;
      restartSwift();
      break;
    // Saved recordings (audit B-06): the backend answers with a card.
    case "improve":
      tray = null;
      client.send({ type: "recordings", data: { action: "improve" } });
      break;
    case "clear-recordings":
      tray = null;
      client.send({ type: "recordings", data: { action: "clear" } });
      break;
    case "clear-answers":  // ADR-022: the kept answers (History and pins); the backend asks on its own card first
      tray = null;
      client.send({ type: "recordings", data: { action: "clear_answers" } });
      break;
    case "quit":
      void invoke("quit_app").catch(() => {});
      return;
    default:
      tray = null;  // closed (a click outside it)
  }
  void syncPanes();
}

void listen("tray-open", () => {
  if (tray) {
    tray = null;
    void syncPanes();
  } else void openTray();
});
// The native menu (right click): the same actions.
void listen<string>("tray-action", ({ payload }) => void trayAction(payload));

// ---- cards -----------------------------------------------------------------------------------

/** Earlier turns of this conversation, one line each, above the card (ADR-013 §4.2). */
/** A2: a follow-up keeps the card: the earlier answers fold under a "First answer" ghost, opened by hand. */
function threadLines(): HTMLElement | null {
  if (!pres.history.length) return null;
  const n = pres.history.length;
  const list = el("ul", { class: "thread", "aria-label": "Earlier in this conversation", hidden: true }, ...pres.history.map((t) => el("li", {}, t.text)));
  const toggle = el("button", { class: "btn btn--ghost btn--small thread-toggle", "aria-expanded": "false", onclick: (ev: Event) => {
    ev.stopPropagation();
    list.hidden = !list.hidden;
    toggle.setAttribute("aria-expanded", String(!list.hidden));
    scheduleRegions();
  } }, n === 1 ? "First answer" : `Earlier answers · ${n}`);
  return el("div", { class: "thread-wrap" }, toggle, list);
}

function setStage(next: UiState, runId: string | null = null, threadId: string | null = null): void {
  const change = P.onState(pres, next, runId, threadId);
  if (change.ignored) return;  // another request's news: its edge says it
  pres = change.p;
  checkPresenter();
  if (next === "result" || next === "error") {
    // Only announces its answer, which sets the card (or is refused) when it comes.
    if (!runId || runId === pres.card.runId) orb.stop();
    return;
  }
  if (ACTIVE.has(next)) card.classList.remove("card--sticky");
  // A new request, however it started (follow-up, correction, "hey Swift, X" in one breath).
  if (change.newRun && next !== "listening") resetRun(true);

  if (next === "listening") orb.listen();
  else if (next === "transcribing") orb.settle();
  else orb.stop();

  if (next === "listening") {
    resetRun(false);
    listenStarted = performance.now();
    loudest = 0;
    quietNow = false;
    transcriptText = "";
    card.replaceChildren();
    card.className = "card";
    card.removeAttribute("data-hit");
  }
  if (next === "working") {
    if (!runStarted) {
      lastStepAt = Date.now();
      runStarted = D.clockStart(forward, runId, lastStepAt);
      forward = null;
    }
    renderWorking();
  }
  if (next === "idle") hideCard();
  drawCapsule();
}

function showCard(node: HTMLElement, variant: string, role: "status" | "alert" = "status"): void {
  // A new card: whatever was opened with "Read more" is gone with the old one.
  if (expanded && !node.querySelector(".answer--open")) setExpanded(false);
  card.className = `card ${variant.split(" ").map((v) => (v.startsWith("card--") ? v : `card--${v}`)).join(" ")} card--in${hovering ? " card--hover" : ""}`;
  card.setAttribute("role", role);
  card.setAttribute("data-hit", "");
  card.replaceChildren(node, el("span", { class: "timebar", "aria-hidden": "true" }));
  for (const anim of card.getAnimations()) anim.cancel();  // on its way back into the capsule
  // It was an edge just now: one body, so the card grows out of it.
  const from = deckDraw.takeForward(D.keyOf(deck, pres.card.runId), Date.now());
  if (from) moveFrom(card, from, false, EDGE_MS);  // B7: an edge comes forward to be the card
  drawCapsule();
  // Scrolling a card that didn't fit holds it, like scrolling a long answer.
  node.addEventListener("scroll", () => noteScroll(), { passive: true });
  scheduleRegions();
  syncKeyed();
}

/** Every card is drawn here (card.ts, ADR-019 Step B): its inside from its spec, then shown, its time bar
 * following the presenter's deadline. */
function drawCard(spec: Card.CardSpec): void {
  showCard(Card.cardInside(spec), spec.look, spec.role);
  heardHint();
  showDeadline();
  if (spec.ownTime) card.querySelector<HTMLElement>(":scope > .timebar")!.hidden = true;
}

/** A line said on the card about what's going on now (the reply window, a hint), just above its footer. */
function lineAboveFoot(line: HTMLElement): void {
  const foot = card.querySelector(".card-foot");
  if (foot) foot.before(line);
  else (card.firstElementChild ?? card).append(line);
  scheduleRegions();
}

/** Where a card goes as it leaves: towards the stack if it has just joined it (a handoff between
 * windows, ADR-018 §3), otherwise back into the capsule it grew out of. */
function leavingFor(): DOMRect {
  if (stackAt === null || Date.now() - joinedStackAt > HANDOFF_MS) return capsuleEl.getBoundingClientRect();
  const r = card.getBoundingClientRect();
  const toward = stackAt < window.screenX + window.innerWidth / 2 ? -1 : 1;
  return new DOMRect(r.left + toward * 48, r.top, r.width, r.height);
}

function hideCard(): void {
  const shown = card.classList.contains("card--in");
  card.classList.remove("card--in");
  card.classList.add("card--out");
  card.removeAttribute("data-hit");
  drawCapsule();
  scheduleRegions();
  const clear = (): void => {
    if (!card.classList.contains("card--out")) return;
    card.replaceChildren();
    card.className = "card";
    scheduleRegions();
  };
  if (shown) {
    // B7: after a drain the deck closes up DECK_AFTER_DRAIN_MS later (the gone card holds its place till then).
    leaveTo(card, leavingFor(), draining ? () => window.setTimeout(clear, DECK_AFTER_DRAIN_MS) : clear, draining);
    // B7: the orb pulses once as a card folds into it.
    capsuleEl.classList.remove("capsule--pulse");
    void capsuleEl.offsetWidth;
    capsuleEl.classList.add("capsule--pulse");
  } else clear();
}

// The card in front is leaving because its reading time ran out (B7's drain), not a click or a new card.
let draining = false;

function dismiss(): void {
  const r = P.onDismiss(pres);
  pres = r.p;
  if (r.hide) setStage("idle");
}

/** Head row: how it was asked (mic or keyboard) · the owner's words · close. The whole card drags. */
function headRow(close: (() => void) | null = dismiss, label = "Close"): HTMLElement {
  const how = icon(typed ? "keyboard" : "mic");
  how.classList.add("head-icon");
  const flag = F.canFlag(heardClip, stageNow()) && request
    ? Card.iconButton("flag", "Heard that wrong? Correct it: it helps Swift learn your voice", openFix, { class: "icon-btn heard-flag" })
    : null;
  // A2: a follow-up on the same card says so: "then “…”".
  const said = request ? `${pres.history.length ? "then " : ""}“${request}”` : "";
  return el("header", { class: "card-head" }, how, el("p", { class: "words", title: request }, said), flag, close && Card.iconButton("x", label, close));
}

/** The flag on the heard words: the text box in fix mode, the heard words in it (heardfix.ts). A label only. */
function openFix(): void {
  if (!heardClip) return;
  const clip = heardClip, heard = request;
  writePref(F.HINT_KEY, "used");
  card.querySelector(".card-hint")?.remove();
  client.send({ type: "recordings", data: { action: "fix_open", clip } });
  if (!paneWindows) {
    // The dev harness has no pane windows: a prompt stands in for the fix pane.
    const said = window.prompt("What did you say? Corrections help Swift hear you better.", heard);
    if (said !== null) saveFix(clip, heard, said, null);
    return;
  }
  typing = { kind: "type", draft: "", follows: null, fix: { clip, heard } };
  syncKeyed();
  void syncEscape();
  void syncPanes();
}

/** Edit on Swift's send card, or a card for an email the owner writes (CAMP2-02): the text box in edit mode, with the
 * card's subject and body to change. Done sends ``draft.edit``; the card's own buttons still answer the card. */
function openEdit(requestId: string, draftId: string, d: SendCard): void {
  const was = { subject: d.subject, body: d.body };
  const kept = editKept.get(draftId) ?? was;  // what the owner typed before the pane closed (PR #6 review 7)
  if (!paneWindows) {
    // The dev harness has no pane windows: prompts stand in for the edit pane.
    const subject = window.prompt("Subject", kept.subject);
    const body = subject === null ? null : window.prompt("Message", kept.body);
    const out = body === null ? null : editToSend(was, subject ?? "", body);
    if (out) client.send({ type: "draft.edit", data: { request_id: requestId, ...out } });
    return;
  }
  const label = Panes.paneLabel("type");
  const believed = panes.has(label);
  trace(`openEdit request=${requestId} draft=${draftId} paneWindows=${paneWindows} typing=${typing ? (typing.edit ? "edit" : typing.fix ? "fix" : "plain") : "none"} shown=${believed} busy=${paneSync.busy}`);
  typing = { kind: "type", draft: "", follows: null, edit: { request: requestId, draft: draftId, to: d.to, was, ...kept, write: d.write } };
  syncKeyed();
  void syncEscape();
  void syncPanes();
  redrawConfirm();  // its Send goes off while the pane is open (PR #6 review 1)
  // OC492-03 safeguard: the box is believed open, so the view above went to its window. Look that it is there; if it
  // went without a close (a close_pane landing after open_pane found it still up), open it again.
  if (believed) {
    void invoke<string[]>("pane_labels").then((open) => {
      const lost = paneSync.lost(open);
      const there = !lost.includes(label);
      trace(`openEdit check ${label} ${there ? "there: view sent again" : "lost: reopening"} lost=[${lost.join(",")}]`);
      if (lost.length) void syncPanes();
      // OC492-04: a window that is there may never have got its view (it came before its page listened); the diff
      // above saw no change and sent nothing, so every later Edit did nothing. Send it again: a page draws it once.
      const view = panes.get(label);
      if (there && view) sendPane(label, view);
    }, () => {});
  }
}

/** The edit pane closed and its text dropped: Cancel, Esc, or its run ended. */
function closeEdit(): void {
  if (typing?.edit) editKept.delete(typing.edit.draft);
  closeTyping();
}

/** The edit pane's view changed (a note, waiting after Done): with the owner's latest text, so a redraw keeps it. */
function setEdit(change: Partial<Panes.EditView>): void {
  const e = typing?.edit;
  if (!typing || !e) return;
  typing = { ...typing, edit: { ...e, ...(editKept.get(e.draft) ?? {}), ...change } };
  void syncPanes();
}

/** PR #6 review 2: a new send card for the draft being edited. After Done it's the edited version, so the pane closes;
 * otherwise the card it edited was replaced (a change said on it, the write card asking again): the pane follows the
 * draft to the new card, with the owner's text. */
function followEdit(data: Extract<Inbound, { type: "confirm.request" }>["data"], sent: SendCard | null): void {
  const e = typing?.edit;
  if (!e || !sent || !Panes.editFollows(e, data)) return;
  if (e.sent) {
    editKept.delete(e.draft);
    closeTyping();
    return;
  }
  setEdit({ request: data.request_id, was: { subject: sent.subject, body: sent.body }, write: sent.write, note: EDIT_MOVED });
}

/** Done wasn't taken: the pane stays with the owner's text, saying why (PR #6 review 2). */
function onEditRefused(d: Extract<Inbound, { type: "draft.edit_refused" }>["data"]): void {
  if (typing?.edit?.request === d.request_id) setEdit({ sent: false, note: EDIT_REFUSED[d.reason] ?? EDIT_REFUSED.not_on_card });
}

/** The confirm card again, as it is (its Send follows the edit pane); never from inside its own drawing. */
function redrawConfirm(): void {
  if (!drawingConfirm && lastConfirm && stageNow() === "confirm") renderConfirm(lastConfirm);
}

function saveFix(clip: string, heard: string, said: string, kind: string | null): void {
  const fix = F.fixToSave(heard, said, kind);
  if (fix) client.send({ type: "recordings", data: { action: "fix", clip, heard, ...fix } });
}

/** Halo's hint under a card with the flag: counted once per clip, at most 3 clips, never again once used. */
function heardHint(): void {
  if (!card.querySelector(".heard-flag")) return;
  const stored = readPref(F.HINT_KEY);
  if (heardClip !== hintClip) {
    if (!F.hintDue(stored)) return;
    writePref(F.HINT_KEY, F.hintShown(stored));
    hintClip = heardClip;
  } else if (stored === "used") return;
  (card.firstElementChild ?? card).append(
    el("p", { class: "card-hint" }, icon("bulb"), "Heard something wrong? The flag corrects it, and helps Swift hear you better."));
}

/** The working card shrinks to one line (its × , or no news for a while); the pointer opens it again. */
function shrinkWorking(): void {
  quiet = true;
  renderWorking();
}

function renderWorking(): void {
  if (Q.askVisible(asked, stageNow(), pres.focus)) {
    renderAsk(asked!);
    return;
  }
  const busyAt = Date.now();
  // A new step re-renders the card: keep the reader's place in an open draft.
  const scrolled = card.querySelector<HTMLElement>(".draft-body")?.scrollTop ?? 0;
  const title = current ? activityLabel(current.agent, current.activity, current.subagent, current.app) : handoffLabel(agent);
  const elapsed = el("span", { class: "elapsed", "aria-hidden": "true" }, runStarted && busyAt - runStarted > ELAPSED_AFTER_MS ? V.elapsed(runStarted) : "");
  // "Show me" on the steps (viewing null) opens them even in compact mode.
  const shown = viewing ? artifacts.get(viewing) : undefined;
  const small = (compact || quiet) && viewing === undefined;
  if (small) {
    drawCard({ state: "working", look: "working card--row", inner: "row-line", body: [
      el("span", { class: "spinner", "aria-hidden": "true" }),
      el("span", { class: "row-word", "aria-live": "polite" }, title),
      el("span", { class: "row-desc" }, request ? `“${request}”` : ""),
      elapsed,
      Card.iconButton("expand", "Show the steps", () => {
        quiet = false;
        compact = false;
        writePref("swift.compact", "0");
        lastLookAt = Date.now();
        renderWorking();
      }),
    ] });
    return;
  }
  const stalled = isStalled(busyAt);
  const list = el("ol", { class: "steps" });
  steps.forEach((text, i) => {
    const latest = i === steps.length - 1;
    list.append(el("li", { class: latest ? "step step--now" : "step" }, icon(latest ? "play" : "check"), el("span", { class: "step-text" }, text)));
  });
  const showButton = artifacts.size && !shown
    ? el("button", { class: "btn btn--ghost", title: "Show what Swift is working on", onclick: () => askView("show") }, icon("external"), "Show")
    : null;
  const backButton = shown ? el("button", { class: "btn btn--ghost", onclick: () => askView("hide") }, "Back to steps") : null;
  drawCard({
    state: "working", look: "working",
    origin: headRow(shrinkWorking, "Shrink to one line"),
    thread: threadLines(),
    body: [
      el("div", { class: "status" }, el("span", { class: "spinner", "aria-hidden": "true" }), el("span", { class: "status-verb", "aria-live": "polite" }, title), elapsed),
      shown ? artifactView(shown) : steps.length ? list : null,
      stalled ? el("p", { class: "note" }, "Still working. Bigger requests can take a few minutes.") : null,
      runVoice ? runVoiceLine(runVoice) : null,
    ],
    foot: [
      el("span", { class: "hint foot-gap" }, el("kbd", {}, "Esc"), "stops"),
      backButton ?? showButton,
      ...watchControls(),
      el("button", { class: "btn btn--ghost", onclick: () => cancelRun() }, icon("stop"), "Stop"),
    ],
  });
  const body = card.querySelector<HTMLElement>(".draft-body");
  if (body && scrolled) body.scrollTop = scrolled;
}


/** The working card's Watch: one toggle (toggle.ts), with the run link beside it while the watch is open. */
function watchControls(): (HTMLElement | null)[] {
  const id = pres.runId;
  if (!id) return [null];
  const open = !!L.find(live, id)?.open;
  if (!open && !L.watchable(steps.length)) return [null];
  return [
    open ? el("span", { class: "run-link", title: "Open in the watch beside this card" }, icon("play"), "In the watch · ",
      el("span", { class: "run-link-time" }, V.elapsed(L.find(live, id)?.startedMs ?? runStarted))) : null,  // B10, Run link: one run, one clock
    toggleButton("watch-btn", open, WATCH, (next) => (next ? openLive(id, request, request) : liveAction("live-close", id))),
  ];
}

/** "Still working" shows on the steps only, never over an open artifact or a collapsed card. */
function isStalled(now: number): boolean {
  const open = viewing ? artifacts.has(viewing) : false;
  return Panes.workingStalled((compact || quiet) && viewing === undefined, open, steps.length, lastStepAt, now);
}

function askView(action: "show" | "hide"): void {
  client.send({ type: "view", data: { action } });
}

function runVoiceLine(v: { phase: string; text: string }): HTMLElement {
  return el(
    "p",
    { class: "voice-hint", "data-phase": v.phase, "aria-live": "polite" },
    v.phase === "listening" ? icon("mic") : null,
    v.phase === "listening" ? "Listening…" : v.phase === "transcribing" ? "Transcribing…" : v.text,
  );
}

// ---- artifacts (ADR-010) ------------------------------------------------------------

const SEND_TEXT: Record<string, string> = {
  waiting_approval: "Waiting for your approval",
  sending: "Sending…",
  sent: "Sent",
  failed: "Not sent",
  rejected: "Not sent: you didn't approve it",
  filled_in: "Filled in for you: check it and press Send",
};
// The same states, for a calendar event.
const EVENT_TEXT: Record<string, string> = {
  waiting_approval: "Waiting for your approval",
  sending: "Adding…",
  sent: "Added to your calendar",
  failed: "Not added",
  rejected: "Not added: you didn't approve it",
};
// A change (``before`` set) or a removal (``removing``) says so instead.
const CHANGE_TEXT: Record<string, string> = { ...EVENT_TEXT, sending: "Changing…", sent: "Changed", failed: "Not changed", rejected: "Not changed: you didn't approve it" };
const REMOVE_TEXT: Record<string, string> = { ...EVENT_TEXT, sending: "Removing…", sent: "Removed from your calendar", failed: "Not removed", rejected: "Not removed: you didn't approve it" };

/** One artifact, readable at a glance. Bodies scroll inside the card, which stays put. */
function artifactView(a: Artifact, clipLines = 0, titled = true): HTMLElement {
  const label = a.kind === "email_draft" ? `Draft${a.version > 1 ? ` · v${a.version}` : ""}` : a.title;
  let body: HTMLElement;
  switch (a.kind) {
    case "email_draft": {
      const to = a.data.to.map(recipientText).join(", ");
      const lines = a.data.body.split("\n");
      const clipped = clipLines > 0 && lines.length > clipLines;
      body = el(
        "div",
        {},
        el("dl", { class: "kv" }, el("dt", {}, "To"), el("dd", {}, to), el("dt", {}, "Subject"), el("dd", {}, a.data.subject)),
        el("div", { class: "draft-body", tabindex: "0" }, clipped ? lines.slice(0, clipLines).join("\n") + "\n…" : a.data.body),
      );
      break;
    }
    case "recipient": {
      const { candidates, chosen } = a.data;
      body = candidates.length
        ? el("ul", { class: "result-list" }, ...candidates.map((p, i) => el("li", { class: i === chosen ? "chosen" : "" }, `${p.name} <${p.email}>` + (p.detail ? ` · ${p.detail}` : ""))))
        : el("p", { class: "muted" }, `No contact matches “${a.data.query}”.`);
      break;
    }
    case "send_status": {
      // What was (or wasn't) sent, under its status.
      const draft = a.data.draft_id ? artifacts.get(a.data.draft_id) : undefined;
      body = el(
        "div",
        {},
        el("p", { class: `summary send-${a.data.state}` }, SEND_TEXT[a.data.state] ?? a.data.state),
        a.data.reason ? el("p", { class: "muted" }, a.data.reason) : null,
        draft?.kind === "email_draft"
          ? el("dl", { class: "kv" }, el("dt", {}, "To"), el("dd", {}, draft.data.to.map((p) => p.name || p.email).join(", ")), el("dt", {}, "Subject"), el("dd", {}, draft.data.subject))
          : null,
      );
      break;
    }
    case "calendar_event": {
      const e = a.data;
      body = el(
        "div",
        {},
        e.state ? el("p", { class: `summary send-${e.state === "sent" ? "sent" : e.state}` }, (e.removing ? REMOVE_TEXT : e.before ? CHANGE_TEXT : EVENT_TEXT)[e.state] ?? e.state) : null,
        e.reason ? el("p", { class: "muted" }, e.reason) : null,
        el("dl", { class: "kv" }, el("dt", {}, "What"), el("dd", {}, e.title), el("dt", {}, "When"), el("dd", {}, e.when),
          ...(e.location ? [el("dt", {}, "Where"), el("dd", {}, e.location)] : []),
          ...(e.attendees ? [el("dt", {}, "Who"), el("dd", {}, e.attendees)] : []),
          ...(e.meet ? [el("dt", {}, "Meet"), el("dd", {}, "with a Google Meet link")] : [])),
        Array.isArray(e.changes) && e.changes.length
          ? el("ul", { class: "result-list" }, ...e.changes.map((c) => el("li", {}, c)))
          : null,
      );
      break;
    }
    default:
      body = renderDetails(a.data) ?? el("p", { class: "muted" }, "");
  }
  return el("section", { class: "artifact", role: "region", "aria-label": label }, titled ? el("h3", { class: "artifact-title" }, label) : null, body);
}

/** After the run: "show me" (or Show) on a result opens the artifact as its own card. */
function renderArtifactCard(a: Artifact): void {
  if (!presentAnswer("result", A.readingMs(a.kind === "email_draft" ? a.data.body : a.title), a.run_id, pres.threadId ?? undefined)) return;
  drawCard({ state: "done", look: "result", onclick: dismissUnlessControl, origin: headRow(), body: [el("p", { class: "answer-note" }, a.title), artifactView(a, 0, false)] });
}

function onArtifact(a: Artifact): void {
  const known = artifacts.get(a.id);
  if (known && known.version >= a.version) return; // late or repeated
  const first = artifacts.size === 0;
  artifacts.set(a.id, a);
  if (stageNow() === "working" && (first || viewing === a.id)) renderWorking();
  else if (stageNow() === "confirm" && lastConfirm?.artifact_id === a.id) renderConfirm(lastConfirm); // saved to contacts
}

function onView(v: Extract<Inbound, { type: "view" }>["data"]): void {
  if (stageNow() === "confirm" && lastConfirm) {
    // On the send card the draft is already there: "show me" opens all of it.
    fullDraft = v.open;
    renderConfirm(lastConfirm);
    return;
  }
  if (stageNow() === "working") {
    viewing = v.open ? v.artifact_id : undefined;
    renderWorking();
    return;
  }
  const a = v.artifact_id ? artifacts.get(v.artifact_id) : undefined;
  if (v.open && a && (stageNow() === "result" || stageNow() === "error" || stageNow() === "idle")) renderArtifactCard(a);
  else if (!v.open && card.querySelector(".artifact")) setStage("idle");
}

// ---- A3: holding during a call ---------------------------------------------------------------------

/** The moon pill on the orb while cards wait for the call to end; amber "OK" only when one needs an OK. Read-only. */
function drawHold(): void {
  const h = holding() ? Hold.held(S.stackView(stack, Date.now())) : { n: 0, ok: false };
  let pill = capsuleEl.querySelector<HTMLElement>(".hold-pill");
  capsuleEl.toggleAttribute("data-hold", h.n > 0);
  if (!h.n) {
    pill?.remove();
    return;
  }
  if (!pill) {
    pill = el("span", { class: "hold-pill", role: "status" });
    capsuleEl.append(pill);
  }
  pill.replaceChildren(icon("moon"), el("b", {}, Hold.pillText(h, holdWhy())), ...(h.ok ? [el("span", { class: "badge badge--ok" }, icon("shield"), "OK")] : []));
}

/** The call is over: one digest card of what waited, each row opening as a normal card. Never over a request or an
 * OK (the presenter refuses), and not while away; what waited is in the stack either way. */
function onCallEnd(seconds: number, why: Hold.Why = "call"): void {
  drawHold();
  const d = Hold.digest(S.stackView(stack, Date.now()), seconds, why);
  if (!d || pres.away || !presentAnswer("notice", 120_000)) return;
  const open = (id: string): void => { dismiss(); stackAction(id, "open"); };
  drawCard({
    state: "notice", look: "result digest", onclick: dismissUnlessControl,
    origin: el("header", { class: "card-head origin--swift" }, el("span", { class: "origin-mark" }, icon("moon")), el("b", {}, d.origin), Card.iconButton("x", "Close", dismiss)),
    body: [el("ul", { class: "digest-list" }, ...d.rows.map((r) => el("li", { class: r.ok ? "digest-row digest-row--ok" : "digest-row" },
      el("button", { class: "digest-open", onclick: () => open(r.id) }, el("span", { class: "digest-title" }, r.title), el("span", { class: "digest-line" }, r.line)))))],
    foot: [el("button", { class: "btn btn--primary", onclick: () => open(d.first) }, "Go through them")],
  });
}

// ---- presence: whether Swift is listening, and why not (ADR-014 §8, ADR-017) -------------------

function onPresence(p: Extract<Inbound, { type: "presence" }>["data"]): void {
  presence = p;
  // Item 14: the idle dot says whether Swift listens for its name (lit) or not (grey).
  capsuleEl.toggleAttribute("data-wake", p.wake && p.listening && !p.paused);
  const hold = `Hold ${pttText()} to talk.`;
  let text = `Swift: ready. ${hold}`;
  if (p.call) text = "Swift: holding cards and speech while you're on a call.";
  else if (p.watching) text = "Swift: holding cards while you watch. Ask it anything to see them.";
  else if (p.paused) text = `Swift: not listening (paused from the tray). ${hold}`;
  else if (p.wake && p.listening) text = `Swift: listening for “hey Swift”. Or ${hold.toLowerCase()}`;
  else if (p.wake && p.reason === "locked") text = "Swift: paused while the screen is locked.";
  else if (p.wake && p.reason === "asleep") text = "Swift: paused (the PC was asleep).";
  void invoke("set_status", { text }).catch(() => {});
  // A confirm countdown runs only while the owner is here.
  const before = pres.away;
  pres = P.onPresent(pres, p.state === "here");
  checkPresenter();
  if (before !== pres.away && stageNow() === "confirm" && lastConfirm) renderConfirm(lastConfirm);
  drawCapsule();
  refreshTray();
  drawHold();
  void syncPanes();  // A3: the stack hides while holding, and comes back
  drawStackInline();
}

// ---- follow-up window: reply without the wake phrase, just after an answer ---------------

function onFollowup(data: Extract<Inbound, { type: "followup" }>["data"]): void {
  // The presenter keeps the answer up at least as long as Swift listens for a reply.
  pres = P.onFollowup(pres, data.open, data.seconds, Date.now());
  if (data.open) followupTotal = data.seconds;
  showDeadline();
  if (data.open && data.question && lastResult && (stageNow() === "result") && pres.card.runId === lastResult.run_id) {
    // The answer asked something: it becomes Swift's question card.
    question = { data: lastResult, words: request, typed };
  }
  if (question) renderQuestion();
  drawFollowup(pres.followupUntil ? Math.ceil((pres.followupUntil - Date.now()) / 1000) : 0);
}

function drawFollowup(left: number): void {
  if (question) {
    const time = card.querySelector<HTMLElement>(".q-pill .elapsed");
    if (time) time.textContent = `0:${String(Math.max(0, left)).padStart(2, "0")}`;
    left = 0;  // Swift's question shows its own time: nothing on the orb
  }
  // Board 9 §5: on the orb, a ring that drains over the window and a pill saying what it means.
  const on = left > 0 && (stageNow() === "result" || stageNow() === "error");
  capsuleEl.toggleAttribute("data-followup", on);
  let pill = capsuleEl.querySelector<HTMLElement>(".fu-pill");
  if (!on) {
    pill?.remove();
    return;
  }
  capsuleEl.style.setProperty("--fu-left", String(Math.min(1, left / Math.max(1, followupTotal))));
  if (!pill) {
    pill = el("span", { class: "fu-pill", "aria-live": "off" });
    capsuleEl.append(pill);
  }
  pill.replaceChildren(icon("mic"), el("b", {}, "Reply without “Hey Swift”"), el("span", { class: "fu-time" }, `· ${left} s`));
}

// How long the reply window was open for, for its ring.
let followupTotal = 0;

// B14: Edge · Timer (a card in front) and Edge · Got it ("Done: Tea timer"), read-only: nothing to click.
const timerEdgeEl = el("div", { class: "pinned-edge timer-edge", role: "timer", hidden: true });
const gotEl = el("div", { class: "pinned-edge got-edge", role: "status", hidden: true });
rowsEl.before(gotEl, timerEdgeEl);


// A8: how Swift shows things (display.ts), on this PC.
let display: Dsp.Display = (() => { try { return Dsp.load(localStorage); } catch { return { ...Dsp.DEFAULTS }; } })();
function applyDisplay(): void {
  stage.dataset.text = display.text;
  document.documentElement.dataset.motion = display.motion;
}
applyDisplay();

// A6: what Swift is saying, while the owner has captions on ("" otherwise).
let caption = "";

// Halo's Explore ideas (A11-A13), from config.yaml: each off until the owner turns it on.
let explore: Explore = { orb_glance: false, follow_monitor: false, next_steps: false };
// A11: Swift's own verbs, from the backend's real grammar (hints.py).
let hints: Hints | null = null;
const learnStore = (): Storage | null => { try { return localStorage; } catch { return null; } };
const noStore = { getItem: () => null };
/** A manual Copy or Show, counted on this PC so a verb is offered after 3 (learn.ts). */
const learnFrom = (action: string): void => { const st = learnStore(); if (explore.next_steps && st) bump(st, action); };

/** Items 4 and 15: say one follow-up to this card. It listens until the owner stops talking (card_mic.py); the
 * capsule shows "Listening" as for the hotkey. Space presses it while the card has the keyboard (decided 2026-11-23). */
const micButton = (runId: string | undefined): HTMLElement =>
  Card.iconButton("mic", "Say a follow-up", () => void client.send({ type: "listen.card", data: {} }),
    { class: "icon-btn card-mic", "data-key": `${runId ?? "card"}:mic` });

/** A11: at most 2 "Next" chips, from verbs the owner has done by hand 3 times, and only those this card can do
 * (`show`: the card's own Show, or nothing). "Show" does what that card's Show button does; "Put it in Word" sends its
 * words as a follow-up on this card's thread, like typing them: it opens an OK card and approves nothing. */
function nextRow(thread: string | null, show: (() => void) | null, copyable: boolean): HTMLElement | null {
  if (!explore.next_steps || !hints) return null;
  // Owner, 2026-11-18: "Show me again" on a time answer sent a new request each click, which found nothing to show.
  const chips = nextChips(hints, learnStore() ?? noStore, (v) => (v === "show" ? show !== null : v === "copy" ? copyable : false));
  if (!chips.length) return null;
  return el("div", { class: "next", role: "group", "aria-label": "Next" }, el("span", { class: "next-label" }, "Next"),
    ...chips.map((c) => el("button", { class: "chip", title: c.ok ? "Opens a card asking for your OK" : "", onclick: (ev: Event) => {
      ev.stopPropagation();
      if (c.learn === "show" && show) show();
      else client.send({ type: "text", data: { text: c.say, thread_id: thread } });
    } }, c.label, c.ok ? el("span", { class: "say-ok" }, " · asks for your OK") : null)));
}

// A12: the orb glance. The pointer resting 400 ms on the orb shows it; it leaves 200 ms after the pointer. Never
// while a card shows, never focus, nothing in it to click.
const glanceEl = el("div", { class: "glance", hidden: true, role: "status" });
capsuleEl.after(glanceEl);
let glanceTimer = 0;
capsuleEl.addEventListener("pointerenter", () => {
  window.clearTimeout(glanceTimer);
  if (!explore.orb_glance || card.classList.contains("card--in")) return;
  glanceTimer = window.setTimeout(() => {
    glanceEl.replaceChildren(...glanceLines(timers, stack.items, Date.now(), explore.orb_glance ? nextMeeting : null).map((l) => el("p", { class: l.warn ? "glance-warn" : "" }, l.text)));
    glanceEl.hidden = false;
  }, 400);
});
capsuleEl.addEventListener("pointerleave", () => {
  window.clearTimeout(glanceTimer);
  glanceTimer = window.setTimeout(() => { glanceEl.hidden = true; }, 200);
});

// A13: the orb follows the monitor the owner works on (follow.rs decides and moves it). This side tells Rust
// when nothing is up (no card, no OK, no typing, no glance), and fades the orb across: 120 ms out, 120 ms in
// (CSS; none with reduced motion). A fade that never gets its "in" ends by itself.
let followSent = "";
function syncFollow(): void {
  const idle = !card.classList.contains("card--in") && !typing && stageNow() === "idle";
  const next = `${explore.follow_monitor}:${idle}`;
  if (next === followSent) return;
  followSent = next;
  void invoke("set_follow", { on: explore.follow_monitor, idle }).catch(() => {});
}
window.setInterval(syncFollow, 300);
let followTimer = 0;
void listen<{ phase: "out" | "in" }>("follow", (ev) => {
  window.clearTimeout(followTimer);
  if (!explore.follow_monitor) return;
  capsuleEl.toggleAttribute("data-follow", ev.payload.phase === "out");
  if (ev.payload.phase === "out") followTimer = window.setTimeout(() => capsuleEl.removeAttribute("data-follow"), 1500);
});

// Halo B14: the timers still counting (the backend's ``timers``), soonest first.
let timers: TimerRow[] = [];
// A12: the next meeting (title and time only), from ``next_meeting``; the glance shows it only while it is on.
let nextMeeting: Meeting | null = null;

/** B14: no card while a timer counts; the orb wears its ring and a time pill. The reply window, while open,
 * has the orb to itself. */
function drawTimer(): void {
  const now = Date.now();
  const counting = timers.filter((t) => t.due_ms > now);
  const on = counting.length > 0 && !capsuleEl.hasAttribute("data-followup");
  capsuleEl.toggleAttribute("data-timer", on);
  let pill = capsuleEl.querySelector<HTMLElement>(".tm-pill");
  if (!on) {
    capsuleEl.removeAttribute("data-timer-edge");
    if (!timerEdgeEl.hidden) {
      timerEdgeEl.hidden = true;
      scheduleRegions();
    }
    pill?.remove();
    return;
  }
  capsuleEl.style.setProperty("--tm-left", T.left(counting, now).toFixed(3));
  if (!pill) {
    pill = el("span", { class: "tm-pill", role: "timer" });
    capsuleEl.append(pill);
  }
  const text = T.pillText(counting, now);
  pill.title = counting.map((t) => t.title).join(", ");
  if (pill.lastChild?.textContent !== text) pill.replaceChildren(icon("timer"), el("b", {}, text));
  // With a card in front the pill can't show (the capsule is the card's): Edge · Timer, a draining 64 px bar.
  const edge = card.classList.contains("card--in") && !card.classList.contains("card--held");
  capsuleEl.toggleAttribute("data-timer-edge", edge);  // the edge says it: the pill steps aside
  if (edge !== !timerEdgeEl.hidden) {
    timerEdgeEl.hidden = !edge;
    scheduleRegions();
  }
  if (edge) {
    timerEdgeEl.title = pill.title;
    timerEdgeEl.replaceChildren(icon("timer"), el("b", {}, counting[0].title || "Timer"),
      el("span", { class: "tm-bar", style: `--tm-left:${T.left(counting, now).toFixed(3)}` }), el("span", { class: "tm-time" }, text));
  }
}

/** B14: Edge · Got it for ACK_MS, e.g. "Done: Tea timer" after Done on a timer's Due card. */
let gotTimer = 0;
function gotIt(text: string): void {
  gotEl.replaceChildren(el("span", { class: "edge-mark" }, el("span", { class: "ready-icon" }, icon("check"))), el("b", {}, text));
  gotEl.hidden = false;
  window.clearTimeout(gotTimer);
  gotTimer = window.setTimeout(() => { gotEl.hidden = true; }, D.ACK_MS);
}

function onRunVoice(v: Extract<Inbound, { type: "run.voice" }>["data"]): void {
  window.clearTimeout(runVoiceTimer);
  runVoice = v.phase === "idle" ? null : v;
  // A hint stays long enough to read, then the card goes back to normal.
  if (v.phase === "hint") runVoiceTimer = window.setTimeout(() => { runVoice = null; if (stageNow() === "working") renderWorking(); }, 4000);
  if (stageNow() === "working") renderWorking();
  else if (v.phase === "hint" && (stageNow() === "result" || stageNow() === "error")) hintOnAnswer(v.text);
}

/** Said to an answer on the card, about the requests behind it ("Stopped …", "Which one?"): a line on it. */
function hintOnAnswer(text: string): void {
  card.querySelector(".answer-hint")?.remove();
  const line = el("p", { class: "voice-hint answer-hint", "data-phase": "hint", "aria-live": "polite" }, text);
  lineAboveFoot(line);
  window.setTimeout(() => { line.remove(); scheduleRegions(); }, 4000);
}

function cancelRun(): void {
  client.send({ type: "cancel", data: {} });
  card.querySelectorAll("button").forEach((b) => (b.disabled = true));
}

// ---- the confirm card: solid, amber, its own countdown (ADR-017) ---------------------------------

const countdownText = (ms: number): string => {
  const s = Math.ceil(ms / 1000);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

/** What the card asks to do, as facts: an event (or its change), an email, or the request's own detail. */
function confirmFacts(data: Extract<Inbound, { type: "confirm.request" }>["data"], shown: Artifact | undefined): HTMLElement | null {
  if (shown?.kind === "calendar_event") {
    const e = shown.data;
    const b = e.before;
    if (b && !e.removing) {
      const rows: [string, string, string][] = [];
      if (b.title !== e.title) rows.push(["What", b.title, e.title]);
      if (b.when !== e.when) rows.push(["When", b.when, e.when]);
      if ((b.location || "") !== (e.location || "")) rows.push(["Where", b.location || "–", e.location || "–"]);
      if ((b.attendees || "") !== (e.attendees || "")) rows.push(["Who", b.attendees || "–", e.attendees || "–"]);
      return el(
        "dl",
        { class: "facts facts--change" },
        el("dt", {}), el("dd", { class: "col-head" }, "Now"), el("dd", {}), el("dd", { class: "col-head" }, "After"),
        ...rows.flatMap(([k, was, now]) => [el("dt", {}, k), el("dd", { class: "was" }, was), el("dd", { class: "arrow", "aria-label": "becomes" }, "→"), el("dd", { class: "now" }, now)]),
        ...(rows.length ? [] : [el("dt", {}, "What"), el("dd", { class: "wide key" }, e.title)]),
        ...(Array.isArray(e.changes) && e.changes.length ? [el("p", { class: "facts-note" }, e.changes.join(" · "))] : []),
      );
    }
    return el(
      "dl",
      { class: "facts" },
      el("dt", {}, "What"), el("dd", { class: `key${e.removing ? " was" : ""}` }, e.title),
      el("dt", {}, "When"), el("dd", {}, e.when),
      ...(e.location ? [el("dt", {}, "Where"), el("dd", {}, e.location)] : []),
      ...(e.attendees ? [el("dt", {}, "Invites"), el("dd", {}, e.attendees)] : []),
      ...(e.meet ? [el("dt", {}, "Also"), el("dd", {}, "Adds a Google Meet link")] : []),
    );
  }
  if (shown?.kind === "email_draft") {
    const d = sendCard(data.tool, shown.data);
    // CAMP2-03: Save to contacts for a recipient from the owner's words; the backend checks it against this card.
    const save = d.save;
    const saveContact = (email: string) => (e: Event) => {
      (e.currentTarget as HTMLButtonElement).disabled = true;
      client.send({ type: "contact.save", data: { request_id: data.request_id, email } });
    };
    const long = d.body.split("\n").length > DRAFT_LINES;
    // O-04: the whole body, in a box that scrolls, saying so until its end has been read.
    const mail = el("div", { class: `mail-body${fullDraft ? " mail-body--full" : ""}`, tabindex: "0", role: "document", "aria-label": "The email" },
      d.write ? el("span", { class: "mail-empty" }, "Empty: write it in the box beside this card, then press Done.") : d.body);
    return el(
      "dl",
      { class: "facts" },
      el("dt", {}, "To"), el("dd", { class: "key" }, d.to),
      save.length ? el("dd", {}, ...save.map((email) => el("button", { class: "link link--quiet", title: "Swift keeps it as your contact; it doesn't send", onclick: saveContact(email) },
        save.length === 1 ? "Save to contacts" : `Save ${email} to contacts`))) : null,
      el("dt", {}, "Subject"), el("dd", {}, d.subject),
      mail,
      moreBelow(mail),
      long ? el("button", { class: "link link--quiet wide", "aria-expanded": String(fullDraft), onclick: () => askView(fullDraft ? "hide" : "show") }, fullDraft ? "Show less" : "Show the whole email") : null,
    );
  }
  if (shown) return el("div", { class: "facts" }, el("div", { class: "facts-text" }, artifactView(shown, 0, false)));
  if (data.facts?.plan) {
    const runsIn = data.facts.runs_in ? el("dl", { class: "facts facts--swift" }, el("dt", {}, "Runs in"), el("dd", { class: "facts-path" }, data.facts.runs_in)) : null;
    return el("div", {}, runsIn, planRows(data.facts.plan));
  }
  // A request's own detail (a command, a file): all of it, exactly as it will run (audit A-12).
  if (!data.detail) return null;
  const mono = /[\\/`$|;]|\s--?\w/.test(data.detail);
  const box = hasMarkedLines(data.tool)
    ? el("div", { class: "facts-text facts-text--mono" }, ...cardLines(data.detail).map((line) =>
      el("div", { class: line.agent ? "facts-line--agent" : "facts-line" }, line.text || " ")))
    : el("p", { class: `facts-text${mono ? " facts-text--mono" : ""}` }, data.detail);
  // ADR-019 §8.1: Swift's facts box, "Runs in" (the run's folder, from Swift, never the worker's words).
  const runsIn = data.facts?.runs_in
    ? el("dl", { class: "facts facts--swift" }, el("dt", {}, "Runs in"), el("dd", { class: "facts-path" }, data.facts.runs_in))
    : null;
  if (!commandFolded(data.tool, data.purpose)) return el("div", {}, runsIn, el("div", { class: "facts" }, box, moreBelow(box)));
  // B1: the agent's words lead, under its bar (X-17); the command's first line always shows, the rest folds.
  // B2: a step card's commands are each approved, so all of them show, none folded.
  const commands = stepCommands(data.tool, data.purpose, data.step, data.detail);
  const { head, rest } = commands ? { head: "", rest: "" } : commandParts(data.detail);
  const more = rest.split("\n").length;
  const restBox = el("p", { class: "facts-text facts-text--mono" }, rest);
  const fold = rest
    ? el("details", { class: "command-fold", open: commandShown },
      el("summary", {}, `${more} more line${more === 1 ? "" : "s"}`),
      el("div", { class: "facts" }, restBox, moreBelow(restBox)))
    : null;
  fold?.addEventListener("toggle", () => {
    commandShown = fold.open;
    restBox.dispatchEvent(new Event("scroll"));  // "More below" measures the box only once it can be seen
    scheduleRegions();
  });
  return el(
    "div",
    { class: "confirm-lead" },
    // ADR-019 §8.1, Block · Worker's content: the worker's sentence, marked as the worker's (never Swift's facts).
    el("p", { class: "confirm-purpose facts-line--agent worker-content" }, el("span", { class: "confirm-purpose-by" }, "The worker's words"), data.purpose ?? ""),
    runsIn,
    commands
      ? el("div", { class: "command-head" }, el("span", { class: "confirm-purpose-by" }, "The commands this approves (what will actually run)"), el("div", { class: "facts" }, box, moreBelow(box)))
      : el("div", { class: "command-head" }, el("span", { class: "confirm-purpose-by" }, rest ? "What will run, first line" : "What will run"), el("p", {}, head)),
    fold,
  );
}

/** Modes §2: the plan, a row a step: its number, the step in words, the commands it covers (Swift's own list,
 * mono) and "covered" or "will ask you · why". Never amber: the card's own band is the one that needs the OK. */
function planRows(plan: PlanStep[]): HTMLElement {
  return el("ol", { class: "plan" }, ...plan.map((s, i) => el("li", { class: `plan-row${s.covered ? "" : " plan-row--asks"}` },
    el("span", { class: "plan-n", "aria-hidden": "true" }, String(i + 1)),
    el("div", { class: "plan-main" },
      el("p", { class: "plan-step facts-line--agent" }, s.step),
      s.covered ? el("p", { class: "plan-commands" }, s.commands.join(" · ")) : null,
      el("p", { class: "plan-state" }, icon(s.covered ? "check" : "shield"), s.covered ? "covered" : `will ask you · ${s.asks}`)))));
}

/** Says there's more until the end has been reached: what's out of view must not look like the end (X-17).
 * Shown from the start, so a card that can't measure itself still says it. */
function moreBelow(box: HTMLElement): HTMLElement {
  const sign = el("p", { class: "facts-more" }, "More below: scroll to read all of it");
  const update = () => { sign.hidden = box.scrollHeight - box.scrollTop - box.clientHeight < 4; };
  box.addEventListener("scroll", update);
  requestAnimationFrame(update);
  return sign;
}

function renderConfirm(data: Extract<Inbound, { type: "confirm.request" }>["data"]): void {
  drawingConfirm = true;
  try {
    drawConfirm(data);
  } finally {
    drawingConfirm = false;
  }
}

function drawConfirm(data: Extract<Inbound, { type: "confirm.request" }>["data"]): void {
  const reply = (decision: "approve" | "reject" | "compose") => () => {
    // A stray click just as the card appears isn't an answer (ADR-017: 400 ms).
    if (decision === "approve" && !P.approveReady(pres, Date.now())) return;
    client.send({ type: "confirm.reply", data: { request_id: data.request_id, decision } });
    card.querySelectorAll("button").forEach((b) => (b.disabled = true));
  };
  // A re-render (show me / hide on the card) keeps the deadline it already had.
  const again = lastConfirm?.request_id === data.request_id;
  if (!again) {
    fullDraft = false;
    commandShown = false;
  }
  lastConfirm = data;
  // Redrawn while it's being read (presence, the countdown coming back): keep the reader's place.
  const place = again ? card.querySelector<HTMLElement>(".facts-text")?.scrollTop ?? 0 : 0;
  const since = pres.pendingConfirm === data.request_id ? P.waitingSince(pres) : null;
  // Swift's own card (send_email, calendar) shows what it will do (ADR-010 §4).
  const shown = data.artifact_id ? artifacts.get(data.artifact_id) : undefined;
  const email = shown?.kind === "email_draft";
  const sent = email ? sendCard(data.tool, shown.data) : null;
  const gmail = sent?.openInGmail;
  if (!again) followEdit(data, sent);
  // PR #6 review 1: while its edit pane is open, Send would send the version the owner is changing.
  const editing = !!sent && typing?.edit?.request === data.request_id;
  const plan = data.facts?.plan;
  // Tab from the text box reaches Approve first, then Reject (decision 2).
  const approve = el("button", { class: "btn btn--warn btn--big", "data-key": `${data.request_id}:approve`, "data-tab": "0", onclick: reply("approve") }, icon("check"), plan ? planView(plan).go : email ? "Send" : "Approve");
  // CAMP2-02: an empty email the owner writes has nothing to send yet; Done in the edit pane makes the card that asks.
  if (sent?.write || editing) approve.disabled = true;
  drawCard({
    state: "ok", look: `confirm${plan ? " card--open" : ""}${pres.away ? " card--away" : ""}`, role: "alert",
    lead: el("div", { class: "band", role: "heading", "aria-level": "2" }, icon("shield"), "Needs your OK", el("span", { class: "band-time", "aria-live": "off" })),
    // ADR-019 §8.1: every confirm card has an origin line, the owner's words (no close: a card never answers itself).
    origin: request ? headRow(null) : null,
    thread: threadLines(),
    body: [
      el("p", { class: "confirm-title" }, data.title),
      // Modes §3: a card that asks only because the owner said "ask me about everything" says so (Swift's line).
      data.because ? el("p", { class: "asking-line" }, icon("shield"), data.because) : null,
      since !== null ? el("p", { class: "confirm-since" }, `Held while you were away, since ${clock(since)}`) : null,
      confirmFacts(data, shown),
      plan && planView(plan).hint ? el("p", { class: "plan-hint" }, icon("shield"), planView(plan).hint) : null,
      editing && !sent?.write ? el("p", { class: "plan-hint edit-first" }, icon("edit"), EDIT_FIRST) : null,
      el("p", { class: "voice-hint", "data-request": data.request_id }, ...voiceHint()),
      el(
        "div",
        { class: "confirm-actions" },
        el("button", { class: "btn btn--ghost btn--big", "data-key": `${data.request_id}:reject`, "data-tab": "1", onclick: reply("reject") }, icon("x"), plan ? "Stop" : "Reject"),
        // "Change" opens the text box, where Enter sends a change; typing never approves.
        // CAMP2-02: Edit opens the subject and body to change by hand; Done there shows a new card. Never an approval.
        sent?.write ? null : el("button", { class: "btn btn--ghost btn--big", title: "Type what to change (typing never approves)", onclick: () => { if (!typing) toggleTyping(); } }, icon("edit"), "Change"),
        sent?.edit ? el("button", { class: "btn btn--ghost btn--big", "data-key": `${data.request_id}:edit`, "data-tab": "2", title: "Change the subject and message yourself (it asks again before it sends)", onclick: () => openEdit(data.request_id, Panes.editDraft(data.run_id, data.artifact_id!), sent) }, sent.write ? "Write" : "Edit") : null,
        // ADR-012 Q3: not sent by Swift; it opens in Gmail's compose window for the owner to send there.
        gmail ? el("button", { class: "btn btn--ghost btn--big", "data-key": `${data.request_id}:compose`, title: "Swift won't send it: you send it from Gmail", onclick: reply("compose") }, "Open in Gmail") : null,
        el("span", { class: "foot-gap" }),
        approve,
      ),
    ],
  });
  const box = card.querySelector<HTMLElement>(".facts-text");
  if (box && place) box.scrollTop = place;
  // Redrawn while the owner is away (a new draft version): it stays put aside.
  if (pres.held === data.request_id) card.classList.add("card--held");
  tickConfirm();
  // "I'll write it" (CAMP2-02): the owner asked to type it, so its card opens the edit pane (once, when first shown).
  if (sent?.write && !again && !typing?.edit) openEdit(data.request_id, Panes.editDraft(data.run_id, data.artifact_id!), sent);
}

const clock = (ms: number): string => new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

/** The owner left: put the card aside (hidden, no countdown). Back: show it again, saying it waited. */
function onConfirmHold(data: Extract<Inbound, { type: "confirm.hold" }>["data"]): void {
  pres = P.onConfirmHold(pres, data.request_id, data.held, Date.now());
  checkPresenter();
  // Back: the backend has just drawn the card again (ADR-015 §4.1), so a card this overlay had
  // forgotten while it was hidden is already on screen (owner check 18, 2026-10-27).
  if (!lastConfirm || lastConfirm.request_id !== data.request_id || pres.pendingConfirm !== data.request_id) return;
  if (data.held) {
    card.classList.add("card--held");
  } else {
    if (stageNow() !== "confirm") setStage("confirm");
    renderConfirm(lastConfirm);  // the same card, with a fresh countdown and the "held" line
    // Locking the screen can leave the overlay hidden or behind other windows, and no hotkey
    // brought it forward this time (owner check 14, 2026-10-27).
    void invoke("reveal").catch(() => {});
  }
  drawCapsule();
  scheduleRegions();
}

/** After an answer: one line naming a conversation left unfinished. */
function onResumeOffer(data: Extract<Inbound, { type: "resume.offer" }>["data"]): void {
  if (stageNow() !== "result" && stageNow() !== "error") return;
  card.querySelector(".resume")?.remove();
  lineAboveFoot(el("p", { class: "voice-hint resume", "data-phase": "hint" }, icon("pause"), `Unfinished: ${data.title}. It's with what needs you.`));
}

/** The voice line on a confirm card: approving by voice takes push-to-talk (or Swift's name). */
const voiceHint = (): (Node | string)[] => [icon("mic"), "Or hold ", pttKeys(), " and say “approve”, “reject”, or what to change."];

/** The band's countdown and the bar: running, or stopped while the owner is away. */
function tickConfirm(): void {
  const node = card.querySelector<HTMLElement>(".band-time");
  if (!node || stageNow() !== "confirm") return;
  const left = P.confirmLeftMs(pres, Date.now());
  const bar = card.querySelector<HTMLElement>(":scope > .timebar");
  if (!left) {
    node.textContent = "";
    if (bar) bar.hidden = true;
    return;
  }
  node.textContent = left.paused && pres.away ? "Paused · you're away" : countdownText(left.ms);
  card.classList.toggle("card--away", left.paused);
  if (bar) {
    bar.hidden = false;
    if (bar.dataset.at !== String(pres.countdown?.at)) {
      // (Re)start the drain from what the backend says is left; stopped, it holds.
      bar.dataset.at = String(pres.countdown?.at);
      bar.style.animation = "none";
      void bar.offsetWidth;
      bar.style.animation = "";
      card.style.setProperty("--fade-ms", `${left.ms}ms`);
      bar.classList.toggle("timebar--paused", left.paused);
    }
  }
}

// The owner is answering the confirm card by voice: show it on the card, not on the capsule.
function renderConfirmVoice(data: Extract<Inbound, { type: "confirm.voice" }>["data"]): void {
  const hint = card.querySelector<HTMLElement>(".voice-hint[data-request]");
  if (stageNow() !== "confirm" || !hint || hint.dataset.request !== data.request_id) return;
  hint.dataset.phase = data.phase;
  if (data.phase === "listening") hint.replaceChildren(icon("mic"), "Listening…");
  else if (data.phase === "transcribing") hint.textContent = "Transcribing…";
  else if (data.phase === "hint") hint.textContent = data.text;
  // A voice approval Swift held back (noise, or not sure what it heard): it needs one more.
  else if (data.phase === "again") hint.replaceChildren(icon("mic"), data.text);
  else hint.replaceChildren(...voiceHint());
  // Board 9 §5, "say approve again": a --warn-soft box in place of the voice line, not a new card.
  hint.classList.toggle("voice-hint--again", data.phase === "again");
}

// ---- answers ---------------------------------------------------------------------------------

/** Stopped / Not done: one row, then gone. */
function renderRowCard(glyph: string, word: string, desc: string, runId?: string, threadId?: string, summary?: string): void {
  if (!presentAnswer("result", ROW_FADE_MS, runId, threadId, summary)) return;
  drawCard({ state: "stopped", look: "result card--row", inner: "row-line", onclick: dismissUnlessControl, body: [
    icon(glyph), el("span", { class: "row-word" }, word), el("span", { class: "row-desc", title: desc }, desc), Card.iconButton("x", "Close", dismiss),
  ] });
}

// The result on screen, for the question card it may become.
let lastResult: Extract<Inbound, { type: "result" }>["data"] | null = null;

function renderResult(data: Extract<Inbound, { type: "result" }>["data"]): void {
  question = null;
  if (data.status === "cancelled") {
    // Esc or "stop": the owner knows what happened, so just acknowledge it.
    renderRowCard("stop", "Stopped", request ? `“${request}”` : data.summary || "The request was stopped.", data.run_id, data.thread_id);
    return;
  }
  if (data.status === "rejected") {
    renderRowCard("x", "Not done", data.summary, data.run_id, data.thread_id, `Not approved: ${clipLine(data.summary)}`);
    return;
  }
  if (data.origin === "reminder" || data.origin === "away") {
    renderDue(data);
    return;
  }
  lastResult = data;
  // What the run finished showing (the calendar's table, ADR-015 §6) is part of the answer.
  const finished = finishedArtifacts();
  const extra = [detailsText(data.details), ...finished.map((a) => `${a.title}\n${detailsText(a.data)}`)].filter(Boolean).join("\n\n");
  const copyable = [data.summary, extra].filter(Boolean).join("\n\n");
  const readable = finished.length ? finished[finished.length - 1] : null;
  const fuller = data.details ?? readable?.data ?? null;
  // A long answer opens in place, on this card (owner checks 2026-10-28: a separate reader
  // window wasn't easy to read). Open, it stays until "Read less", Esc or a click on it.
  let long = Panes.needsReader(data.summary, fuller) || finished.length > 1;
  const shape = A.shape(data.summary, fuller, long);
  const reading = Dsp.readingMs(display, A.readingMs(copyable));
  if (!presentAnswer("result", reading, data.run_id, data.thread_id, clipLine(data.summary))) return;
  if (long) pres = P.stays(pres);  // seams decision 6: with Show all, it stays until dismissed
  setExpanded(false);
  const body = el("div", { class: shape === "line" ? "answer answer--line" : `answer${long ? " answer--long" : ""}`, tabindex: long ? "0" : "-1" });
  const atEnd = (): void => { body.classList.toggle("answer--end", body.scrollTop + body.clientHeight >= body.scrollHeight - 2); };
  body.addEventListener("scroll", () => { noteScroll(); atEnd(); }, { passive: true });
  // A drawn diagram (blocks.ts): too wide to read on the card, the answer offers Expand after all.
  body.addEventListener(DIAGRAM_DRAWN, (ev: Event) => {
    const d = (ev as CustomEvent<{ wide: boolean; nodes: number }>).detail;
    if (long) return drawFoot();
    if (!d.wide) return;
    long = true;
    pres = P.stays(pres);  // Show all after all: it stays until dismissed (seams decision 6)
    showDeadline();
    body.classList.add("answer--long");
    body.tabIndex = 0;
    drawFoot();
    scheduleRegions();
  });
  const drawBody = (): void => {
    const parts: (HTMLElement | null)[] = shape === "line"
      ? renderBlocks(data.summary)
      : [
          ...renderBlocks(data.summary),
          renderDetails(data.details, expanded),
          ...finished.flatMap((a) => [el("p", { class: "section-title" }, a.title), renderDetails(a.data, expanded)]),
        ];
    body.replaceChildren(...parts.filter((n): n is HTMLElement => n !== null));
    scheduleRegions();
  };
  const foot = el("footer", { class: "card-foot" });
  const canShow = artifacts.size > finished.length;
  const showBtn = canShow
    ? el("button", { class: "btn btn--ghost", onclick: (ev: Event) => { ev.stopPropagation(); learnFrom("show"); askView("show"); } }, icon("external"), "Show")
    : null;
  const drawFoot = (): void => {
    if (long) {
      foot.replaceChildren(
        // Expand / Minimize (owner, 2026-11-24, item 5; was B5's Show all / Show less): the card moves into a
        // workspace at the screen's edge, sized to what it shows; Minimize, Esc or a click on the orb bring it back.
        // Without pane windows (the harness) it opens in place, 640 wide, as Show all did.
        toggleButton("show-all", expanded, EXPAND, () => morph(card, () => {
          setExpanded(!expanded);
          if (!expanded && reading !== null) { pres = P.restart(pres, reading, Date.now()); setHold(); }  // B5: the reading time starts again
          if (expanded && paneWindows) {
            let owners: number | null = null;
            try { owners = Number(localStorage.getItem(WORKSPACE_W_KEY)) || null; } catch { owners = null; }
            workspace = { kind: "workspace", title: request || "Answer", summary: data.summary, details: fuller, runId: data.run_id, pinned: false,
              w: Panes.workspaceWidth(fuller, window.screen.availWidth, owners) };
            card.classList.add("card--away");
            void syncPanes();
            drawRows();
            scheduleRegions();
          }
          body.classList.toggle("answer--open", expanded);
          card.classList.toggle("card--open", expanded);
          if (!expanded) body.scrollTop = 0;  // folds back to the top
          drawBody();
          drawFoot();
        }), "aria-expanded"),
        el("span", { class: "hint foot-gap" }, expanded ? "Stays while open" : ""),
        ...(showBtn ? [showBtn] : []),
        micButton(data.run_id),
        pinButton(data.run_id),
        copyButton(copyable, () => learnFrom("copy")),
      );
    } else {
      foot.replaceChildren(el("span", { class: "byline" }, byline(data.agent)), ...(showBtn ? [showBtn] : []), micButton(data.run_id), pinButton(data.run_id), copyButton(copyable, () => learnFrom("copy")));
    }
  };
  drawBody();
  drawFoot();
  // A5, Block · Caveat: the worker's one line on why the answer may be wrong, on Done cards only.
  // "Check sources" (the board's ghost button) opens this request's watch, where its sources are; only when it has some.
  const watched = (): boolean => !!L.find(live, data.run_id)?.open;
  const checkSources = (): HTMLElement | null => (L.find(live, data.run_id)?.sources.length
    ? toggleButton("caveat-sources", watched(), SOURCES, (next) => { if (next) openLive(data.run_id, "", ""); else liveAction("live-close", data.run_id); }) : null);
  const caveat = data.caveat
    ? el("div", { class: "caveat", role: "note" }, icon("scale"), el("p", {}, el("span", { class: "caveat-by" }, "The worker says: "), data.caveat), checkSources())
    : null;
  // B4: Swift's grey line on a refused shape sits under the words it explains (it rides the result's note).
  const fallback = data.note?.startsWith(FALLBACK_NOTE) ? data.note : null;
  const note = fallback ? null : data.note;
  drawCard({ state: "done", look: "result", onclick: dismissUnlessControl, origin: headRow(), thread: threadLines(), body: [note ? el("p", { class: "answer-note" }, note) : null, body, fallback ? el("p", { class: "answer-note answer-note--after" }, fallback) : null, caveat, nextRow(data.thread_id ?? null, canShow ? () => askView("show") : null, !!copyable), foot] });
}

// shortcut: the backend sends the fallback line as the result's note, so it is told by its opening words (shapes.fallback);
// upgrade to a `fallback` field on the frame (recorded in the interaction notes).
const FALLBACK_NOTE = "Shown as words:";

/** Pin on a Done card (owner, 2026-11-24): kept on the shelf above the stack, as many as the owner likes, and
 * reopened from there. The backend keeps the list; the card stays where it is, its button saying "Pinned". */
function pinButton(runId: string): HTMLElement {
  const id = `recent:${runId}`;
  let on = stack.items.some((i) => i.id === `pinned:${runId}`);
  const b = el("button", { class: "btn btn--ghost pin-btn", onclick: (ev: Event) => {
    ev.stopPropagation();
    on = !on;
    client.send({ type: "stack.action", data: { id, action: on ? "pin" : "unpin" } });
    draw();
  } });
  const draw = (): void => {
    paintToggle(b, on, PIN);
  };
  draw();
  return b;
}

/** Swift's question (ADR-017): asking while it speaks, then waiting for the answer for the
 * backend's whole reply window. Never "Done"; unanswered, the backend puts it in the stack. */
function renderQuestion(): void {
  if (!question || stageNow() !== "result") return;
  const q = question;
  const thread = q.data.thread_id ?? pres.threadId;
  const left = pres.followupUntil ? Math.max(0, pres.followupUntil - Date.now()) : 0;
  const leave = (action: "skip" | "end") => (): void => {
    if (thread) stackAction(`parked:${thread}`, action);
    question = null;
    dismiss();
  };
  drawCard({ state: speaking ? "asking" : "waiting", look: `result card--question${speaking ? "" : " card--waiting"}`, ...Card.questionParts({
    // ADR-019 §8.1: the owner's words are the origin line, not an "about …" beside the tag.
    asking: speaking, about: "", title: A.plainText(q.data.summary),
    pill: speaking ? "Speaking… I'll listen when I'm done" : "Listening for your answer", secs: Math.ceil(left / 1000), barMs: left,
    foot: [typeHint(true), el("button", { class: "btn btn--ghost", onclick: leave("skip") }, "Answer later"), el("button", { class: "btn btn--ghost", onclick: leave("end") }, "Cancel request")],
  }), origin: q.words && request ? headRow(null) : null });
}

/** "Or press Ctrl+… to type" at a question's footer: it can be answered in the text box too. */
const typeHint = (offered: boolean): HTMLElement =>
  offered && typeSpec && !typeTaken ? el("span", { class: "hint foot-gap" }, "Or press", keys(typeSpec), "to type") : el("span", { class: "foot-gap" });

/** Swift's question while a request runs (ADR-016 §5.1): said, then waiting for the answer, said,
 * typed or clicked. The backend closes it; unanswered, it goes to the stack with its conversation. */
function renderAsk(a: Q.Ask): void {
  const asking = speaking || a.phase === "asking";
  const left = Q.askLeft(a, Date.now());
  const own = Q.ownQuestion(a);
  const send = (ev: Event, msg: Parameters<typeof client.send>[0]): void => {
    ev.stopPropagation();
    client.send(msg);
  };
  drawCard({ state: asking ? "asking" : "waiting", look: `working card--question${asking ? "" : " card--waiting"}`, ...Card.questionParts({
    // Swift's own question says what it's about; ``request`` may be another request's words.
    asking, about: "", title: a.question, note: a.note,
    quote: questionQuote(a.quote),
    pill: Q.askPill(a, speaking), live: true, secs: left || null, barMs: left * 1000,
    options: Q.askButtons(a).map((o) => el("button", { class: "btn", "data-key": `${a.id}:${o}`, onclick: (ev: Event) => send(ev, { type: "ask.reply", data: { ask_id: a.id, text: o } }) }, o)),
    foot: [typeHint(!own), own ? null : el("button", { class: "btn btn--ghost", onclick: (ev: Event) => send(ev, { type: "run.stop", data: { run_id: a.runId, from: "question" } }) }, "Stop request")],
  }), origin: request && !own ? headRow(null) : null });
}

/** What a question's yes would write, all of it, under the worker's bar; a long one scrolls (decision 6). */
function questionQuote(quote: string): HTMLElement | null {
  const lines = quoteLines(quote);
  if (!lines.length) return null;
  const box = el("div", { class: "facts-text facts-text--mono", tabindex: "0", role: "document", "aria-label": "What it will write" },
    ...lines.map((line) => el("div", { class: "facts-line--agent" }, line.text || " ")));
  return el("div", { class: "facts" }, el("span", { class: "confirm-purpose-by" }, "What it will write, all of it (not your words)"), box, moreBelow(box));
}

function onAskMessage(data: Q.AskData): void {
  asked = Q.onAsk(asked, data, Date.now());
  if (stageNow() === "working") renderWorking();
}

/** A timer, alarm or reminder came due: it stays until Done (ADR-017). */
function renderDue(data: Extract<Inbound, { type: "result" }>["data"]): void {
  if (!presentAnswer("result", null, data.run_id, data.thread_id, clipLine(data.summary))) return;
  const kind = data.origin === "away" ? "away" : data.run_id.split("-")[1];
  const label = { timer: "Timer", alarm: "Alarm", reminder: "Reminder", away: "While you were away" }[kind] ?? "Reminder";
  // The label says what it is; the title is the rest ("Reminder: call mum." → "Call mum.").
  const rest = data.summary.replace(/^(While you were away|Reminder): /, "");
  const title = rest.charAt(0).toUpperCase() + rest.slice(1);
  drawCard({ state: "due", look: "result card--due", role: "alert", inner: "due", body: [
    el("span", { class: "due-icon" }, icon(kind === "timer" ? "timer" : "bell")),
    el("span", { class: "due-text" }, el("p", { class: "due-label" }, label), el("p", { class: "due-title" }, title)),
    // B14: "+5 min" sets the card's timers again (the backend takes them from its own items, never this card).
    kind === "timer" ? el("button", { class: "btn btn--ghost btn--big", onclick: (ev: Event) => {
      ev.stopPropagation();
      client.send({ type: "due.snooze", data: { run_id: data.run_id } });
      dismiss();
    } }, "+5 min") : null,
    el("button", { class: "btn btn--primary btn--big", onclick: (ev: Event) => {
      ev.stopPropagation();
      dismiss();
      if (kind === "timer") gotIt(T.doneLine(data.summary));
    } }, "Done"),
  ] });
}

/** Tables, lists and text the run finished showing (the calendar's "Your calendar: …"). */
type Finished = Extract<Artifact, { kind: "text" | "list" | "table" }>;
function finishedArtifacts(): Finished[] {
  return [...artifacts.values()].filter((a): a is Finished => (a.kind === "table" || a.kind === "list" || a.kind === "text") && a.phase === "done");
}

/** One line of an answer, for the thread's history. */
function clipLine(text: string, max = 90): string {
  const flat = text.replace(/\s+/g, " ").trim();
  return flat.length <= max ? flat : `${flat.slice(0, max - 1).trimEnd()}…`;
}

/** Clicking a card dismisses it, except on its controls, open text, or after dragging it. */
function dismissUnlessControl(ev: Event): void {
  const e = ev as MouseEvent;
  if ((ev.target as HTMLElement).closest("button, a, .detail, details, .answer--open, .draft-body, .mail-body")) return;
  if (pressAt && Math.abs(e.screenX - pressAt.x) + Math.abs(e.screenY - pressAt.y) > 4) return;  // it was a drag
  if (window.getSelection()?.toString()) return;  // selecting text
  dismiss();
}

// Shown when Swift is launched again while already running (single-instance plugin).
function renderAlreadyRunning(): void {
  if (!presentAnswer("notice", READY_FADE_MS + 1500)) return; // never over a request
  renderNotice("Swift is already running", el("span", {}, "Hold ", pttKeys(), " and speak. Its icon is in the system tray."));
}

/** D10: "Swift is ready" only on a first start, after an update or after a crash. A launch that ends
 * (Quit, Restart, Windows closing it) marks itself clean as its page goes. */
async function sayReadyIfNew(): Promise<void> {
  const version = await getVersion().catch(() => "dev");
  window.addEventListener("pagehide", () => endRun(version));
  if (saysReady(startRun(version), version)) window.setTimeout(renderReady, 400);
}

function renderReady(): void {
  if (card.classList.contains("card--in") || !presentAnswer("notice", READY_FADE_MS)) return;
  renderNotice("Swift is ready", el("span", {}, "Hold ", pttKeys(), " and speak."));
}

/** One of Swift's own notices (ready, already running): a check, a title, a line. */
function renderNotice(title: string, line: HTMLElement): void {
  drawCard({ state: "notice", look: "result", onclick: dismissUnlessControl, body: [Card.failBlock(el("span", { class: "ok-dot" }, icon("check")), title, line)] });
}

// ADR-019 §8.3: a request's Failed card left in front this long moves to the stack, still Failed, and still counts
// on the badge (D9). The stack row is the overlay's own (like a timer's): Open shows the card again, End drops it.
const FAILED_TO_STACK_MS = (location.pathname.includes("/dev/") && Number(new URLSearchParams(location.search).get("failms"))) || 10 * 60_000;
let failedFront: { problem: Problem; since: number; words: string } | null = null;
let failedStack: { entry: S.Stack["items"][number]; problem: Problem }[] = [];
let failedIds = 0;

/** Each second: a Failed card in front for FAILED_TO_STACK_MS moves to the stack. */
function moveFailed(now: number): void {
  if (!failedFront || now - failedFront.since < FAILED_TO_STACK_MS) return;
  const f = failedFront;
  failedFront = null;
  if (pres.card.kind !== "error" || !card.classList.contains("card--in")) return;  // something else is in front
  const entry = { id: `failed:${++failedIds}`, kind: "failed" as const, title: f.words ? clipLine(f.words, 60) : f.problem.title, reason: "failed", since_ms: f.since, thread_id: f.problem.threadId ?? null };
  failedStack = [...failedStack, { entry, problem: f.problem }];
  onStackMessage(backendStack);
  dismiss();
}

/** Open or End on a Failed row of the stack (the overlay's own: the backend never had it). */
function failedAction(id: string, action: StackAction): void {
  if (action === "skip") return;
  const f = failedStack.find((x) => x.entry.id === id);
  failedStack = failedStack.filter((x) => x.entry.id !== id);
  onStackMessage(backendStack);
  if (action === "open" && f) renderProblem(f.problem);
}

type Problem = {
  title: string;
  message: string;
  hint?: string;
  detail?: string | null;
  severity?: "error" | "info";
  retry?: boolean;
  logs?: boolean;
  // Restart Swift (the engine stopped: audit 2026-10, B-04).
  restart?: boolean;
  agent?: Agent | null;
  // Stays until dismissed: Swift can't work until it's fixed.
  sticky?: boolean;
  glyph?: string;
  runId?: string;
  threadId?: string;
  // A run Swift started (ADR-019 §8.4): Failed, with Swift's origin on the left ("Scheduled · nightly backup").
  origin?: Origin;
  originDetail?: string;
};

const ORIGIN_LABEL: Record<Origin, string> = {
  asked: "You asked", scheduled: "Scheduled", watching: "Watching", reminder: "Reminder", noticed: "Noticed", learned: "Learned", away: "While you were away",
};

/** SPEC §3 slot 2, Swift started: a 20 px disc with its mark, the label, "· detail". */
function swiftOrigin(origin: Origin, detail?: string): HTMLElement {
  return el("header", { class: "card-head origin--swift" },
    el("span", { class: "origin-mark" }, icon(origin === "scheduled" ? "timer" : origin === "reminder" ? "bell" : "info")),
    el("b", {}, ORIGIN_LABEL[origin]), detail ? el("span", { class: "origin-detail" }, `· ${detail}`) : null,
    Card.iconButton("x", "Close", dismiss));
}

function renderProblem(p: Problem): void {
  const info = p.severity === "info";
  // ADR-019 §8.3: a request's Failed card never fades and has no reading bar; it stays until the owner closes it
  // or the next request takes the front.
  const swiftStarted = p.origin !== undefined && p.origin !== "asked";
  const ofRequest = !!(p.runId || p.threadId) || swiftStarted;
  const failed = ofRequest && !info;
  if (!presentAnswer("error", p.sticky || failed ? null : info ? INFO_FADE_MS : p.retry ? RETRY_FADE_MS : ERROR_FADE_MS, p.runId, p.threadId, clipLine(p.title))) return;
  failedFront = failed ? { problem: p, since: Date.now(), words: request } : null;
  let open = false;
  const detail = p.detail ? el("pre", { class: "detail", hidden: true }, p.detail) : null;
  const toggle = detail
    ? el("button", { class: "link link--quiet", "aria-expanded": "false", onclick: (ev: Event) => {
        ev.stopPropagation();
        open = !open;
        detail.hidden = !open;
        toggle!.setAttribute("aria-expanded", String(open));
        toggle!.textContent = open ? "Hide details" : "Details";
        scheduleRegions();
      } }, "Details")
    : null;
  const actions: HTMLElement[] = [];
  // Logs are for developers (owner, 2026-11-19): only with config.yaml's debug on.
  if (p.logs && debugEnabled) actions.push(el("button", { class: "btn btn--ghost", onclick: () => void invoke("open_logs") }, "Open logs"));
  if (p.restart) {
    actions.push(el("button", { class: "btn btn--primary", onclick: (ev: Event) => {
      (ev.currentTarget as HTMLButtonElement).disabled = true;
      restartSwift();
    } }, "Restart Swift"));
  }
  // ADR-019 §8.3: a request's Failed card keeps what it did (its steps, the last one where it failed) and tries
  // again from that step; Swift tells the worker where to pick up (retrying.py), never in the owner's words.
  const partial = ofRequest && !info && steps.length > 1 ? steps.slice() : null;
  if (p.retry) {
    const from = partial ? partial.length : 0;
    actions.push(
      el("button", { class: "btn btn--primary", onclick: (ev: Event) => {
        (ev.currentTarget as HTMLButtonElement).disabled = true;
        if (!client.send({ type: "retry", data: from ? { from_step: from } : {} })) renderConnection(true);
      } }, from ? `Try again from step ${from}` : "Try again"),
    );
  }
  const done = partial
    ? el("ol", { class: "fail-steps", "aria-label": "What it did before it failed" }, ...partial.map((text, i) =>
      el("li", { class: i === partial.length - 1 ? "fail-step fail-step--failed" : "fail-step" },
        el("span", { class: "fail-step-mark", "aria-hidden": "true" }, i === partial.length - 1 ? "!" : "✓"), text)))
    : null;
  const bang = p.glyph === "spin"
    ? el("span", { class: "spinner", "aria-hidden": "true" })
    : el("span", { class: info ? "bang bang--info" : "bang", "aria-hidden": "true" }, info ? "i" : "!");
  drawCard({
    // Failed names a request's failure; a problem with no request is Swift's own notice.
    state: ofRequest && !info ? "failed" : "notice", look: info ? "error card--info" : "error", role: info ? "status" : "alert", onclick: dismissUnlessControl,
    // No request to name: the close button sits in the corner.
    // Sticky problems (reconnecting, restarting, stopped) have no close (board 9 §4).
    lead: !ofRequest && !p.sticky && Card.iconButton("x", "Close", dismiss, { style: "position:absolute;top:8px;right:8px" }),
    origin: swiftStarted ? swiftOrigin(p.origin!, p.originDetail) : ofRequest && headRow(),
    body: [Card.failBlock(bang, p.title, withKeys(p.message, pttSpec), p.hint && withKeys(p.hint, pttSpec)), done, detail],
    foot: toggle || actions.length || p.agent ? [toggle ?? (p.agent ? el("span", { class: "byline" }, byline(p.agent)) : null), el("span", { class: "foot-gap" }), ...actions] : undefined,
  });
}

function renderError(data: ErrorData): void {
  renderProblem({
    title: data.title || "Something went wrong",
    message: data.message,
    hint: data.hint,
    detail: data.detail,
    severity: data.severity ?? "error",
    retry: data.retry,
    logs: LOGGED.has(data.code),
    agent: data.agent ?? null,
    threadId: data.thread_id,
    origin: data.origin,
    originDetail: data.origin_detail,
  });
}

/** What the owner sees about the backend connection when it matters (PTT, startup failure). */
function renderConnection(asked: boolean): void {
  const status = connection;
  if (status.phase === "connected") return;
  if (status.phase === "starting") {
    if (!asked) return;
    renderProblem({ title: "Swift is still starting", message: "It'll be ready in a moment. Try again in a few seconds.", severity: "info", glyph: "info" });
    return;
  }
  if (status.phase === "lost") {
    renderProblem({ title: "Reconnecting to Swift…", message: "Your next request will work once it's back.", severity: "info", glyph: "spin", sticky: true });
    return;
  }
  const problem = describeBackendProblem(status.problem);
  // The raw diagnostic is a developer's; a config.yaml mistake is the owner's to fix, so its detail always shows.
  const detail = debugEnabled || status.problem.startsWith("config ") ? problem.detail : null;
  renderProblem({ ...problem, detail, sticky: true, logs: true });
}

/** Restart Swift (the tray, or a stopped engine's card): Rust ends the old engine and starts a new
 * one; this overlay reconnects by itself, and the card goes once it's back. */
function restartSwift(): void {
  void invoke("restart_backend").catch((err) => onRestartFailed(String(err)));
}

function onRestartFailed(problem: string): void {
  renderProblem({ title: "Swift couldn't restart", message: problem, hint: "Quit Swift from the tray icon and start it again.", logs: true, sticky: true });
}

// From either Restart Swift (the native tray menu's too): say so until the new engine is connected.
void listen("backend-restarting", () => {
  renderProblem({ title: "Restarting Swift…", message: "It'll be ready in a few seconds.", severity: "info", glyph: "spin", sticky: true });
});
void listen<string>("backend-restart-failed", ({ payload }) => onRestartFailed(payload));

// ---- hover, drag, Read more and scrolling hold an answer (the presenter keeps the time) -------

/** "Read more" holds the answer while it's open; "Read less" gives back the time it had left. */
function setExpanded(open: boolean): void {
  if (open === expanded) return;
  expanded = open;
  if (!open && workspace) {
    workspace = null;  // the workspace closes, and the card is back where it was
    card.classList.remove("card--away");
    void syncPanes();
    scheduleRegions();
  }
  setHold(!open);
  // The deck folds to one edge at once, so a long answer isn't squeezed (ADR-018); it unfolds 160 ms after
  // the card folds back (B5).
  if (open) drawRows();
  else window.setTimeout(drawRows, 160);
  void syncEscape();
}

// Expand's workspace while it's open (owner, 2026-11-24), and where the owner's own width is kept.
let workspace: Panes.WorkspaceView | null = null;
const WORKSPACE_W_KEY = "swift.workspace.w";

/** B5: an expanded card folds back with Minimize, Esc or a click on the orb. */
const foldExpanded = (): void => card.querySelector<HTMLElement>('.show-all[aria-expanded="true"]')?.click();

// Scrolling a long answer holds it too, until a moment after the last scroll.
let scrollHold = 0;
let scrolling = false;
function noteScroll(): void {
  scrolling = true;
  setHold();
  window.clearTimeout(scrollHold);
  scrollHold = window.setTimeout(() => { scrolling = false; setHold(); }, 400);
}

function setHold(restore = false): void {
  const selecting = !!window.getSelection()?.toString() && card.contains(window.getSelection()?.anchorNode ?? null);
  const watching = !!pres.card.runId && !!L.find(live, pres.card.runId)?.open;
  pres = P.onHold(pres, hovering || dragging || expanded || scrolling || selecting || watching, Date.now(), restore);
  showDeadline();
}
document.addEventListener("selectionchange", () => setHold());

function setHover(inside: boolean): void {
  hovering = inside;
  if (!inside) card.classList.remove("card--hover");
  setHold();
}

// The pointer on the card itself, not on an edge behind it: a working card that shrank opens only
// then, or an edge would move out from under the pointer. The window sees pointer moves only while
// the pointer is over a hit region; its enter and leave events can be stale, so these are moves.
card.addEventListener("pointermove", () => {
  card.classList.add("card--hover");
  lastLookAt = Date.now();
  if (quiet) {
    quiet = false;
    if (stageNow() === "working") renderWorking();
  }
}, { passive: true });
rowsEl.addEventListener("pointermove", () => card.classList.remove("card--hover"), { passive: true });

// ---- the one clock: answers fade and the reply window counts down only here ---------

// The stack's rings (time left before an item leaves) move on by themselves: redraw them now and then.
window.setInterval(() => {
  if (!stack.items.some((i) => i.expires_ms)) return;
  void syncPanes();
  drawStackInline();
}, 15_000);

window.setInterval(() => {
  moveFailed(Date.now());
  autoWatch(Date.now());
  const r = P.tick(pres, Date.now());
  pres = r.p;
  if (r.hide) {
    question = null;
    draining = true;
    setStage("idle");
    draining = false;
  }
  drawFollowup(r.followupLeft);
  drawTimer();
  // The card in front is gone but another request still runs: bring it forward.
  const next = P.promotion(pres);
  if (next && next !== promoted) askFocus(next);
}, 250);

// ---- click-through regions ---------------------------------------------------

// Timers, not requestAnimationFrame: rAF can be throttled for a background
// webview, and a stale region would leave an invisible click-blocking area.
let regionTimers: number[] = [];

function sendRegions(): void {
  const cardShown = card.classList.contains("card--in") && !card.classList.contains("card--held");
  // Outermost hit areas only: a nested one adds nothing. The capsule is one only with a button.
  const rects = Array.from(document.querySelectorAll<HTMLElement>("[data-hit]"))
    .filter((node) => !node.parentElement?.closest("[data-hit]"))
    .filter((node) => (node === card ? cardShown : true))
    .filter((node) => !node.closest("[hidden]"))
    .map((node) => {
      const r = node.getBoundingClientRect();
      return { x: r.left, y: r.top, w: r.width, h: r.height };
    })
    .filter((r) => r.w > 0 && r.h > 0);
  const key = JSON.stringify(rects);
  if (key === lastRegions) return;
  lastRegions = key;
  void invoke("set_hit_regions", { rects });
}

function scheduleRegions(): void {
  regionTimers.forEach((t) => window.clearTimeout(t));
  // Now, and again once what moved (160 ms for the card, 280 ms for an edge) has settled.
  regionTimers = [window.setTimeout(sendRegions, 0), window.setTimeout(sendRegions, 220), window.setTimeout(sendRegions, 320)];
  if (!card.classList.contains("card--in")) sendRegions();
}
new ResizeObserver(scheduleRegions).observe(card);
new ResizeObserver(scheduleRegions).observe(capsuleEl);

// ---- moving the overlay -----------------------------------------------------------

// Pressing a card anywhere but a control hands the drag to Rust, which follows the cursor; the
// card stays where it is dropped (a press without moving is a click).
card.addEventListener("pointerdown", (ev) => {
  const target = ev.target as HTMLElement;
  pressAt = { x: ev.screenX, y: ev.screenY };
  if (ev.button !== 0 || target.closest("button, a, input, .answer--open, .detail, .draft-body, .mail-body--full, .facts-text")) return;
  void invoke("begin_drag");
});

function setAnchor(anchor: string): void {
  stage.dataset.anchor = anchor;
  scheduleRegions();
}

// ---- once a second: elapsed time, stall note, confirm countdown -----------------

let sweepTick = 0;

window.setInterval(() => {
  if (stageNow() === "working") {
    const node = card.querySelector<HTMLElement>(".elapsed");
    if (node && Date.now() - runStarted > ELAPSED_AFTER_MS) node.textContent = V.elapsed(runStarted);
    const linked = card.querySelector<HTMLElement>(".run-link-time");
    if (linked && pres.runId) linked.textContent = V.elapsed(L.find(live, pres.runId)?.startedMs ?? runStarted);
    if (isStalled(Date.now()) !== !!card.querySelector(".note")) renderWorking();
    // No news and nobody looking: shrink to the one line (ADR-015 §3.3, ADR-017: 12 s).
    if (!quiet && Panes.workingQuiet(Math.max(lastStepAt, runStarted, lastLookAt), Date.now(), hovering)) {
      quiet = true;
      renderWorking();
    }
    drawCapsule();
  } else if (stageNow() === "confirm") tickConfirm();
  if (pres.rows.length) drawRows();  // their elapsed time, and "Got it" settling
  // The stack's glow fades: that's in what's wanted.
  // OC492-05: the sweep first. A sync is busy until its microtasks run, so a sweep after it in this tick was always skipped.
  if (++sweepTick % 3 === 0) void sweepPanes();
  if (paneWindows && stack.items.length) void syncPanes();
  setLive(L.tick(live, Date.now(), liveHovered()));
  if (!paneWindows && L.openRuns(live).some((r) => !r.ended)) {
    for (const node of liveEl?.querySelectorAll<HTMLElement>(".live--running .elapsed") ?? []) {
      const r = L.find(live, node.closest<HTMLElement>("[data-run]")?.dataset.run ?? "");
      if (r) node.textContent = V.elapsed(r.startedMs);
    }
  }
  const shrunk = Panes.readerTick(reader, Date.now(), false);
  if (shrunk !== reader) {
    reader = shrunk;
    void syncPanes();
  }
}, 1000);

/** Inline live views the pointer is on (the harness); a pane window reports its own (live-touch). */
function liveHovered(): Set<string> {
  return new Set([...(liveEl?.querySelectorAll<HTMLElement>("[data-run]:hover") ?? [])].map((n) => n.dataset.run ?? ""));
}

// ---- Esc: only grabbed while a card waits, Swift types into an app or talks, or something folds (HA-UI-01) ----

async function syncEscape(): Promise<void> {
  const want = C.grabsEscape({ stage: stageNow(), writing: current?.activity === "writing", speaking, folds: stack.expanded || expanded, typing: !!typing });
  if (want === escapeActive) return;
  escapeActive = want;
  try {
    await invoke("set_escape", { active: want });
  } catch (err) {
    console.warn("Esc hotkey:", err);
  }
}

/** Esc: Swift stops talking first, then the request stops, then the open stack folds up. */
function onEscape(): void {
  if (speaking) stopSpeaking();
  else if (ACTIVE.has(stageNow())) client.send({ type: "cancel", data: {} });
  else if (stack.expanded) collapseStack();
  else if (expanded) foldExpanded();
}

// ---- backend messages ----------------------------------------------------------

/** Each frame is applied whole, then acknowledged (``screen``): the backend hears what was drawn. */
function onFrame(msg: Inbound & { n?: number }): void {
  frameN = msg.n ?? frameN;
  inFrame = true;
  try {
    onMessage(msg);
  } finally {
    inFrame = false;
    reportScreen(P.CARD_FRAMES.has(msg.type));
  }
}

function onMessage(msg: Inbound): void {
  if (wantsRaise(msg)) void invoke("raise").catch(() => {});  // on top again, where it is
  if (msg.type !== "level") recent.push(`${msg.type}${"state" in msg.data ? `:${msg.data.state}` : ""}`), recent.splice(0, recent.length - 30);
  switch (msg.type) {
    case "hello.ok":
      if (msg.data.instance && backendInstance && msg.data.instance !== backendInstance) forgetBackend();
      backendInstance = msg.data.instance ?? backendInstance;
      debugEnabled = msg.data.debug;
      void invoke("set_developer", { on: debugEnabled }).catch(() => {});  // the tray's Open logs
      if (msg.data.hotkeys.push_to_talk) pttSpec = msg.data.hotkeys.push_to_talk;
      typeSpec = msg.data.hotkeys.type ?? "";
      sendSpeak();  // A8: this PC's choice, again for each backend
      void registerHotkeys(msg.data.hotkeys);
      if (msg.data.explore) explore = msg.data.explore;
      hints = msg.data.hints ?? null;
      drawCapsule();
      void invoke("set_status", { text: `Swift: ready. Hold ${pttText()} to talk.` }).catch(() => {});
      break;
    case "state":
      if (msg.data.agent !== undefined) agent = msg.data.agent;
      setStage(msg.data.state, msg.data.run_id ?? null, msg.data.thread_id ?? null);
      if (msg.data.run_id && request) setLive(L.name(live, msg.data.run_id, request, request));
      break;
    case "level":
      orb.setLevel(msg.data.rms);
      noteLevel(msg.data.rms);
      break;
    case "transcript":
      transcriptText = msg.data.text;
      if (msg.data.text && quietNow) quietNow = false;
      if (msg.data.final) {
        request = msg.data.text;
        typed = !!msg.data.typed;
        heardClip = msg.data.clip ?? null;
      }
      drawCapsule();
      break;
    case "step":
      steps = [...steps, msg.data.text].slice(-MAX_STEPS);
      lastStepAt = Date.now();
      quiet = false;
      current = { activity: msg.data.activity, agent: msg.data.agent ?? agent, subagent: msg.data.subagent ?? false, app: msg.data.app };
      if (stageNow() === "working") renderWorking();
      void syncEscape();  // writing into an app takes Esc; other steps give it back (HA-UI-01)
      break;
    case "confirm.request":
      pres = P.onConfirm(pres, msg.data.request_id, msg.data.run_id, Date.now());
      checkPresenter();
      renderConfirm(msg.data);
      break;
    case "confirm.voice":
      renderConfirmVoice(msg.data);
      break;
    case "result":
      if (asked?.runId === msg.data.run_id) asked = null;  // its request ended: the question with it
      if (Panes.editRunEnded(typing?.edit, msg.data.run_id)) closeEdit();  // its card went with it (owner check 492)
      setLive(L.ended(live, msg.data.run_id, msg.data.status, msg.data.summary, msg.data.details ?? null, Date.now()));
      renderResult(msg.data);
      break;
    case "error":
      if (msg.data.code === "bad_message") {
        // A frame the backend couldn't read (version skew after a reload): never the owner's card (O-05).
        console.warn("backend refused a frame:", msg.data.message);
        break;
      }
      if (pres.runId) setLive(L.ended(live, pres.runId, "error", msg.data.title ?? msg.data.message, null, Date.now()));
      if (Panes.editRunEnded(typing?.edit, pres.runId)) closeEdit();  // the run in front: an error frame has no run id
      renderError(msg.data);
      break;
    case "live":
      setLive(L.since(L.onItem(live, msg.data.run_id, msg.data, Date.now()), msg.data.run_id, runStart(msg.data.run_id)));
      break;
    case "watch":
      if (msg.data.open) setLive(L.since(L.watch(live, msg.data.run_id, msg.data.title ?? "", msg.data.words ?? "", Date.now()), msg.data.run_id, runStart(msg.data.run_id)));
      else setLive(L.close(live, msg.data.run_id));
      break;
    case "artifact":
      onArtifact(msg.data);
      break;
    case "view":
      onView(msg.data);
      break;
    case "run.voice":
      onRunVoice(msg.data);
      break;
    case "followup":
      onFollowup(msg.data);
      break;
    case "presence":
      onPresence(msg.data);
      break;
    case "confirm.hold":
      onConfirmHold(msg.data);
      break;
    case "call.end":
      onCallEnd(msg.data.seconds, msg.data.why ?? "call");
      break;
    case "draft.edit_refused":
      onEditRefused(msg.data);
      break;
    case "countdown":
      pres = P.onCountdown(pres, msg.data.request_id, msg.data.left_s, msg.data.running, Date.now());
      tickConfirm();
      break;
    case "resume.offer":
      onResumeOffer(msg.data);
      break;
    case "runs":
      onRuns(msg.data);
      break;
    case "stack":
      onStackMessage([...msg.data.items, ...(msg.data.pins ?? []), ...(msg.data.history ?? [])]);  // finished ones after what waits
      break;
    case "history":
      setHistory(msg.data.open);
      break;
    case "next_meeting":
      nextMeeting = msg.data.items[0] ?? null;
      break;
    case "timers":
      timers = msg.data.items;
      onStackMessage(backendStack);
      drawTimer();
      break;
    case "heard":
      onHeard(msg.data);
      break;
    case "speech":
      caption = msg.data.speaking ? msg.data.text ?? "" : "";
      onSpeech(msg.data.speaking);
      break;
    case "ask":
      onAskMessage(msg.data);
      break;
  }
}

/** Swift started or stopped talking: the capsule's Speaking and Stop, and the question card. */
function onSpeech(now: boolean): void {
  if (speaking === now) return;
  speaking = now;
  drawCapsule();
  void syncEscape();
  if (question) renderQuestion();
  if (asked && stageNow() === "working") renderWorking();
}

/** Swift heard its name or the hotkey: the capsule says so at once, before any transcription. */
function onHeard(data: Extract<Inbound, { type: "heard" }>["data"]): void {
  const arrived = performance.now();
  heardNow = H.heard(Date.now(), data.source, data.text);
  drawCapsule();
  // The design asks for the heard capsule within 100 ms of the wake word: log how long drawing took.
  if (debugEnabled) requestAnimationFrame(() => console.debug(`[overlay] heard drawn ${Math.round(performance.now() - arrived)} ms after the message`));
  window.clearTimeout(heardTimer);
  heardTimer = window.setTimeout(() => { heardNow = null; drawCapsule(); }, H.HEARD_MS);
}

/** While listening: flag a mic that hears nothing for 4 s, so silence isn't mistaken for "Swift is broken". */
function noteLevel(rms: number): void {
  if (stageNow() !== "listening") return;
  loudest = Math.max(loudest, rms);
  const quietThen = rms < C.QUIET_LEVEL && loudest < C.QUIET_LEVEL && performance.now() - listenStarted > C.QUIET_MS;
  const next = rms >= C.QUIET_LEVEL ? false : quietThen || quietNow;
  if (next !== quietNow) {
    quietNow = next;
    drawCapsule();
  }
}

function onStatus(status: ConnectionStatus): void {
  const was = connection.phase;
  connection = status;
  stage.dataset.backend = status.phase;
  refreshTray();
  if (status.phase === "connected") {
    // Clear a connection card, and say hello once per launch.
    if (was === "lost" || was === "failed") {
      setStage("idle");
      // No frame will end its run (a restarted backend has new ones); its text stays kept for a card that comes back.
      if (typing?.edit) closeTyping();
    }
    if (!everConnected) void sayReadyIfNew();
    everConnected = true;
    return;
  }
  const tooltip = { starting: "Swift: starting…", lost: "Swift: reconnecting…", failed: "Swift: stopped. Open the logs from this menu." }[status.phase];
  void invoke("set_status", { text: tooltip }).catch(() => {});
  if (status.phase === "failed") {
    // Reported once; the retries behind it stay quiet until something changes.
    if (was !== "failed") renderConnection(false);
  } else if (status.phase === "lost" && ACTIVE.has(stageNow())) {
    // The run it was doing is gone with the connection.
    orb.stop();
    speaking = false;
    renderConnection(true);
  }
}

type HotkeyProblem = { name: string; spec: string; reason: "invalid" | "in_use"; detail: string };

/** TYPE-09: a typing key another app holds is tried again each minute, so it works as soon as the app lets go. */
function trackTypeKey(problem: HotkeyProblem | undefined): void {
  if (typeRetry !== null) window.clearTimeout(typeRetry);
  typeRetry = null;
  typeTaken = problem?.reason === "in_use";
  if (typeTaken) typeRetry = window.setTimeout(() => void retryTypeKey(), TYPE_RETRY_MS);
  refreshTray();
}

async function retryTypeKey(): Promise<void> {
  typeRetry = null;
  try {
    const problems = await invoke<HotkeyProblem[]>("register_hotkeys", { hotkeys: { type: typeSpec } });
    trackTypeKey(problems.find((p) => p.name === "type"));
  } catch {
    typeRetry = window.setTimeout(() => void retryTypeKey(), TYPE_RETRY_MS);  // the shell wasn't ready: again
  }
}

async function registerHotkeys(hotkeys: Record<string, string>): Promise<void> {
  const wanted: Record<string, string> = {};
  if (hotkeys.push_to_talk) wanted.push_to_talk = hotkeys.push_to_talk;
  if (debugEnabled && hotkeys.debug) wanted.debug = hotkeys.debug;
  if (hotkeys.type) wanted.type = hotkeys.type;
  if (hotkeys.card) wanted.card = hotkeys.card;  // A7, keyboard entry
  const problems = await invoke<HotkeyProblem[]>("register_hotkeys", { hotkeys: wanted });
  const ptt = problems.find((p) => p.name === "push_to_talk");
  if (ptt) {
    // Without push-to-talk Swift can't be used at all: this stays until dismissed.
    renderProblem({
      title: "Push-to-talk isn't working",
      message: ptt.reason === "in_use" ? `${hotkeyParts(ptt.spec).join("+")} is already used by another app.` : `“${ptt.spec}” isn't a shortcut Swift understands.`,
      hint: "Pick another shortcut for hotkeys.push_to_talk in config.yaml, then restart Swift.",
      detail: ptt.detail,
      sticky: true,
    });
  } else if (problems.length) {
    console.warn("hotkeys:", problems);
  }
  const typeKey = problems.find((p) => p.name === "type");
  if (typeKey?.reason === "invalid") typeSpec = "";  // never works; a taken key stays in the tray (TYPE-09)
  trackTypeKey(typeKey);
  if (typeKey && !ptt) {
    renderProblem({
      title: "The typing shortcut isn't working",
      message: typeKey.reason === "in_use" ? `${hotkeyParts(typeKey.spec).join("+")} is already used by another app.` : `“${typeKey.spec}” isn't a shortcut Swift understands.`,
      hint: "Pick another one for hotkeys.type in config.yaml, or use “Type to Swift” in the tray menu.",
      detail: typeKey.detail,
      severity: "info",
    });
  }
  if (readyTimes === null) {
    // Startup time, measured once per launch: process start to "usable".
    const t = await invoke<{ startup_ms: number; backend_ms: number | null }>("overlay_ready");
    readyTimes = { startup_ms: Number(t.startup_ms), backend_ms: t.backend_ms === null ? null : Number(t.backend_ms) };
  }
  // Every connection, not once per page: the backend then tells this overlay everything on screen (O-01, O-02).
  client.send({ type: "ready", data: readyTimes });
}

/** A different backend answered (Swift restarted): what the last one put on screen is gone. The new
 * one sends what is on screen now, after ``ready``. */
function forgetBackend(): void {
  asked = null;
  onMessage({ type: "stack", data: { items: [] } });
  onMessage({ type: "runs", data: { focus: null, rows: [], waiting: 0 } });
  onMessage({ type: "state", data: { state: "idle" } });
}

// ---- hotkeys from Rust -----------------------------------------------------------

void listen<{ name: string; state: "down" | "up" }>("hotkey", ({ payload }) => {
  if (payload.name === "escape" && payload.state === "down") {
    onEscape();
  } else if (payload.name === "debug" && payload.state === "down" && debugEnabled && !ACTIVE.has(stageNow())) {
    // Ignored while busy (the backend would ignore it too), so the cycle doesn't skip a scenario.
    const scenario: Scenario = SCENARIOS[scenarioIndex++ % SCENARIOS.length];
    client.send({ type: "debug.run", data: { scenario } });
  } else if (payload.name === "type" && payload.state === "down") {
    toggleTyping();
  } else if (payload.name === "card" && payload.state === "down") {
    enterCard();
  } else if (payload.name === "push_to_talk") {
    const sent = client.send({ type: "ptt", data: { state: payload.state } });
    if (!sent && payload.state === "down") renderConnection(true);
    // Mid-run, the backend listens for "show me" / "stop" and reports it as run.voice (ADR-010 §6).
  }
});

void listen<{ inside: boolean }>("hover", ({ payload }) => setHover(payload.inside));
void listen("already-running", () => renderAlreadyRunning());
void listen<{ anchor: string }>("placement", ({ payload }) => setAnchor(payload.anchor));
void listen<boolean>("drag", ({ payload }) => {
  stage.dataset.dragging = String(payload);
  const ended = dragging && !payload;
  dragging = payload;
  setHold(ended);
});

void invoke<{ anchor: string }>("get_placement").then((p) => setAnchor(p.anchor)).catch(() => {});
drawCapsule();
client.start();

// Dev harness: the presenter and the capsule's inputs, for checks by eye (never used by the app).
(window as unknown as Record<string, unknown>).__overlay = {
  get pres() { return pres; },
  get presence() { return capsuleEl.dataset.p; },
  get speaking() { return speaking; },
  // Swift's own notices, by name, for the harness's design states (board 9 §4). Draws only.
  notice(name: string): void {
    const engine = { title: "Swift's engine stopped", message: "Swift's engine stopped unexpectedly. Nothing you asked was lost.", sticky: true, logs: true, restart: true };
    const all: Record<string, () => void> = {
      ready: renderReady,
      running: renderAlreadyRunning,
      starting: () => renderProblem({ title: "Swift is still starting", message: "It'll be ready in a moment. Try again in a few seconds.", severity: "info", glyph: "info" }),
      reconnecting: () => renderProblem({ title: "Reconnecting to Swift…", message: "Your next request will work once it's back.", severity: "info", glyph: "spin", sticky: true }),
      restarting: () => renderProblem({ title: "Restarting Swift…", message: "It'll be ready in a few seconds.", severity: "info", glyph: "spin", sticky: true }),
      stopped: () => renderProblem(engine),
      cantRestart: () => onRestartFailed("The engine didn't start again."),
      hotkey: () => renderProblem({ title: "Push-to-talk isn't working", message: "Ctrl+Shift+Space is already used by another app.", hint: "Pick another shortcut for hotkeys.push_to_talk in config.yaml, then restart Swift.", sticky: true }),
    };
    all[name]?.();
  },
};
