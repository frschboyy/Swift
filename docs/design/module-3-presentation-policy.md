# Module 3: the presentation policy (design, 2026-12-05)

- **Status:** Proposed. Roadmap step 4 of [`vision-v3.md`](../product/vision-v3.md) §9: the one new design document
  allowed under the freeze. Nothing here is built. The ADRs it needs are
  [ADR-024](../decisions/ADR-024-raw-sensing-stays-on-the-pc.md) (I8 for all raw sensing),
  [ADR-025](../decisions/ADR-025-adaptation-decisions.md) (adaptation decisions as their own class) and
  [ADR-026](../decisions/ADR-026-learning-presentation-from-overrides.md) (learning presentation from overrides), all
  Proposed and waiting for a second reviewer.
- **Builds on:** the interaction layer ([`interaction-layer.md`](../explorations/interaction-layer.md); its private
  page couldn't be read from this session, so this works from the md), ADR-018 (the Deck), ADR-023 (cards that make
  room, Proposed), Halo's attention policy ([`DIRECTION.md`](halo-system/DIRECTION.md) §6.7), and
  [`action-authority.md`](../product/action-authority.md).
- **Marks:** **[S]** specified (in `CLAUDE.md`, an accepted ADR or vision §10), **[P]** proposed here,
  **[U]** unknown (needs a measurement or the owner). The owner's questions are in §10.

## 0. In one paragraph

Today six places in the code each decide part of "what to show, when and how": `TAKES_FRONT`, due-card timing,
the speech gates, the holds for away, calls and films, the working card's shrink, and the anchor. Module 3 replaces
them with **one pure function** that takes an *item* (a facet of a task, with Swift's own urgency) and a *context
snapshot*, and returns a *decision*: mode, weight, timing and place, with a rule id that answers "Why here?". It
also gives `intake.approves` its one answer to **"was this shown to you, and were you here?"** in place of the
`in_front=` boolean each door computes its own way. Its first rules are plain and written down (nothing / ask / act,
plus when; wait for a break by default; back off after "no", in code), never the agent's judgement. Every decision
and your reaction to it go to a content-free **adaptation log** (module 6), which feeds a weekly report and, later,
learning. The adaptation-decision class (ADR-025) lets module 3 change presentation without asking, inside hard
limits that protect approvals.

## 1. What it replaces (today's code)

| Today | Where | What it decides | In step 5 |
|---|---|---|---|
| `TAKES_FRONT = {"result", "error"}` and `must_see` | `session.py:383`, `:1011-1015`, `_take_front` `:1102` | A request behind comes to the front when it ends | Moves into the policy (rule R4); constant and `must_see` deleted |
| `FOCUS_ONLY` | `session.py:377` | Which frames only the request in front sends | Stays: it's routing of frames, not a presentation choice |
| Due timing | `notify_due` `:3688`, `_due_blocked` `:3705`, `_kick_due` `:3717` | A due card waits until nothing is in front; speaks unless away | Moves (R3); `_due_blocked` deleted, `_kick_due` becomes "on break" |
| Speech gates | `_read_card` `:3614`, `_speak_reply` `:3637`, `_greet` `:3650`, `notify_due` `:3700` | `speech_replies`, `_away`, `read_confirms`, spoken source, each checked again in each place | One mode decision (§4.3); the four copies deleted |
| Holds (away, call, film) | `hold_cards` `:4302`, `calls.hold_new` / `open_held` (`calls.py:52`, `:68`), `lifecycle.py:113-180` | Hide confirm cards and stop their countdowns; sets `_away` **for every reason** | The hold becomes a context fact; `_away` means away only (§5, fixes ADR-023 §2.8) |
| Working card shrink | overlay `main.ts:2685-2688` (`Panes.workingQuiet`, `WORKING_QUIET_MS` 12 s in `panes.ts:105`), `shrinkWorking` `:1329` | Progress drops from card to one line | The weight comes from the policy in the frame; the overlay keeps the pointer override (R6) |
| The anchor | `placement.rs:24-37` | Which of six corners | Stays as your saved preference. The policy outputs a logical place; `placement.rs` keeps the pixels (§2.4) |
| "On screen and in front" | `onscreen.card` (`onscreen.py:29`), `Session._on_screen` `:3387`, `_fix_refused` `:3884`, `refused.card` (`refused.py:32`), `restated.py:52` | Five doors each compute `in_front` | One `presentation.seen(...)` (§5); `onscreen.py` deleted |

`Drawn` (`drawn.py`, the overlay's `screen` acknowledgement) and `Attention` (`attention.py`, countdowns) stay: module 3
reads `Drawn` as its evidence and tells `Attention` when to hold. `intake.approves` stays the one decider.

## 2. The interface [P]

### 2.1 In

```text
Item      id, task (run id), facet, urgency, origin (owner_started | proactive),
          level (approvals only: 1-3, from the gateway or Swift's question; never from the worker),
          created_at, expires_at (None for approvals: they never expire by waiting, ADR-017)
Context   present: locked, away, paused                     (presence.py, intake.present)
          workspace: free | working | immersive | sharing   (workspace.py, calls.py; ADR-023 §2.2)
          call, presenting                                  (calls.py)
          owner_talking (listening/transcribing), swift_speaking
          front: the item drawn in front, if any            (Drawn.front / seen / ask)
          quiet_until, pins and saved placements, back-off counters
          speech_replies, read_confirms                     (your settings)
```

### 2.2 Out

```text
Decision  mode:   none | sound | voice | card | voice+card
          weight: 0 silent, 1 signal (orb badge, sound), 2 glimpse (edge, one-line notice),
                  3 card, 4 pinned or attached, 5 Space   (interaction layer §3)
          timing: now | break (max_wait_s) | digest | silent
          place:  front | edge | launcher | orb
          rule:   id ("R4") and reason code ("owner_working"): "Why here?" says it in one line
```

### 2.3 Who calls it

- `session` at each point that decides today (§1 table): a frame that may change the front, a due item, a hold
  change, before speaking. It calls `decide(item, context)` and acts on the decision. Nothing else decides.
- The overlay never decides for something that can take a yes (ADR-023 §2.3). It may still shrink, move or hide
  what can't, as your direct override, and it reports that as a reaction.
- The gateway and the workers don't call it. They describe; Swift decides how to present.

### 2.4 Where it lives, what it owns

- `src/swift/presentation.py`: the item and context types, `decide`, `seen` (§5), the limits check (§6.2) and the
  back-off counters. Pure, no I/O, so it's testable without a session. One file until it passes ~400 lines.
- `src/swift/adaptlog.py`: the adaptation log and the weekly report (§7).
- **Owns:** facet, urgency, mode, weight, timing, logical place, back-off, "shown". Added to
  [`ownership.md`](../architecture/ownership.md) when built.
- **Doesn't own:** approval (`intake.approves`), presence (`intake.present`), what the overlay drew (`Drawn`),
  countdowns (`Attention`, `answer_window`), pixels (`placement.rs`), the anchor you saved (`prefs.rs`).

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

First match wins; the limits (§6.2) are checked after and can only raise weight or bring timing forward.

### 4.1 Nothing / ask / act, and when

| Rule | When | Decision |
|---|---|---|
| R0 | You aren't present (locked, away) | Hold everything that can take a yes (its countdown stops, `Attention.set_held`); due: sound only if present-idle, otherwise wait for your return; no voice. *Today's behaviour, kept [S: ADR-014]* |
| R1 | The item belongs to the request you're talking to or just started | now, front, card (+ voice by §4.3) |
| R2 | approval or question, of the request in front | now, front. Behind another card: waits in line (O-07), never shown as a notice with Approve [S: ADR-023 §2.4] |
| R3 | due | now: chime; card at the front if the front is free, else in the stack (today's `_kick_due`). Immersive: a one-line notice in the top corner. Sharing (presenting): held. [S: ADR-023 §5] |
| R4 | result or error of a request that ran behind | workspace free and nothing in front: front (today's `TAKES_FRONT`). You're working, talking or in front of another card: edge "Ready", timing break, max wait 2 min, then it stays on the edge. Never pulled over a film |
| R5 | notice or offer | break, max wait 30 min, place edge or orb badge; never voice; after its wait it goes to the missed list (History), never the bin |
| R6 | progress | weight 3 while news arrives, 2 (one line) after 12 s with none; pointer on it opens it [S: ADR-017's 12 s] |
| R7 | You said "pause" / "quiet" | proactive items (R4 behind, R5) wait until it ends (default 1 h); your own requests' answers, approvals and due items still come |

### 4.2 Waiting for a break

Waiting for a break is the default for anything not urgent [S: vision §9 step 5]. A break is one of these, all
signals Swift already has:

- a run finishes or you answer a card;
- you unlock or come back; a call or a film ends;
- you stop talking to Swift (capture ends);
- **[U]** a short gap in input after activity (`workspace.py`'s `idle_s` crossing about 3 s after 30 s of input).
  Unmeasured; built behind a setting and judged from the log. Never a long idle: idle often means thinking (Pu et
  al. 2025), so Swift never volunteers *because* you went idle.
- **[U]** a switch of the foreground window: not sensed today (needs module 1). Not in step 5.

Each held item has a **maximum wait** from its urgency (urgent: none; relevant: 2 min; general: 30 min) [P, numbers
unmeasured], after which it's delivered at its own weight or goes to the missed list. The built-in comparison
(vision §9 step 5) varies only, for general items, *whether* there's a maximum wait and how long the item lives,
with content and mode unchanged; the log records which arm each item was in.

### 4.3 Mode

- **Voice is off** while you aren't present, on a call or presenting, in a film (Immersive), while you're talking,
  while Swift is already speaking, or when `speech_replies` says so. *Today these checks are copied in four
  places (§1); they become one.*
- Otherwise today's rule stands: voice for a request you spoke, card for one you typed (`speech_replies: auto`).
  Choosing voice vs card from *what you're doing* (Wickens) needs module 1's activity; not in step 5.
- **A level-3 card's details are never read aloud** (ADR-025 limit 2, §6.2), even with `read_confirms` on. Swift can
  say "An email is ready to send. It's on screen." See owner decision D3.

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

### 6.2 Hard limits (vision §10 4b, verbatim) and their checks

| Limit | Check in `presentation.limits(decision, item)` |
|---|---|
| 1. **Never hide, shrink away or delay an approval past its expiry** | An approval's decision is always timing `now`, weight ≥ 3, place `front` or (waiting in line or held) a launcher row with the amber badge. Back-off never applies to it |
| 2. **Never speak a level-3 action's details where others may hear** | Mode for a level-3 approval never includes `voice` with its details. Swift can't know who is in the room, so "where others may hear" is read as "anywhere" [P, D3] |
| 3. **Never add steps for keyboard or Narrator users** | An approval's place is always one the card hotkey (A7, Ctrl+Alt+Enter) reaches with Tab and Enter, and no decision moves it somewhere the keyboard path can't reach |

Proposed additions, from vision §3 "bounded adaptation", not in §10 [P, D4]: a pin freezes a decision; every
decision has a rule id ("Why here?"); a global "stop adapting" returns to the plain defaults of §4.

`limits` runs last on every decision and can only raise. A test per limit fails with its guard removed.

## 7. The adaptation log and the weekly report (module 6) [P]

### 7.1 The log

`%LOCALAPPDATA%\Swift\adaptation.jsonl`, local only, one line per decision and one per reaction, same retention as
the interaction log. **Allow-listed fields only** (as `runlog.SUMMARY_FIELDS` does; a test checks the list):

```text
decision: at, item (opaque id), task (run id), facet, urgency, origin, level, workspace, call, present,
          owner_talking, mode, weight, timing, max_wait_s, place, rule, reason, arm (the comparison)
reaction: at, item, reaction (opened | answered | dismissed | not_now | ignored | moved | pinned | expanded |
          shrank | why | stopped), after_s, by (click | voice | key | typed)
```

No words, titles, names, addresses, app names or window titles [S: `CLAUDE.md`, logs hold no content].
"Unwanted interruption" (vision §6) = an item brought forward (voice, or a card in front, not owner-started) with a
reaction of dismissed, moved, not_now or ignored within 10 s [P]. "Manual override" = moved, pinned, expanded,
shrank, "be quiet", "show me".

### 7.2 The weekly report

Written on Monday to `%LOCALAPPDATA%\Swift\reports\` and offered as a notice (R5) at a break [P, D6]:

- **The measure:** days used out of 7 (owner-started requests; owner-check sessions excluded), and the run of weeks.
- **The guard rails:** unwanted interruptions per day, manual overrides per day, against last week.
- **Per rule:** how often it fired, and what you did next (counts).
- **The comparison:** responses by arm (deadline vs none, short vs long life).
- **Backed off:** the kinds Swift is holding back, and "say 'reset' to undo".

## 8. The interaction layer's nine decisions

| # | Decision | Recommendation | Why |
|---|---|---|---|
| 1 | Rewrite ADR-018 rule 3 ("one body") as "one identity per task; each facet in one place at a time" | **Accept** | Module 3 places facets separately (a question in front while progress stays on an edge). Identity, Stop and "Why?" stay with the task |
| 2 | Facets as the unit of layout, with their own ids (a protocol change) | **Accept, in its cheapest form** | Approvals (`request_id`) and questions (`ask_id`) already have ids. Step 5 adds `facet` and the decision's `weight`/`place` to existing frames; no new frame types |
| 3 | The growth rule (owner jumps any distance; Swift grows one step, at a pause, never opens the Space, pins only on request) | **Accept** | It is bounded adaptation 2 and 3 (vision §3). In module 3: weight rises at most one step per break |
| 4 | Swift pins only what the owner asked to keep running | **Accept** | Same as 3 |
| 5 | Approvals on a Swift card in front, or inside the Space while in front; never attached, pinned, toasts, pages Swift drives | **Accept for the card in front now (it's §5's rule 3); defer the Space half until the Space exists.** Second reviewer | Already today's rule and ADR-023's (notices never carry Approve) |
| 6 | Learned placements only from the owner's Yes | **Change**, per vision §10 4c: learned from overrides without a card, after repeats, listed and resettable, never touching module A (ADR-026). Built in step 7, not step 5 | Accepted 2026-12-03 |
| 7 | Spike: one stage window per monitor replacing the pane windows | **Defer** until after step 5 | The freeze; surfaces grow as the engine needs them (vision §5) |
| 8 | The Space as a normal, snappable window, excluded from capture | **Defer** | No Space in step 5 |
| 9 | Full screen and slideshows: voice and the orb only | **Change to ADR-023's answer**: a film gets the orb, a chime and a one-line notice, no card in front and no voice; presenting holds everything | Francis decided these on 2026-11-29 (ADR-023 §5); voice over a film competes with its sound |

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
| 2 | **`decide` with R0-R5 and the mode rule.** Items and context; session calls it at the §1 points | `TAKES_FRONT`, `must_see`, `_due_blocked`, the four speech gates | Pure table tests per rule; `test_seam_replay` unchanged | Core path 71 (timer), 17 (long run) |
| 3 | **Limits and the level on the card.** `limits`, gateway level | `_read_card`'s level-blind read | One test per limit, each failing with its guard removed (ADR-025) | Core path 37 (send card) |
| 4 | **The adaptation log**, reactions from overlay and voice | none | Field allow-list test; a "no content" test on a recorded day | none |
| 5 | **Breaks, maximum waits, missed list, back-off, the comparison** | `calls.hold_new` / `open_held` glue | Back-off and expiry tests; break detection on fakes | none |
| 6 | **Progress weight from the backend (R6)** | overlay `workingQuiet` timer | `overlay/tests` | none |
| 7 | **The weekly report** | none | Report from a fixture log | none |

Not in step 5: the launcher, step-aside placement, the Space, learned placements (step 7), voice-vs-card from
activity (module 1), window-switch breaks.

**Unknown until built [U]:** whether slices 1-3 delete more than they add (they should: about 150 lines out of
`session.py` against about 300 in `presentation.py`, but the speech gates and holds are wider than they look).
If slice 2 adds more than it deletes, stop and show the owner before going on.

## 10. Owner decisions

For Francis. Each with the recommendation first.

1. **D1. Accept this design as module 3's plan.** *Recommended: yes.* One place decides how, when and where Swift
   shows each thing, from written rules; it waits for a break unless something is urgent; it backs off when you
   say no. Nothing about approvals gets looser.
2. **D2. The interaction layer's nine questions** (§8). *Recommended:* yes to 1-5 (the Space part of 5 later);
   change 6 to "learn from what you move and pin" (as you decided on 3 Dec); later for 7 and 8; for 9, keep what you
   decided for films on 29 Nov.
3. **D3. Should Swift ever read out the details of an email or anything else that can't be undone?**
   *Recommended: no, never.* Swift can't tell who else is in the room. It says "An email is ready to send. It's on
   screen." and you read the card. Today this only happens if you turn on "read confirm cards aloud", which is off.
4. **D4. Three more limits on adapting:** a pinned thing never moves; Swift can always say why; one "stop adapting"
   switch puts everything back to the plain rules. *Recommended: yes.* They're in the vision's list but weren't in
   the 3 Dec decision.
5. **D5. How long things wait for a break:** results of things running behind wait at most 2 minutes; notices and
   suggestions at most 30 minutes, then go to the missed list. *Recommended: yes, as a starting point;* the weekly
   report shows whether to change them.
6. **D6. The weekly report:** a short note on Monday, offered at a break, that you can open or ignore.
   *Recommended: yes.*
7. **D7. ADR-023 (cards that make room):** use its rules for films and calls as module 3's first rules now; build
   its corner launcher only if the log shows you need it. *Recommended: yes.*
8. **D8. Small built-in comparisons on yourself:** for low-stakes notices only, Swift varies whether a waiting
   notice has a deadline, and how long it lives, and the report shows which you respond to. *Recommended: yes*
   (you agreed this in the vision; this confirms it covers notices only, never approvals or your own answers).
9. **D9. "Pause" or "quiet" lasts one hour unless you say otherwise.** *Recommended: yes.*
10. **D10. The three rule changes** (ADR-024 sensing, ADR-025 adapting, ADR-026 learning from what you move): each
    gets a second reviewer before it's built. Note on ADR-024: it closes "screenshots to a cloud model" (handoff
    decision 26) as *no*: raw screen images never leave the PC. *Recommended: accept that.*
11. **D11. When Swift learns from what you move** (ADR-026, built later in step 7): only after you've done the same
    thing 3 times for the same kind of card in the same situation, and it's listed in "What Swift knows" where you
    can reset it. *Recommended: 3 times.*
