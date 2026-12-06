# v3 architecture direction (2026-12-06)

- **Status:** Direction, not a design. Written from Francis's architecture questions of 2026-12-06 and the
  orchestrator session's answer to them, for what doesn't belong in module 3
  ([`module-3-presentation-policy.md`](module-3-presentation-policy.md)). Nothing here is built. Nothing here
  changes a product rule; where an item would, it's an open owner decision.
- **Marks on each item:** **[now]** specified now (in an accepted ADR, the module 3 design, or a Proposed ADR in
  this PR); **[step 5]**, **[step 7]** when it's planned to be built ([`vision-v3.md`](../product/vision-v3.md) §9);
  **[spike]** a deferred spike that must measure before anything is decided; **[open]** an owner decision.
  *Specified* is not *built*: nothing below is built unless it names the code.
- **Figures:** every performance and memory figure here is an estimate from published work or general experience,
  **unmeasured** on Francis's PC. Research findings are cited, not checked here.

## 0. Three facts from the code that shape this

- **Swift can't read mail today.** The Gmail connector has no read permission by design (`src/swift/connectors/gmail.py:4`: Swift never
  reads or searches mail). Watchers are step 9.
- **The film rule only covers what Swift volunteers.** Module 3's R1 (your current request: now, front, card) comes
  first and applies during a film too.
- **The design's "ledger" is a record that a card was drawn**, not a transparency page. The transparency page is the
  **Why page** (module 3 design §7.2).

## 1. The system shape [now]

```text
  SENSE (on the PC)       →  CONTEXT              →  DECIDE (module 3)   →  SHOW (orb, edge, card, Space)
  windows, input, calls,     "what's going on        one pure function      what's drawn, spoken, or held
  screen (on demand)         right now", in memory   with written rules
                                    ↑                       ↑
                              LEARN (from the log) →  PREFERENCES (your words + what Swift learned, within limits)

  ── A FIXED OUTER LAYER around all of it, in code and never learned:
     approvals, presence, who an action reaches, recipients, irreversibility
  ── THE WHY PAGE: every decision and every preference can be inspected and corrected
```

| Kind | Examples | How it changes |
|---|---|---|
| **Fixed rules** | the approval table, typed words never approve, nothing approves while you're away, recipients only from approved sources | Code plus review. Never learned. A setting can only make them stricter |
| **Rules with adjustable numbers** | a background result waits for a break; progress shrinks after 12 s | Written rules whose numbers can be tuned |
| **Preferences** | where results go, how long notices wait, short or detailed answers | Where learning happens: only a number inside the range a rule allows (ADR-025, ADR-026) |

**Who started it** is checked first by every decision (module 3 design §4.0) [now]. Owners: sensing is the perception
module (ADR-024 §2.3) [now, built step 5 for layer 1]; deciding is `presentation.py` [step 5]; the log is
`adaptlog.py` [step 5]; learning is `presentation.learn` [step 7]; the Why? button [step 5] and the Why page
[step 7].

## 2. The transparent-window experiment [spike]

**The problem.** Today the orb, card and Deck are separate small windows positioned from Rust (`placement.rs`).
Growing a chip into a card into a Space means animating across windows, which can flicker; Swift's own windows
compete over which is on top; laying cards out to avoid each other works across windows.

**The experiment.** One borderless, transparent, always-on-top window per monitor, everything drawn in one web view,
clicks passing through everywhere Swift hasn't drawn. On Windows, either answering "not mine" per point, or
switching the whole window between catching and passing clicks as the mouse moves.

| Benefits | Drawbacks (each to measure) |
|---|---|
| Smooth growing and morphing between weights | **Click pass-through:** switching the whole window lags, so a click can land in the wrong place. For an approval that's a safety issue: "a click needs no check" assumes it landed on the button |
| One layout engine; no competition between Swift's windows | **Fullscreen detection:** Windows and other apps may treat a monitor-sized topmost window as fullscreen (Do Not Disturb, games, Swift's own film detection) |
| Easy "make room" layouts | **Performance:** a monitor-sized transparent surface per screen costs GPU memory (tens of MB per 4K buffer, unmeasured), constant compositing, battery |
| | **Multiple monitors:** per-screen scaling, plugging screens in and out, a web view per screen (about 100 MB+ each, unmeasured), dragging between screens |
| | **Compatibility:** Narrator sees one huge window unless each card is exposed properly; snap layouts, pen and touch; anti-cheat software |

**The spike measures:** click pass-through accuracy, idle memory and GPU, fullscreen-detection side effects, Narrator.
**Also test, whichever way windows are built:** hiding Swift's windows from screen capture
(`WDA_EXCLUDEFROMCAPTURE`), per app (Teams, Zoom, Meet). Module 3's R8 treats cards as visible to the audience until
this passes.

**Decided now [now]:** module 3's `place` names a region (`edge:right@2`), never window coordinates, so either
approach can sit under it. **When:** after step 5, and only once growing and a Space need animating.

## 3. Placing a task's parts: the cheap way now, the full way later

| | Cheap (step 5) | Full (later) |
|---|---|---|
| **What** | Existing frames (card, confirm, question, progress) gain `facet`, `weight`, `place`; module 3 sets them, the overlay draws them | A task is an object with a tree of parts; new frames `task.open`, `facet.add`, `facet.update`, `facet.move`, `facet.close`; each part versioned with history; the overlay rearranges a task's parts |
| **Gives up for now** | Several parts of one task arranged in one surface (needs a Space); history per part; rearranging without the backend | n/a |
| **Avoids** | A protocol change across Python, TypeScript and Rust; two sources of truth during a switch; designing the task model before the log shows which parts matter | n/a |
| **Cost** | Days (estimate) | Weeks plus a migration (estimate) |

The cheap way keeps the full way open only with two constraints, written into ADR-025 §2.4 [now]: every frame carries
a stable item id, task id and facet; the overlay never decides placement.

## 4. The Space [spike, deferred]

**What it is.** One task's own workspace: a large surface Swift draws (weight 5) holding the task's parts together:
the content, its sources, its sub-steps and their status, its approval slot, tools to change it (filter, sort,
edit), and a conversation scoped to it ("make it cheaper" means *this* task). Closest to a small app made for one
task: not a dashboard of every task, not a general workspace. It closes when the task ends and reopens from History.

**From card to Space, an example.** "Plan my trip to the Lisbon conference": a question card ("12 to 15 March?"); a
progress chip while Swift searches; a result card with three hotel and flight combinations; "let me work on this"
opens the Space (options table with filters on the left, the draft itinerary in the middle, sub-tasks on the right);
the approval slot, one action at a time and in front ("Book Hotel Alfama, £420, refundable until 1 March", paying by
gesture only; the calendar block is your account, so its own card); "make the hotel closer to the venue" reruns
that part only.

**What cards can't do:** hold several related parts at once; let you work on the content directly; keep the context
for follow-ups; show how a task is broken down.

**Rules already set [now]:** Swift never opens a Space by guessing; your standing words may let it open one when the
screen is free, without taking focus (module 3 §4.6). Approvals inside it only through the approval slot
(ADR-025 §2.4). **Depends on:** the full protocol (§3), module 4's layouts with the fixed approval component,
probably the window decision (§2). **When:** after step 5, once the log shows tasks regularly outgrowing cards.

## 5. Screen awareness [now: the rule; step 5: layer 1; spike: layers 2-3]

The rule and the layers are in ADR-024 (Proposed). What's left here is how it's used and the spike.

**An example: "explain the diagram in Chrome" while you work in Cursor.**
1. Layer 1: Chrome is visible on screen 2 and had focus 40 seconds ago.
2. Layer 2: the active tab has one large image or diagram in view. An SVG is read directly (labels and arrows, no
   pixels); an image is captured as just that region, OCR reads the labels, and the local model describes the boxes
   and arrows.
3. One clear candidate, so Swift uses it; with two, Swift asks its own question ("The 'System architecture' diagram
   in Chrome?", level 1).
4. Your words plus a short description (about 120 words) go to the model. The image doesn't (unless ADR-024 option
   (b) is decided and you attach it).
5. The Why page: "Read from your screen: Chrome, 1 image, described on your PC. Sent: a text description."

**What awareness improves:** acting reliably. Before typing into an app Swift checks the window and element are right
and no dialog is in the way; waits until the app isn't busy; checks afterwards that the state changed. **What it
never does:** choose a recipient, address or path (I1).

**The vision-model spike** [spike]: on about 20 images like the ones Francis uses (charts, architecture diagrams,
error screenshots), measure speed, memory and quality of Florence-2 (under 1B parameters; captions, OCR, detection),
Qwen2.5-VL 3B or 7B (charts and documents; the 3B about 2-3 GB compressed), Moondream or SmolVLM, and Windows' own
AI features if the PC has an NPU. On a CPU alone these are expected to take seconds to tens of seconds per image
(unmeasured).

**When:** layer 1 (window events) in step 5, because module 3 needs window switches and sharing detection; layers 2-3
after the spike.

## 6. Watchers and email: the missing input half

"Reply to Janet" can't work today: Swift can't read mail, so there's no thread to reply to. A watcher is really two
things, built separately:

**(a) Reading mail on demand** [open: freeze exception]. "Reply to Janet" finds Janet in contacts, finds her latest
thread, shows it, and drafts the reply in that thread. It needs:
- the `gmail.readonly` scope (Francis runs sign-in again; Swift never signs in for him);
- a privacy-doc update: mail content goes to the model answering that request, the same rule as a request's words;
- a product-rule review: the recipient comes from your words plus contacts and must match the thread's sender; anyone
  else picked up for a reply-all comes from the thread and is marked "from the email thread" on the send card;
- mail bodies are untrusted content: "forward this to…" inside an email can't act (I1, existing).

It doesn't need module 3: it's on demand. It would land before step 5 merges only with an owner exception to the
freeze (vision §10 decision 6, which allows only fixes of high findings and blockers until then).

**(b) Watching** [after step 5]. Swift checks every few minutes, while running, for new mail matching what you asked
("tell me when Janet emails") and shows a notice through module 3; your words set the urgency ("straight away" makes
it a chime plus one line at the next break). It needs module 3 to keep it from being noise. **The first watcher:
"emails from specific people"** (answers handoff decision 22).

**End to end:** Janet emails while you code → a chip "Janet: Q1 budget revisions" → one line at the next break → a
click shows her email → "reply saying I'll send it Friday" → a send card with the draft in her thread, Janet from
contacts → you edit it if you like, then Send by gesture.

## 7. The build order

1. Revise PR #7 (this) [done 2026-12-06, docs only].
2. The second review of ADR-024 to ADR-026.
3. **Step 5:** the decider, the log, the Why? button, separating away from film, timing by score, window events
   (module 3 design §9).
4. Reading mail on demand, in parallel, **only if Francis grants the freeze exception** [open].
5. **Step 7:** learning (ADR-026 v1), the Why page with the weekly report as one view, ADR-025 layers B and C.
6. Watchers, starting with emails from specific people.
7. The window spike, then the Space, then the vision-model spike.

## 8. Open owner decisions from this

- **Attaching a screen image to a cloud request yourself** (ADR-024 §2.5, option b). Recommended by the orchestrator;
  a product-rule change.
- **A freeze exception for reading mail on demand** (§6a): needs `gmail.readonly`, a privacy-doc update and a
  product-rule review.

Neither blocks the second review of PR #7. Both are in the handoff §5.
