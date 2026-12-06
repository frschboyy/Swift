# Module 3: the presentation policy (design, 2026-12-05, revised 2026-12-06)

- **Status:** Proposed. Roadmap step 4 of [`vision-v3.md`](../product/vision-v3.md) §9: the one new design document
  allowed under the freeze. Nothing here is built. The ADRs it needs are
  [ADR-024](../decisions/ADR-024-raw-sensing-stays-on-the-pc.md) (raw sensing stays on the PC; perception),
  [ADR-025](../decisions/ADR-025-adaptation-decisions.md) (what adapting may change, in four layers) and
  [ADR-026](../decisions/ADR-026-learning-presentation-from-overrides.md) (learning presentation from overrides), all
  Proposed and waiting for a second reviewer.
- **Revised 2026-12-06** after Francis's architecture questions (answered by the orchestrator session; his changes to
  D1-D11 are in §10): "who started it" is checked first; every decision carries its rule and the factors that drove
  it; rule R1b and the sharing rule; `place` is a region; timing is a score inside hard maximum waits; the Why?
  button in step 5 and the Why page in step 7. What doesn't belong in module 3 (the system shape, the window
  experiment, the Space, screen awareness, watchers and mail, the build order) is in
  [`v3-architecture-direction.md`](v3-architecture-direction.md).
- **Builds on:** the interaction layer ([`interaction-layer.md`](../explorations/interaction-layer.md); its private
  page couldn't be read from this session, so this works from the md), ADR-018 (the Deck), ADR-023 (cards that make
  room, Proposed), Halo's attention policy ([`DIRECTION.md`](halo-system/DIRECTION.md) §6.7), and
  [`action-authority.md`](../product/action-authority.md).
- **Marks:** **[S]** specified (in `CLAUDE.md`, an accepted ADR or vision §10), **[P]** proposed here,
  **[U]** unknown (needs a measurement or the owner). Research findings cited here are from published work, not
  checked on Francis's PC, and every timing, performance or memory figure is **unmeasured** unless it names a test.
  The owner's questions are in §10.

## 0. In one paragraph

Today six places in the code each decide part of "what to show, when and how": `TAKES_FRONT`, due-card timing,
the speech gates, the holds for away, calls and films, the working card's shrink, and the anchor. Module 3 replaces
them with **one pure function** that takes an *item* (a facet of a task, with Swift's own urgency) and a *context
snapshot*, and returns a *decision*: mode, weight, timing and place (a region, never coordinates), with the rule id
and the factors that drove it, so "Why?" can answer and a what-if can rerun it. The first thing it checks is **who
started it**: something you started (your request, your "show me", your click) wins over the situation you're in
and stops only at the fixed rules (presence, a shared screen, approvals); something Swift started has to earn the
interruption. It also gives `intake.approves` its one answer to **"was this shown to you, and were you here?"** in
place of the `in_front=` boolean each door computes its own way. Its first rules are plain and written down
(nothing / ask / act, plus when; back off after "no", in code), never the agent's judgement. When something Swift
started waits, a hand-set score (value of now minus value of later, against the cost of interrupting) decides when
it comes, inside hard maximum waits. Every decision and your reaction to it go to a content-free **adaptation log**
(module 6), which feeds the Why? button (step 5), the Why page (step 7) and, later, learning. ADR-025 lets module 3
change presentation without asking, inside hard limits that protect approvals.

## 1. What it replaces (today's code)

| Today | Where | What it decides | In step 5 |
|---|---|---|---|
| `TAKES_FRONT = {"result", "error"}` and `must_see` | `session.py:383`, `:1011-1015`, `_take_front` `:1102` | A request behind comes to the front when it ends | Moves into the policy (rule R4); constant and `must_see` deleted |
| `FOCUS_ONLY` | `session.py:377` | Which frames only the request in front sends | Stays: it's routing of frames, not a presentation choice |
| Due timing | `notify_due` `:3688`, `_due_blocked` `:3705`, `_kick_due` `:3717` | A due card waits until nothing is in front; speaks unless away | Moves (R3); `_due_blocked` deleted, `_kick_due` becomes "on break" |
| Speech gates | `_read_card` `:3614`, `_speak_reply` `:3637`, `_greet` `:3650`, `notify_due` `:3700` | `speech_replies`, `_away`, `read_confirms`, spoken source, each checked again in each place | One mode decision (§4.3); the four copies deleted |
| Holds (away, call, film) | `hold_cards` `:4302`, `calls.hold_new` / `open_held` (`calls.py:52`, `:68`), `lifecycle.py:113-180` | Hide confirm cards and stop their countdowns; sets `_away` **for every reason** | The hold becomes a context fact; `_away` means away only (§5, fixes ADR-023 §2.8) |
| Working card shrink | overlay `main.ts:2685-2688` (`Panes.workingQuiet`, `WORKING_QUIET_MS` 12 s in `panes.ts:105`), `shrinkWorking` `:1329` | Progress drops from card to one line | The weight comes from the policy in the frame; the overlay keeps the pointer override (R6) |
| The anchor | `placement.rs:24-37` | Which of six corners | Stays as your saved preference. The policy outputs a region; `placement.rs` keeps the pixels (§2.2, §2.4) |
| "On screen and in front" | `onscreen.card` (`onscreen.py:29`), `Session._on_screen` `:3387`, `_fix_refused` `:3884`, `refused.card` (`refused.py:32`), `restated.py:52` | Five doors each compute `in_front` | One `presentation.seen(...)` (§5); `onscreen.py` deleted |

`Drawn` (`drawn.py`, the overlay's `screen` acknowledgement) and `Attention` (`attention.py`, countdowns) stay: module 3
reads `Drawn` as its evidence and tells `Attention` when to hold. `intake.approves` stays the one decider.

## 2. The interface [P]

### 2.1 In

```text
Item      origin: owner_started | asked_to_see | proactive  (checked first, §4.0)
          id (stable for the item's life), task (run id), facet,
          urgency, level (approvals only: 1-3, from the gateway or Swift's question; never from the worker),
          created_at, expires_at (None for approvals: they never expire by waiting, ADR-017)
Context   present: locked, away, paused                     (presence.py, intake.present)
          workspace: free | working | immersive | sharing   (workspace.py, calls.py; ADR-023 §2.2)
          call, presenting, unshared screens                (calls.py; sharing detection [U], §4.1 R8)
          owner_talking (listening/transcribing), swift_speaking
          front: the item drawn in front, if any            (Drawn.front / seen / ask)
          interruption signals: typing bursts, app type in front, last window switch, time since Swift
                  last interrupted, scrolling without typing   (§4.2; window switches from perception, step 5)
          quiet_until, pins and stated or learned preferences, back-off counters
          speech_replies, read_confirms                     (your settings)
```

`origin` is `owner_started` for the request you're talking to or one you started that ran behind, and
`asked_to_see` when you clicked the item, the orb or its notice, or said "show me that" (rule R1b).

### 2.2 Out

```text
Decision  mode:   none | sound | voice | card | voice+card
          weight: 0 silent, 1 signal (orb badge, edge chip), 2 glimpse (one line),
                  3 card, 4 pinned, 5 Space   (interaction layer §3)
          timing: now | break (max_wait_s) | digest | silent
          place:  a region: front | edge:<side>@<screen> | launcher | orb   (never window coordinates)
          rule:   id ("R4") and reason code ("owner_working")
          factors: the context facts that decided it (["working", "front_free"]) and, for timing, each
                  signal's contribution to the score
          adjusted_by: the preference that changed it, if any ("pref:results-screen2"), and where it came
                  from (stated | learned)
```

**Example** (a comparison you asked for finishes while you're typing in another app):

```text
mode=card  weight=1 (edge chip)  timing=break(max 120s)  place=edge:right@2
rule=R4  adjusted_by=pref:results-screen2 (learned)  factors=[working, front_free]
```

`decide` is pure, so the Why page's what-if is a rerun with one input changed ("without the screen-2 preference
this would have gone to the right edge of screen 1"). `place` names a region so that either window approach (the
pane windows today, or one transparent window per monitor if that experiment passes,
[`v3-architecture-direction.md`](v3-architecture-direction.md) §2) can sit under it.

### 2.2a The order every decision follows [P]

1. **Who started it** (§4.0).
2. **The fixed rules:** presence (R0), a shared screen (R8), approvals and questions (R2, §5).
3. **The first matching rule** (§4.1), which sets the options: which weights, which places, the maximum wait.
4. **Preferences** (your stated words, then learned ones, ADR-026): may choose *within* the rule's options only;
   never promote an item to the front, never touch approvals.
5. **The limits** (§6.2): can only make protected things more visible or sooner.
6. **Stability** (§4.5).

### 2.2b Constraints that keep the full protocol open [P, ADR-025]

- **Every frame carries a stable item id, the task id and the facet.** With these the later task protocol
  (`task.open`, `facet.add/update/move/close`, [`v3-architecture-direction.md`](v3-architecture-direction.md) §3) is
  an extension of today's frames, not a replacement.
- **The overlay never decides placement.** It draws what the decision says. Your direct moves, shrinks and pins are
  carried out by the overlay and reported back as reactions; it never places anything on its own judgement. Two
  owners of placement is the path that would block the upgrade.

### 2.3 Who calls it

- `session` at each point that decides today (§1 table): a frame that may change the front, a due item, a hold
  change, before speaking. It calls `decide(item, context)` and acts on the decision. Nothing else decides.
- The overlay never decides placement (§2.2b; ADR-023 §2.3 already said so for anything that can take a yes). It
  carries out your direct moves, shrinks and pins and reports them as reactions. Today's own overlay decision, the
  12 s progress shrink, moves into the policy in slice 6.
- The gateway and the workers don't call it. They describe; Swift decides how to present.

### 2.4 Where it lives, what it owns

- `src/swift/presentation.py`: the item and context types, `decide`, `seen` (§5), the limits check (§6.2) and the
  back-off counters. Pure, no I/O, so it's testable without a session. One file until it passes ~400 lines.
- `src/swift/adaptlog.py`: the adaptation log (§7); in step 7, the queries behind the Why page and its weekly view.
- **Owns:** facet, urgency, mode, weight, timing, the region, back-off, "shown", the interruption score. Added to
  [`ownership.md`](../architecture/ownership.md) when built.
- **Doesn't own:** approval (`intake.approves`), presence (`intake.present`), what the overlay drew (`Drawn`),
  countdowns (`Attention`, `answer_window`), pixels (`placement.rs`), the anchor you saved (`prefs.rs`), sensing
  the desktop (the perception owner, ADR-024: module 3 reads its snapshot, never Windows directly).

## 3. Facets and urgency

| Facet | Today | Urgency Swift gives it [P] |
|---|---|---|
| **question** | Swift's question (`ask`), the correction offer | now (it belongs to a request you're in) |
| **approval** | `confirm.request` (level 1-3), Swift's yes/no question | now; never deferred by adaptation (ADR-025) |
| **progress** | `state`, `step`, the live view | ambient |
| **result** | `result` of a request you started | now if it's in front; relevant if it ran behind |
| **error** | `error` | like result |
| **due** | a timer, alarm or reminder you set | urgent: you asked for this moment |
| **notice** | sign-in needed, offline, "you stopped it in time", the restart note, the weekly report | general |
| **offer** | something Swift volunteers (none today besides the correction offer; watchers later) | general, and backs off |

Urgency is decided by Swift from the facet and origin, never by the agent's text [S: vision §3a, the LLM timing row].
The interaction layer's other facets (decision, workspace, acting in an app) map onto approval, result at weight 4-5,
and progress; they need no new type in step 5.

## 4. The first plain rules [P]

First match wins, in the order of §2.2a; the limits (§6.2) are checked after and can only raise weight or bring
timing forward. Why first-match: every decision gets one rule id you can read, and changing one rule can't silently
change another. Its weakness, that it can't weigh "how bad is interrupting right now", is handled by the timing
score inside R4 and R5 (§4.2), not by replacing the rules.

### 4.0 Who started it (checked first)

- **Something you started** (`owner_started`, `asked_to_see`) wins over the situation you're in: a film, quiet
  mode, a call, back-off. It stops only at the fixed rules: presence (R0), a shared screen (R8), and the approval
  rules (§5).
- **Something Swift started** (`proactive`: a result that ran behind and you've moved on from, a notice, an offer,
  later a watcher) has to earn the interruption: the workspace, quiet, back-off and the timing score all apply.
- Standing words of yours that only raise visibility ("during films, show my results normally") are stated
  preferences and apply. Nothing you say can make Swift approve without looking: that's the fixed layer.

### 4.1 Nothing / ask / act, and when

| Rule | When | Decision |
|---|---|---|
| R0 | You aren't present (locked, away) | Hold everything that can take a yes (its countdown stops, `Attention.set_held`); due: sound only if present-idle, otherwise wait for your return; no voice. *Today's behaviour, kept [S: ADR-014]* |
| R8 | You're presenting (sharing a screen) and the item would come in front | Checked before R1. If you have a screen that isn't shared, it goes there at its normal weight. Otherwise a tiny "Ready, show?" chip, and the card shows only after one gesture of yours. Until the capture-exclusion spike passes per app (Teams, Zoom, Meet; [`v3-architecture-direction.md`](v3-architecture-direction.md) §2), Swift treats its cards as visible to the audience [P; closes a gap: R1 alone would put your result on the shared screen] |
| R1 | The item belongs to the request you're talking to or just started | now, front, card (+ voice by §4.3). Applies during a film or a call too: your own answer comes in front, voice off |
| R1b | You asked to see it: a click on the item, its notice or the orb, or "show me that" | now, front, card, whatever the workspace (a film included). R8 still applies while presenting [P, new 2026-12-06] |
| R2 | approval or question, of the request in front | now, front. Behind another card: waits in line (O-07), never shown as a notice with Approve [S: ADR-023 §2.4] |
| R3 | due | now: chime; card at the front if the front is free, else in the stack (today's `_kick_due`). Immersive: a one-line notice in the top corner. Sharing (presenting): held. [S: ADR-023 §5] |
| R4 | result or error of a request that ran behind | workspace free and nothing in front: front (today's `TAKES_FRONT`). You're working, talking or in front of another card: edge chip "Ready" (weight 1), timing by score (§4.2), max wait 2 min, then it stays on the edge. Never pulled over a film (R1b brings it if you ask) |
| R5 | notice or offer | timing by score (§4.2), max wait 30 min, place edge or orb badge; never voice; after its wait it goes to the missed list (History), never the bin. Every notice has a dismiss (×, Escape, "not now") |
| R6 | progress | weight 3 while news arrives, 2 (one line) after 12 s with none; pointer on it opens it [S: ADR-017's 12 s] |
| R7 | You said "pause" / "quiet" | proactive items (R4 behind, R5) wait until it ends (default 1 h); your own requests' answers, approvals and due items still come |

### 4.2 Waiting for a good moment: a score inside hard limits

Waiting is the default for anything Swift started that isn't urgent [S: vision §9 step 5]. Revised 2026-12-06
(D5): a fixed list of breaks is a crude model. Twenty minutes reading docs gives no break at all; unlocking after
lunch and answering a card mid-coding count the same; a window switch, a natural boundary, isn't sensed. So R4 and
R5 deliver when a **score** says so [P]:

```text
deliver now if   value(now) − value(later)  >  cost of interrupting(context)
```

- **Cost of interrupting**, from signals on the PC (no content): typing in bursts vs pausing; the *type* of app in
  front and its state (editor typing, a build running in a terminal, a meeting, fullscreen); a recent window switch,
  which **lowers** the cost; time since Swift last interrupted you (and how many notices in the last 10 min);
  scrolling without typing, which suggests reading.
- **Cost of delay**, from the item: its urgency, any deadline, and staleness (a result loses value once you've moved
  on to something else).
- **Breaks become boosts** to the score, not the only trigger: a run finishes or you answer a card; you unlock or
  come back; a call or a film ends; you stop talking to Swift; a window switch. Never a long idle as a reason to
  volunteer: idle often means thinking (Pu et al. 2025, research claim, not checked here).
- **Hand-set weights first** [P, values unmeasured], so the score stays explainable ("high cost: typing in an editor,
  and two notices in the last 10 minutes"). After a few hundred deliveries with your reactions (roughly 2-3 months of
  normal use, an estimate), the weights are fitted to how you actually reacted (opened soon, dismissed, ignored),
  starting from the hand-set ones (step 8, ADR-026 v3). The Why page shows each signal's contribution.
- **The maximum waits stay as hard limits** from the item's urgency (urgent: none; relevant: 2 min; general: 30 min)
  [P, D5, numbers unmeasured], after which it's delivered at its own weight or goes to the missed list. The fixed
  rules (§2.2a step 2) still come first, and the "never waits" list stays an invariant: answers to what you asked,
  approvals, questions, timers.
- **Window-switch sensing comes in step 5** (slice 5): Windows sends a foreground-change event, so no polling. It
  goes through the perception owner (ADR-024 layer 1), never a direct hook in `presentation.py`.

The research behind this, all published work and not measured on this PC: delivering at task breakpoints reduces
frustration and recovery time, coarse breakpoints best (Iqbal and Bailey); simple signals (keyboard and mouse
activity, speech, app) predict interruptibility, and a predictor on them beat human observers (Fogarty and Hudson);
interrupt when the value of telling now exceeds its cost (Horvitz).

The built-in comparison (vision §9 step 5) varies only, for general items, *whether* there's a maximum wait and how
long the item lives, with content and mode unchanged; the log records which arm each item was in.

### 4.3 Mode

- **Voice is off** while you aren't present, on a call or presenting, in a film (Immersive), while you're talking,
  while Swift is already speaking, or when `speech_replies` says so. *Today these checks are copied in four
  places (§1); they become one.*
- Otherwise today's rule stands: voice for a request you spoke, card for one you typed (`speech_replies: auto`).
  Choosing voice vs card from *what you're doing* (Wickens) needs module 1's activity; not in step 5.
- **A level-3 card's details are never read aloud by default or by any setting** (ADR-025 limit 2, §6.2), even with
  `read_confirms` on. Swift says "An email is ready to send. It's on screen." **The one exception** [P, D3 as revised
  2026-12-06]: you say "read it to me" with the hotkey held (a gesture, so it's you and you're there) while that card
  is shown; Swift reads its details **once**. Who else is in the room is your call, not Swift's guess.

### 4.4 Back-off after "no", in code

- Reactions to anything Swift volunteered or brought forward (R4 behind, R5): *ignored* (faded at its timeout),
  *not now*, *dismissed / no*, *moved*, *pinned*, *why?* [S: vision §3, "How you tell Swift it got it wrong"].
- *Dismissed / no:* that kind (facet + source) goes to digest-only in that workspace context for 30 min, doubling
  each time, up to 4 h [P]. *Ignored:* not offered again until the context changes, and the next offer of that kind
  waits for a bigger break. *Not now:* held to the next break, or the time you pick; no follow-up prompt.
- **Never backs off:** approvals, questions, the answer to a request you started, due items you set. Backing off
  those would hide something you asked for or must decide (ADR-025 limit 1).
- The counters live in `presentation.py` and are written to the adaptation log; never in a prompt [S: vision §3a,
  "Refusals must be enforced in code"].

### 4.5 Stability

- The card in front never moves or changes weight because of something else [S: ADR-018, ADR-023].
- A decision for a visible item changes only on your action or when its task changes state.
- Pinned freezes it [S: vision §3, bounded adaptation 3].

### 4.6 Growing one step at a time [P]

| Weight | What you see |
|---|---|
| 0 | Silent: only in History |
| 1 | Signal: an orb badge or a small edge chip |
| 2 | Glimpse: one line |
| 3 | Card |
| 4 | Pinned: stays while you work |
| 5 | Space: its own large workspace ([`v3-architecture-direction.md`](v3-architecture-direction.md) §4) |

- **Swift grows an item by itself at most one step, at a break**, and never twice in a row unasked (a chip becomes
  one line; with no reaction it stays a line).
- **You can jump any distance**: a click opens the card; "keep this up while I work" pins it; "let me work with this"
  opens a Space.
- **Swift never opens a Space by guessing** (D2.3, revised 2026-12-06): it takes your screen and can take keyboard
  focus, so your next keystrokes could land in Swift. At weight 3 it may *offer* one ("Open in a Space?"). Your
  standing words ("always open comparisons big") may let Swift open one by itself, **only when the screen is free
  and without taking keyboard focus**. That's adapting to you without guessing at you.
- Swift pins only what you asked to keep running (interaction layer decision 4).

## 5. "Shown to you, and you were here?" [P]

### 5.1 The answer

`presentation.seen(target, *, source, said_at) -> Seen`, where `Seen` is a frozen record that only this function
makes, holding `shown: bool`, `present: bool` and a `reason`. `intake.approves` takes `seen: Seen` in place of
`in_front: bool` and `present: bool`:

```text
approves(source, *, named, level, seen, paying=False) -> Verdict
```

- **present** = `intake.present(source, locked=..., away=...)`, unchanged in substance (`intake` keeps owning the
  presence decision), but `away` is **real absence only** (locked, asleep, idle away). Today `hold_cards` sets
  `_away` for a call or a film too (`session.py:4303`), so "not present" is what refuses a held card during a film:
  the right refusal for the wrong reason, and it drops what you said (ADR-023 §2.8 asks for exactly this split).
- **shown** is true only when all of these hold:
  1. `target` is the open approval or question (`_open_confirm()` / the pending question);
  2. it isn't held (read from the hold itself, for any reason: away, call, film);
  3. it sits on a surface that can take a yes: today the card in front; later the Space in front (decision 5, §8);
  4. the overlay said it drew it in front (`Drawn.seen` for a card, `Drawn.ask` for a question), when the
     overlay reports what it draws (`Attention.require_seen`);
  5. the words began after it came into view (`said_at >= Drawn.seen_at`).

  A **click** skips 4 and 5 (it was on the thing) but not 1-3: a click on a held card or one set aside still
  approves nothing, and the card comes to the front (today's `refused.py` behaviour, kept).
- `Verdict.reason` gains `not_shown`, replacing `not_in_front`; `not_present` stays.

This is the same rule as today [S: `CLAUDE.md`, "on screen and in front"], computed once. It moves the code toward
the rules, never away. Where it's stricter: a door that today passes `offered == on_card` (`_fix_refused`) gets the
drawn and held checks too.

### 5.2 The tests that fail first (layer 1 and 2: failing test first, a second reviewer)

1. `tests/unit/test_intake.py`: `inspect.signature(intake.approves)` has `seen` and no `in_front` / `present`.
   Fails today.
2. New `tests/unit/test_presentation_seen.py`:
   - a confirm card held because of a film (`hold_cards(True, "watching")`): `seen(...)` gives
     `shown=False, present=True, reason="not_shown"`. Fails today: the hold sets `_away`, so the refusal is
     `not_present`.
   - a yes said before the card came into view: `shown=False`. A click on the open, unheld card: `shown=True`
     without a drawn ack.
3. `tests/unit/test_one_decider.py`: a source scan that every `intake.approves(` call passes `seen=` built by
   `presentation.seen(` (no door builds its own). Fails today: five doors pass `in_front=` (§1 table).

Each test must fail again with its guard removed (`reliability.md` §3).

## 6. Adaptation decisions (ADR-025)

### 6.1 The class [S: vision §10 4b; wording P]

An **adaptation decision** is any choice module 3 makes on its own about the mode, weight, timing or place of an
item: a card smaller, a sound instead of speech, waiting for a break, an edge instead of the front. It never
changes *what* an item says or *what* an action does. It needs no approval (it's reversible and touches only your
screen) and is always logged. Holds for your absence, calls and presenting are rules you set or accepted
(ADR-014, ADR-023), not adaptations, and they freeze countdowns, so nothing expires while held.

Revised 2026-12-06: ADR-025 now covers four layers of adapting, of which module 3 owns only the first [P]:

| Layer | Examples | How it applies |
|---|---|---|
| **A. How things are shown** (module 3) | place, size, density, timing, voice or card | Automatically, inside the limits below; announced the first time with Undo; on the Why page |
| **B. How Swift talks** | short vs detailed, plain vs technical, how often it volunteers | After one yes ("Keep answers short from now on?"); then standing |
| **C. How Swift does a task** | preferred tool, usual folder, step order, templates | As a default shown on the card or plan, marked "learned"; confirm once to make it standing |
| **D. What and who** | goal, recipients, amounts, permissions, levels, reach | Never learned |

B and C change what the model is told, so they go through the existing door ("memory only from your words or an
approved card"); A lives in a display store the model never sees. Details: ADR-025 §2.

### 6.2 Hard limits (vision §10 4b, verbatim) and their checks

| Limit | Check in `presentation.limits(decision, item)` |
|---|---|
| 1. **Never hide, shrink away or delay an approval past its expiry** | An approval's decision is always timing `now`, weight ≥ 3, place `front` or (waiting in line or held) a launcher row with the amber badge. Back-off never applies to it |
| 2. **Never speak a level-3 action's details where others may hear** | Mode for a level-3 approval never includes `voice` with its details, by default or by any setting: Swift can't know who is in the room. The one exception is your own "read it to me" with the hotkey held while the card is shown, read once (§4.3) [P, D3] |
| 3. **Never add steps for keyboard or Narrator users** | An approval's place is always one the card hotkey (A7, Ctrl+Alt+Enter) reaches with Tab and Enter, and no decision moves it somewhere the keyboard path can't reach |

Proposed additions, from vision §3 "bounded adaptation", not in §10 [P, D4]: a pin freezes a decision; every
decision has a rule id and its factors ("Why?"); a global "stop adapting" returns to the plain defaults of §4.

`limits` runs last on every decision and can only raise. A test per limit fails with its guard removed.

Also recorded in ADR-025 as constraints [P]: every frame carries a stable item id, task id and facet; the overlay
never decides placement (§2.2b); and **the approval button is one fixed, trusted component** that screens the agent
generates (module 4) can never draw. Where approvals may appear later (the approval slot) is recorded there as the
target, not built.

## 7. The adaptation log, Why?, the Why page and the weekly report (module 6) [P]

### 7.1 The log

`%LOCALAPPDATA%\Swift\adaptation.jsonl`, local only, one line per decision and one per reaction, same retention as
the interaction log. **Allow-listed fields only** (as `runlog.SUMMARY_FIELDS` does; a test checks the list):

```text
decision: at, item (opaque id), task (run id), facet, urgency, origin, level, workspace, call, present,
          owner_talking, mode, weight, timing, max_wait_s, place (region), rule, reason, factors,
          adjusted_by (preference id, stated | learned), score and per-signal contributions, arm (the comparison)
reaction: at, item, reaction (opened | answered | dismissed | not_now | ignored | moved | pinned | expanded |
          shrank | why | stopped), after_s, by (click | voice | key | typed),
          for moves: from and to regions, and what was under the card (text cursor | focused element |
          pointer | nothing) as a role, never its content
```

No words, titles, names, addresses, app names or window titles [S: `CLAUDE.md`, logs hold no content]. App
*types* (editor, browser, terminal, media, meeting) are structure and may be logged.
"Unwanted interruption" (vision §6) = an item brought forward (voice, or a card in front, not owner-started) with a
reaction of dismissed, moved, not_now or ignored within 10 s [P]. "Manual override" = moved, pinned, expanded,
shrank, "be quiet", "show me".

### 7.2 Why? (step 5) and the Why page (step 7)

Never in the main UI by default [S: Francis, 2026-12-06].

- **Why? button, step 5.** A small button on each card and chip; nothing shown as text unless you ask. It turns the
  decision's rule id, factors and `adjusted_by` into plain words, for example: "Shown on the edge, not in front:
  you were typing in another app (rule: background results wait for a break)." with buttons such as [Put these in
  front].
- **The Why page, step 7** (in Settings, built with learning): recent decisions (the item named in plain words, the
  rule, the inputs that mattered, and where it came from: a fixed rule, your setting, your words, a learned
  preference, or a score); **what-if** (a rerun of `decide` with one preference removed); what was delayed or held
  and the missed list; what Swift has learned with its evidence, confidence and first use, and Keep / Change / Reset
  / Turn off this kind of adapting; corrections ("that's not why I moved it"); the history of changes to each
  preference and by whom; a read-only list of the fixed rules ("never adapted"); and the one "stop adapting" switch.
  ADR-024 adds a row for anything read from the screen for a request.
- **How it shows content without logging it:** the adaptation log stays content-free; when you open the page it's
  joined, on your PC, with your local interaction log, which already keeps your words (foundation decision 8).

### 7.3 The weekly report

Revised 2026-12-06 (D6): **one view of the Why page**, not a separate feature, so it comes in step 7 with the page
(vision §9 put a weekly report in step 5; this moves it, and step 5 keeps the log it reads).
Offered on Monday as a notice (R5) at a break [P, D6]:

- **The measure:** days used out of 7 (owner-started requests; owner-check sessions excluded), and the run of weeks.
- **The guard rails:** unwanted interruptions per day, manual overrides per day, against last week.
- **Per rule:** how often it fired, and what you did next (counts).
- **The comparison:** responses by arm (deadline vs none, short vs long life).
- **Backed off:** the kinds Swift is holding back, and "say 'reset' to undo".

## 8. The interaction layer's nine decisions

| # | Decision | Recommendation | Why |
|---|---|---|---|
| 1 | Rewrite ADR-018 rule 3 ("one body") as "one identity per task; each facet in one place at a time" | **Accept** | Module 3 places facets separately (a question in front while progress stays on an edge). Identity, Stop and "Why?" stay with the task |
| 2 | Facets as the unit of layout, with their own ids (a protocol change) | **Accept, in its cheapest form, with two constraints** | Approvals (`request_id`) and questions (`ask_id`) already have ids. Step 5 adds `facet` and the decision's `weight`/`place` to existing frames; no new frame types. Constraints (ADR-025): every frame carries a stable item id, task id and facet; the overlay never decides placement (§2.2b). Comparison of the cheap and full ways: [`v3-architecture-direction.md`](v3-architecture-direction.md) §3 |
| 3 | The growth rule (owner jumps any distance; Swift grows one step, at a pause, never opens the Space, pins only on request) | **Accept, changed:** Swift never opens a Space *by guessing*; your standing words may let it open one when the screen is free, without taking focus (§4.6) | It is bounded adaptation 2 and 3 (vision §3). In module 3: weight rises at most one step per break |
| 4 | Swift pins only what the owner asked to keep running | **Accept** | Same as 3 |
| 5 | Approvals on a Swift card in front, or inside the Space while in front; never attached, pinned, toasts, pages Swift drives | **Accept for the card in front now (it's §5's rule 3); record the approval-slot conditions as the target** (ADR-025 §2.4), and the fixed approval component that generated screens can never draw. Second reviewer | Already today's rule and ADR-023's (notices never carry Approve) |
| 6 | Learned placements only from the owner's Yes | **Change**, per vision §10 4c: learned from overrides without a card, after 3 separate occasions at ≥ 80%, not explained by "making room", announced once with Undo, listed and resettable, never touching module A (ADR-026). Built in step 7, not step 5 | Accepted 2026-12-03; bar revised 2026-12-06 |
| 7 | Spike: one stage window per monitor replacing the pane windows | **Defer** until after step 5, **but `place` names a region from now on** (§2.2) | The freeze; surfaces grow as the engine needs them (vision §5). The spike's measures: [`v3-architecture-direction.md`](v3-architecture-direction.md) §2 |
| 8 | The Space as a normal, snappable window, excluded from capture | **Defer** | No Space in step 5; what a Space is: [`v3-architecture-direction.md`](v3-architecture-direction.md) §4 |
| 9 | Full screen and slideshows: voice and the orb only | **Change to ADR-023's answer, for what Swift starts**: a film gets the orb, a chime and a one-line notice, no card in front and no voice; presenting holds everything. **What you start still comes** (R1, R1b; voice off), and while presenting it goes to an unshared screen or a "Ready, show?" chip (R8) | Francis decided these on 2026-11-29 (ADR-023 §5); voice over a film competes with its sound. R1b and R8 added 2026-12-06 |

### Also needed before step 5

- **ADR-023** (Proposed): adopt it as module 3's context and first rules (§4 R3, R4, R6; §5's hold split). Its
  launcher and placement stages follow after step 5 if the log asks for them (D7).
- **The ledger** (review items g and h, handoff §5): **not needed for step 5.** `Drawn`'s acknowledgement already
  covers every surface that takes a yes (cards, questions, due). Revisit if the log shows frames refused silently.
- **Calls** (`explore.during_calls`, ADR-023 §6): kept as a context rule in module 3; default stays `off` until its
  checks pass. The two parked `agents/` branches are rebased onto module 3, not merged before it.
- **The gateway must put the level on its card** [P]: `Action` (`gateway.py:80`) has no level today; module 3 needs
  it for limit 2. Decided by Swift (`undo is None`, targets, kind), never by the worker (I2).

## 9. Step 5 build plan

Rule: each slice deletes code; `test_structure_ratchet.py`'s `session.py` cap is lowered after each. Product-rule
slices start with the failing test and go to a second reviewer. Owner checks: only core path [S: §10 decision 6].

| Slice | What | Deletes | Tests | Owner checks |
|---|---|---|---|---|
| 1 | **`seen` and the hold split.** `presentation.seen`, `intake.approves(seen=)`, `_away` means away only, holds read directly | `onscreen.py` (43 lines), the five `in_front` computations, `_away` for call and film | §5.2 first (failing), then `test_intake`, `test_one_decider`, `test_rv15_presence`, `test_workspace_hold`, `test_calls*` | Re-run core path 393, 485, 12, 13 on `v3`. One new check only if the reviewer asks (a layer-2 change: "a card held during a film can't be approved, and what you said is kept") |
| 2 | **`decide` with the origin check, R0-R5, R1b, R8 and the mode rule.** Items and context; every decision returns rule, factors and `adjusted_by`; session calls it at the §1 points; frames gain item id, task id, facet, weight and region | `TAKES_FRONT`, `must_see`, `_due_blocked`, the four speech gates | Pure table tests per rule; a test that owner-started items beat film, quiet and back-off but not R0/R8; a what-if test (same inputs minus one preference give the documented other answer); `test_seam_replay` unchanged | Core path 71 (timer), 17 (long run) |
| 3 | **Limits and the level on the card.** `limits`, gateway level, "read it to me" with the hotkey held (D3) | `_read_card`'s level-blind read | One test per limit, each failing with its guard removed (ADR-025); a level-3 card is read only on the held-hotkey request, once | Core path 37 (send card) |
| 4 | **The adaptation log**, reactions from overlay and voice; **the perception owner's layer 1** (ADR-024): window events (foreground change, fullscreen), no content | none | Field allow-list test; a "no content" test on a recorded day; `test_raw_sensing_stays.py` | none |
| 5 | **Timing by score** (hand-set weights, breaks as boosts, window switches from slice 4), maximum waits as hard limits, missed list, back-off, the comparison | `calls.hold_new` / `open_held` glue | Score tests on fakes (each signal moves it the documented way; a max wait always delivers); back-off and expiry tests | none |
| 6 | **Progress weight from the backend (R6)** | overlay `workingQuiet` timer | `overlay/tests` | none |
| 7 | **The Why? button**: rule id, factors and preference to plain words on each card and chip | none | Every rule id has a plain-words line (a table test); the button never shows unless pressed | none |

Not in step 5: the launcher, step-aside placement, the Space, learned placements, the Why page and the weekly report
(step 7, D6 revised), fitting the score's weights (step 8), voice-vs-card from activity (module 1), capture exclusion
(a spike), screen structure and pixels (ADR-024 layers 2-3).

**Unknown until built [U]:** whether slices 1-3 delete more than they add (they should: about 150 lines out of
`session.py` against about 300 in `presentation.py`, but the speech gates and holds are wider than they look).
If slice 2 adds more than it deletes, stop and show the owner before going on.

## 10. Owner decisions

For Francis. Each with the recommendation first. Revised 2026-12-06 from his architecture questions; where a
recommendation changed, the line says so.

1. **D1. Accept this design as module 3's plan.** *Recommended: yes.* One place decides how, when and where Swift
   shows each thing, from written rules; it backs off when you say no. Nothing about approvals gets looser.
   *Added 2026-12-06:* "who started it" is checked first, so what you ask for wins over a film or quiet mode; every
   decision carries its rule and reasons, so "Why?" and what-if work; R1b ("you asked to see it"); the sharing
   rule R8.
2. **D2. The interaction layer's nine questions** (§8). *Recommended:* yes to 1-5, with these changes: for 2, the
   cheap way plus the two constraints (stable ids on every frame; the overlay never places things); for 3, Swift
   never opens a Space *by guessing*, but your standing words may allow it when the screen is free, without taking
   focus; for 5, the card in front now, the approval-slot conditions recorded as the target, and generated screens
   never draw the approval button. Change 6 to "learn from what you move and pin" (as you decided on 3 Dec). Later
   for 7 (but `place` names a region from now on) and 8. For 9, keep what you decided for films on 29 Nov, for what
   Swift starts.
3. **D3. Should Swift ever read out the details of an email or anything else that can't be undone?**
   *Recommended (revised 2026-12-06): never by default or by a setting; yes, once, when you say "read it to me"
   with the hotkey held.* Swift can't tell who else is in the room, so it never decides that by itself; when you ask
   with a gesture, privacy is your call. Otherwise it says "An email is ready to send. It's on screen."
4. **D4. Three more limits on adapting:** a pinned thing never moves; Swift can always say why; one "stop adapting"
   switch puts everything back to the plain rules. *Recommended: yes.* They're in the vision's list but weren't in
   the 3 Dec decision.
5. **D5. When things Swift started come forward.** *Recommended (revised 2026-12-06):* a hand-set score (how much
   it's worth now vs later, against how costly interrupting you is right now) decides, with breaks and window
   switches raising it; results that ran behind still wait at most 2 minutes and notices at most 30, as hard
   limits. Window switches are sensed in step 5. The score's weights are fitted to your reactions later (about 2-3
   months of use, an estimate).
6. **D6. The weekly report.** *Recommended (revised 2026-12-06): yes, as one view of the Why page*, so it comes in
   step 7 with that page, offered on Monday at a break. Step 5 gives the Why? button on each card.
7. **D7. ADR-023 (cards that make room):** use its rules for films and calls as module 3's first rules now; build
   its corner launcher only if the log shows you need it. *Recommended: yes.*
8. **D8. Small built-in comparisons on yourself:** for low-stakes notices only, Swift varies whether a waiting
   notice has a deadline, and how long it lives, and the report shows which you respond to. *Recommended: yes*
   (you agreed this in the vision; this confirms it covers notices only, never approvals or your own answers).
9. **D9. "Pause" or "quiet" lasts one hour unless you say otherwise.** *Recommended: yes.*
10. **D10. The three rule changes**, each with a second reviewer before it's built. *Revised 2026-12-06:* ADR-024
    and ADR-025 were rewritten before the review. ADR-024 now says raw pixels, audio and camera never leave the PC
    *automatically*; Swift understands them locally, and only derived content a request needs goes with that
    request, recorded on the Why page. ADR-025 now has four layers (how things are shown / how Swift talks / how it
    does a task / what and who, never learned). *Recommended: accept both for review.*
11. **D11. When Swift learns from what you move** (ADR-026, built later in step 7). *Recommended (revised
    2026-12-06):* only after **3 separate occasions** (three drags in a minute count once), when it's **at least 80%
    likely**, and when it isn't explained by "making room" (the card covered what you were working on). The first
    time it applies, Swift says so once with Undo; then it's on the Why page.

**Open, not decided here (also in the handoff, §5):**

12. **Attaching a screen image to a cloud request yourself** (ADR-024 option b): strict (pixels never leave) or
    attached by you with a gesture, shown on the card like a file, never automatic, never from an excluded app. The
    orchestrator recommends (b); it's a product-rule change and your call.
13. **A freeze exception for reading mail on demand** ("reply to Janet" needs Swift to read her thread): needs the
    `gmail.readonly` scope (you'd sign in again), a privacy-doc update and a product-rule review
    ([`v3-architecture-direction.md`](v3-architecture-direction.md) §6).
