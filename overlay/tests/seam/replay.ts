// The overlay's side of the seam test (tests/unit/test_seam_replay.py): frames the real backend sent,
// on stdin as JSON, go through the real presenter and question reducers, the same calls main.ts makes
// for each message, and the rows through the Deck (ADR-018). What the screen ends up showing goes to
// stdout, with the acknowledgements main.ts would send back (``P.drawn``). No DOM: what is drawn from this state is still checked by replaying frames in the dev harness.

import { byline } from "../../src/agents.ts";
import * as Q from "../../src/ask.ts";
import { detailsText } from "../../src/answer.ts";
import { commandFolded, commandParts, planView, quoteLines, sendCard, stepCommands } from "../../src/cardtext.ts";
import * as D from "../../src/deck.ts";
import { canFlag } from "../../src/heardfix.ts";
import { needsReader } from "../../src/panes.ts";
import * as L from "../../src/live.ts";
import * as P from "../../src/presenter.ts";
import { pillText } from "../../src/timers.ts";
import * as Hold from "../../src/calls.ts";
import * as S from "../../src/stack.ts";
// A3: the stack as main.ts keeps it, whether a call is on (presence.call), and the digest drawn when it ends.
let stk = S.initialStack;
let callOn = false;
let holdWhy: Hold.Why = "call";  // ADR-023: presence.watching holds the same way
let digest: Hold.Digest | null = null;
import { typeWords } from "../../src/typehint.ts";

type Frame = { type: string; data: Record<string, any>; n?: number };

const frames: Frame[] = JSON.parse(await new Response(process.stdin as any).text());
const now = 1_000_000;
let pres = P.initial;
let asked: Q.Ask | null = null;
let deck = D.initialDeck;
// The confirm card's frame, as main.ts keeps it (lastConfirm).
let confirmData: Record<string, any> | null = null;
// Swift's artifacts by id, the newest version of each, as main.ts keeps them (onArtifact): a send card draws its draft.
// Per run, as main.ts's resetRun forgets the last run's (SEND-REOPEN-01: a reopened run's card found nothing).
const artifacts = new Map<string, Record<string, any>>();
const shownIn = (run: unknown, id: unknown) => artifacts.get(`${run}:${id}`);
// The words on the card, as main.ts keeps them, and their saved clip (heardClip: the flag corrects it).
let words = "";
let clip: string | null = null;
// The last answer's frame, as main.ts keeps it (lastResult).
let resultData: Record<string, any> | null = null;
const lost: string[] = [];
const broken = new Set<string>();
// What main.ts tells the backend it drew (``screen``), for the test to hand back to the session.
const acks: ReturnType<typeof P.drawn>[] = [];
// B14: the running timers, as main.ts keeps them.
let timerRows: { id: number; title: string; due_ms: number; set_ms: number }[] = [];

function answer(kind: "result" | "error", d: Record<string, any>, ms: number | null): void {
  const r = P.onAnswer(pres, { kind, runId: d.run_id, threadId: d.thread_id, summary: d.summary, ms }, now);
  pres = r.p;
  // Refused, its row must say how it ended: otherwise the owner never hears the answer.
  if (!r.shown && !pres.rows.some((row) => row.runId === d.run_id)) lost.push(`${kind} ${d.run_id ?? ""}: ${d.summary ?? d.message ?? ""}`);
}

for (const { type, data: d, n } of frames) {
  switch (type) {
    case "state":
      pres = P.onState(pres, d.state, d.run_id ?? null, d.thread_id ?? null).p;
      break;
    case "runs": {
      const onCard = pres.focus ?? pres.card.runId;
      const forward = D.wordsComingForward(pres.rows, onCard, d.focus);
      if (forward !== null) [words, clip] = [forward, null];
      pres = P.onRuns(pres, d.focus, d.rows.map((r: any) => ({
        runId: r.run_id, threadId: r.thread_id, title: r.title, state: r.state, activity: r.activity, app: r.app,
        startedMs: r.started_ms, summary: r.summary, words: r.words, steps: r.steps,
      })), d.waiting);
      deck = D.onRows(deck, pres.focus, pres.rows, now, onCard);
      break;
    }
    case "transcript":
      if (d.final) [words, clip] = [d.text, d.clip ?? null];
      break;
    case "ask":
      asked = Q.onAsk(asked, d as Q.AskData, now);
      break;
    case "artifact":
      if ((shownIn(d.run_id, d.id)?.version ?? 0) < d.version) artifacts.set(`${d.run_id}:${d.id}`, d);
      break;
    case "confirm.request":
      pres = P.onConfirm(pres, d.request_id, d.run_id, now);
      confirmData = d;
      break;
    case "confirm.hold":
      pres = P.onConfirmHold(pres, d.request_id, d.held, now);
      break;
    case "countdown":
      pres = P.onCountdown(pres, d.request_id, d.left_s, d.running, now);
      break;
    case "timers":
      timerRows = d.items;
      break;
    case "presence":
      pres = P.onPresent(pres, d.state === "here");
      callOn = !!d.call || !!d.watching;
      holdWhy = d.call ? "call" : "watching";
      break;
    case "stack":
      stk = S.onStack(stk, [...d.items, ...(d.pins ?? []), ...(d.history ?? [])], now);
      break;
    case "call.end":
      digest = pres.away ? null : Hold.digest(S.stackView(stk, now), d.seconds, d.why ?? "call");
      break;
    case "followup":
      pres = P.onFollowup(pres, d.open, d.seconds, now);
      break;
    case "result":
      if (asked?.runId === d.run_id) asked = null;
      resultData = d;
      answer("result", d, null);
      break;
    case "error":
      if (d.code !== "bad_message") answer("error", d, 1000);
      break;
  }
  for (const v of P.violations(pres)) broken.add(`${v} (after ${type})`);
  const askId = Q.askVisible(asked, P.stageOf(pres), pres.focus) ? asked!.id : "";
  if (P.CARD_FRAMES.has(type)) acks.push(P.drawn(pres, n ?? 0, askId));
}

const led = P.confirmVisible(pres) && confirmData?.request_id === pres.pendingConfirm
  && commandFolded(confirmData.tool, confirmData.purpose);

// Well after the last frame: every request old enough to have its edge.
const settled = D.deckView(deck, pres.rows, Number.MAX_SAFE_INTEGER);

process.stdout.write(JSON.stringify({
  behind: settled.edges.map((e) => e.row.runId),
  behindStates: settled.edges.map((e) => e.row.state),
  // F5: how many identical requests each edge stands for ("×3").
  behindTimes: settled.edges.map((e) => e.times),
  // Item 18: whether each edge offers Watch (longer work only, live.watchable).
  behindWatch: settled.edges.map((e) => L.watchable(e.row.steps)),
  more: settled.edges.reduce((n, e) => n + e.more, 0),
  stage: P.stageOf(pres),
  cardRun: pres.card.runId,
  cardWords: words,
  // The flag on the heard words (heardfix.ts): the clip it corrects, or null where main.ts draws none.
  heardFlag: words && canFlag(clip, P.stageOf(pres)) ? clip : null,
  question: Q.askVisible(asked, P.stageOf(pres), pres.focus) ? asked!.question : null,
  // Decision 6: the worker's text the question shows under it, as the card draws it (every line, marked).
  questionQuote: Q.askVisible(asked, P.stageOf(pres), pres.focus) ? quoteLines(asked!.quote).map((l) => l.text).join("\n") : null,
  // The line under the question (2026-11-17: "Got it…" while a spoken answer is transcribed, then back to waiting).
  questionPill: Q.askVisible(asked, P.stageOf(pres), pres.focus) ? Q.askPill(asked!, false) : null,
  // TYPE-08: what the text box would say Enter does now (typehint.ts), from the question on screen and the stage.
  typingWords: typeWords({ ask: Q.askVisible(asked, P.stageOf(pres), pres.focus) ? asked!.question : null, working: P.stageOf(pres) === "working", confirm: P.confirmVisible(pres) }),
  confirm: P.confirmVisible(pres) ? pres.pendingConfirm : null,
  // The countdown the card draws (T-08): what the backend's clock last said.
  countdown: P.confirmLeftMs(pres, now),
  // B1: what a command card leads with (the agent's words), and whether its command is folded under it.
  confirmLead: led ? confirmData!.purpose : null,
  // The command's first line, always in view under the lead, and what is folded under it ("" for nothing).
  commandHead: led && !confirmData!.step ? commandParts(confirmData!.detail).head : null,
  commandFolded: led && !confirmData!.step ? commandParts(confirmData!.detail).rest : null,
  // B2: the commands a step card approves, all listed in view, none folded; null on any other card.
  confirmStep: led ? stepCommands(confirmData!.tool, confirmData!.purpose, confirmData!.step, confirmData!.detail) : null,
  // Modes §2: the plan card's rows, the button and the hint, as main.ts draws them; null on any other card.
  // ADR-012 Q3 / O-04: Swift's send card as main.ts draws it (cardtext sendCard): To with its marks, the subject,
  // the whole body, and whether it offers Open in Gmail; null on any other card.
  sendCard: P.confirmVisible(pres) && confirmData?.request_id === pres.pendingConfirm
    && shownIn(confirmData.run_id, confirmData.artifact_id)?.kind === "email_draft"
    ? sendCard(confirmData.tool, shownIn(confirmData.run_id, confirmData.artifact_id)!.data) : null,
  confirmPlan: P.confirmVisible(pres) && confirmData?.request_id === pres.pendingConfirm && confirmData.facts?.plan
    ? planView(confirmData.facts.plan) : null,
  // B4: the answer card on screen, as its blocks give it in words (answer.ts detailsText), the kind of block,
  // and whether it opens in full (Read more): what renderResult draws from the same frame.
  answerKind: P.stageOf(pres) === "result" && resultData?.run_id === pres.card.runId ? resultData!.details?.kind ?? null : null,
  answerText: P.stageOf(pres) === "result" && resultData?.run_id === pres.card.runId ? detailsText(resultData!.details) : null,
  answerLong: P.stageOf(pres) === "result" && resultData?.run_id === pres.card.runId ? needsReader(resultData!.summary, resultData!.details) : null,
  // The answer card's footer, as renderResult draws it (FD-13: never the provider's name).
  // A5: the worker's caveat under a Done answer.
  answerCaveat: P.stageOf(pres) === "result" && resultData?.run_id === pres.card.runId ? resultData!.caveat ?? null : null,
  // The answer card's one line (F6/F7: "Stopped “…”").
  answerSummary: P.stageOf(pres) === "result" && resultData?.run_id === pres.card.runId ? resultData!.summary ?? null : null,
  answerBy: P.stageOf(pres) === "result" && resultData?.run_id === pres.card.runId ? byline(resultData!.agent) : null,
  // B14: what the orb's time pill says, against the soonest timer's own clock (the replay has none).
  timerPill: timerRows.length ? pillText(timerRows, timerRows[0].set_ms) : null,
  timerTitles: timerRows.map((t) => t.title),
  // A3: the moon pill (null when no call or nothing waits), its amber OK, whether the stack is drawn, and the digest.
  holdPill: callOn && Hold.held(S.stackView(stk, now)).n ? Hold.pillText(Hold.held(S.stackView(stk, now)), holdWhy) : null,
  holdOk: callOn && Hold.held(S.stackView(stk, now)).ok,
  stackShown: Hold.visible(callOn, S.stackView(stk, now)) !== null,
  digest,
  // What main.ts would ask to bring forward by itself once the card in front fades (P.promotion, F2).
  promoted: P.promotion(P.tick(pres, Number.MAX_SAFE_INTEGER).p),
  lost,
  broken: [...broken],
  acks,
}));
