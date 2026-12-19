# Calls: keep showing cards, type instead of talk (design)

- **Status:** decisions accepted (Francis, 2026-12-01: all of D1-D7 as recommended, §7). Design only: no code has changed; build order in §6.
- **From:** the owner's idea in the 2026-12-01 handoff (`docs/handoff/other-account-2026-12-01.md` on
  `claude/handoff-2026-12-01`, "Two ideas from the owner", item 1).
- **Touches:** ADR-023 §6 (the Sharing context; an amendment, §1a and §2a), ADR-014 L3 (calls and quiet modes, not built), A3 `explore.hold_during_calls` (`calls.py`, off by
  default), ADR-015 §10 (typing), foundation decisions 1 and 2, findings RCS-02, RCS-03, RCS-05, RCS-07 and RCR-04.
- **Product rules:** this changes L3 interaction policy (`docs/product/action-authority.md`). Each step that touches
  approval or presence needs a review by someone other than its author.

## 1. The idea, and what Swift does today

**The owner's idea:** during a call, Swift keeps showing its cards, and the owner answers by typing instead of talking.

**What the code does today** (read from the code, 2026-12-01; none of this is verified on the real PC):

| Piece | Today | Where |
|---|---|---|
| Call detection | A call app that is running has the microphone open (ConsentStore), or Windows says presentation mode. Polled every 2 s; the call ends 5 s after the signal goes. **Off by default** (`explore.hold_during_calls: false`) | `calls.py` `CallWatch`, `WindowsProbe`; `backend/__main__.py:565` |
| What a call does | The same hold as being **away**: `Session.hold_cards(True, "call")` sets `_away`, hides open confirm cards, stops their countdowns, sends Swift's open questions to the stack, keeps speech back | `lifecycle.set_call`, `session.hold_cards` |
| Approving during a call | **Nothing approves**, because `_away` is on and held cards aren't on screen. Opening the held card from the stack lifts the call hold for the rest of the call (`calls.open_held` → `Lifecycle.lift_call`) | `calls.py`, `lifecycle.py` |
| Results and notices | Still drawn during the hold (RCS-05) | `session._send_result`, `Session.notice` |
| Hands-free listening | **Stays on** during a call. Call audio can start requests (RCS-05 evidence: "Hey Swift, turn off the wifi" heard on the call) | ADR-014 §8 wants it off; not built |
| Timer chime | Sounds during the hold; only its words and card are held (RCS-03) | `session.notify_due` |
| Typing | `Ctrl+Alt+T` opens the text box. Same router and gateway as speech, source `typed`. Typed words never approve; rejecting, stopping and changing by typing work | ADR-015 §10, `Session._start_typed` |
| Keyboard approval | With the text box open, Tab reaches the card's own Approve/Reject or Yes/No, and Enter presses it as a click (decision 2). `Ctrl+Alt+Enter` opens the box for that | `overlay/src/keyed.ts`, owner checks 394 and 429 (not run) |
| Screen capture | **Every overlay window is excluded from screen capture** (`WDA_EXCLUDEFROMCAPTURE`): the main window, every pane, and the text box. Release builds always; a debug build skips it only with `SWIFT_DEV_ALLOW_CAPTURE=1`. A failure is printed to stderr and kept in `diagnostics`, but **the backend is never told** | `overlay/src-tauri/src/win.rs` `init`, `lib.rs:1198`, `lib.rs:641` |

**The finding that changes the question:** today a call is treated as the owner being **away**. On a call the owner
is at the PC and looking at the screen. What's wrong for Swift on a call is **the audio channel** (the owner's voice
goes to other people, other people's voices come out of the speakers, and Swift's voice would go into the call), not
the owner's presence. The design separates the two.

## 1a. How this fits ADR-023 (cards that make room)

ADR-023 (proposed; Francis answered its questions 2026-11-29; stages 0 to 2 merged 2026-11-30, not seen on the real PC,
product-rule review of stage 2 pending) already owns this ground. This design is **an amendment to ADR-023's Sharing
column**, not a second mechanism:

- **One owner for "what is Francis doing".** `workspace.classify` reads a call or presentation mode as **Sharing**, and
  Sharing wins over Immersive (`workspace.py:54`). The call signal is `calls.mic_call`, as here. Call mode below is
  "what Swift does in Sharing because of a call"; it adds no detector and no second owner (`ownership.md`).
- **What ADR-023 §6 says for Sharing today:** answers he asked and the OK card he's speaking to stay Active; an OK or
  question from a request behind is held; a due timer's chime is off and its notice held; answers behind, reminders and
  errors are an indicator only; edges and the launcher are hidden; speech and hands-free are off. The owner's new idea
  changes the rows that hide or hold things, because Swift's windows are invisible to capture (§4). See §2a.
- **What stage 2 built and this needs.** Only away forgets what was said; a call keeps it (Q8, built). But a call still
  sets `Session._away`, and `onscreen.card` refuses on `_away` (`onscreen.py:28`), so a call is safe "by accident of
  being away" (exploration §9). ADR-023 §2.8 already requires `onscreen.card` to read the hold itself, not `_away`.
  That change is the core of step 2 here: in call mode nothing is held, so nothing should be refused for being
  "away", and clicks and Tab+Enter must approve.
- **Placement (stage 1) applies unchanged.** A full-screen call window is Immersive geometry under Sharing: cards keep
  off its middle third and bottom 20 % (faces and captions), the other monitor first, home bottom right.
- **Summoning.** Stage 2 lifts a watching hold when the owner talks to Swift, but "a call's hold isn't lifted by
  asking". In call mode there is no hold to lift; opening a held card (`lift_call`) is still the escape for
  presenting.
- **Presenting stays held,** as ADR-023 and stage 2 already do (presentation mode only, `calls._PRESENTING`).

## 2. The design in one paragraph

A new **call mode** (ADR-023's Sharing context, when the reason is a call) replaces the call hold. On a call, Swift **keeps drawing its cards and questions** as usual (they
are already invisible to screen capture), **stops speaking**, **stops listening hands-free** (the open microphone is
released, as when the owner pauses listening), and **silences the timer chime**. The owner talks to Swift by **typing**
(`Ctrl+Alt+T`) or by **holding the hotkey** (their own act). Typed words can start requests, follow up, answer Swift's
questions with content, reject, stop and ask for changes. **Approving still takes a gesture**: a click on the card's own
button, or Tab to it and Enter. Presenting (Windows' presentation mode) keeps today's hold, because a projector or a
mirrored screen shows capture-excluded windows.

## 2a. ADR-023 §6's Sharing column, amended for a call

Presenting keeps the column as ADR-023 has it. For a call, the rows change to read like **Working** (Francis is here
and busy, and nothing Swift draws reaches the share):

| Row (ADR-023 §6) | Sharing today | Sharing, call (proposed) |
|---|---|---|
| Answer to a request he asked | Active | Active (unchanged) |
| Answer finished behind, or not asked | Indicator only | Minimized pill "Ready", as Working |
| Working card | Indicator | Pill at once after "Got it", as Working |
| OK card for the request he's speaking to | Active | Active (unchanged) |
| OK card or question from a request behind | Held | Pill with amber, "Needs your OK", as Working; opening it makes it Active, and then a click or Tab+Enter approves |
| Timer or alarm due | Chime off, notice held | Chime off, notice shown (one line, Done and +5 min) |
| Reminder, sign-in expired, error behind | Indicator | Notice, as Working |
| Edges behind the card | Hidden | Count on the orb, as Working |
| Launcher | Hidden | Collapsed pill, as Working |
| Speech | Off | Off (unchanged) |
| Hands-free listening | Off | Off (unchanged); push-to-talk on |

Where a stage of ADR-023 isn't built yet (pills and notices are stage 3, the launcher stage 4), call mode uses what
exists: the card itself, and today's stack.

## 3. What typing can do during a call

Typing in call mode is the ADR-015 §10 text box, unchanged. Nothing new is allowed to typed words.

| Owner wants to | During a call | How |
|---|---|---|
| Start a request | Yes | Type it. Source `typed`, same router and gateway as today |
| Follow up | Yes | Type it while the conversation is on screen ("Following up: …") |
| Answer Swift's content question ("Which Sam?", "For how long?") | Yes | Type the answer; it fills the question as a spoken answer would (`_answer_text`). What the filled request then needs is decided by its own level, as today |
| Reject, stop, change a card | Yes | Type "no", "stop", "make it Friday" (ADR-015 §10) |
| **Approve** a card or **say yes** to Swift's question | **Never by typing** (decision 1) | Click the card's button, or Tab to it and Enter (decision 2) |

### A level 1 question mid-call ("Turn off Wi-Fi?")

Level 1 is approved by "a gesture, Swift's name, or a plain spoken yes while it's on screen; saying the same request
again, spoken". In call mode the spoken ways are not available (hands-free is off, §5), so:

1. Swift draws its Yes/No card as usual. It does not speak it.
2. The owner **clicks Yes**. That is a gesture on the thing: `ask.reply`, source click, through `intake.approves` as today.
3. Or the owner presses `Ctrl+Alt+Enter` (or `Ctrl+Alt+T`), then **Tab** to Yes and **Enter**. That is the same click
   (decision 2).
4. Or the owner holds the hotkey and says "yes". That is a gesture (decision 3), but the people on the call hear it;
   their choice.
5. If the owner types "yes", nothing is approved, and the hint says how: **"Typing can't approve: click Yes, or press
   Tab, then Enter."** This is the one wording change, and it closes the open item in action-authority §5 ("the hint
   leaves out 'press Enter on Yes'"). Same for `TYPED_APPROVE_HINT` ("… click Approve, or press Tab, then Enter.").
6. Typing "no" rejects it, as today. Typing something else is a new request or a content answer, as today.

No rule changes: typed words still never approve, the card must be on screen and in front, and `intake.approves`
stays the one decider.

**Not done on purpose:** Swift does not open the text box by itself when a question appears mid-call. It would take the
keyboard from the call app, and `overlay/tests/focus.test.ts` pins that only the owner's hotkeys, the tray or Change
open it. If typing an answer turns out to be awkward, decision D5 offers a **Reply** button on question cards, which
opens the box the way Change does (a click, the owner's own act).

## 4. Screen sharing (RCS-05)

The worry in RCS-05 is that cards drawn during a call show on a shared screen. The options:

| Option | Verdict |
|---|---|
| **Exclude Swift's windows from capture** | **Already built** for every window (§1). Teams, Zoom and Meet share through Windows' capture APIs, which honour it. **Not verified on the real PC.** Recommended, with the two gaps below closed |
| Detect sharing | No Windows API says "this screen is being shared"; each app would need its own guess. Not recommended |
| A discreet form (title only, details on click) | Useful only where exclusion fails. Kept as the fallback for that case (gap 1) |
| Ask once per call ("Show Swift's cards during this call?") | A question every call, against "Swift adapts to the user". Not recommended |

**The gaps capture exclusion doesn't cover:**

1. **Exclusion failed** (an older Windows, or the call fails) or a debug build with `SWIFT_DEV_ALLOW_CAPTURE=1`. Today
   only stderr knows. **Fix:** the overlay tells the backend whether every window is excluded (the `hello` it sends, or
   a new field); if any is not, call mode **holds** as today instead of showing. Smallest version: a single boolean.
2. **Presenting**: a projector or a mirrored display shows the real screen, exclusion or not. Windows' presentation mode
   is already detected (`SHQueryUserNotificationState`). **Keep the hold** when presenting. A plain mirrored display
   without presentation mode is not detected (stated, not fixed).
3. **Remote desktop or remote assistance**: whether the person on the other end sees excluded windows is unknown.
   An owner check covers it (§8); until then, stated as unknown.
4. **People in the room, or a camera pointed at the screen**: out of reach of any setting. Stated, not fixed.

With gaps 1 and 2 closed and the owner check passed, RCS-05 is resolved as "cards show during calls, invisible to
capture". It stays an owner decision (D2) because it trades a small exposure for answers the owner is waiting on.

## 5. Voice during a call

| Piece | In call mode | Why |
|---|---|---|
| Swift speaking | **Off** (as the hold does today) | Its voice would go into the call through the speakers, and the owner may be talking |
| Hands-free listening (wake phrase, follow-up window) | **Off, and the open microphone released** | Call audio can start requests today (RCS-05 evidence). ADR-014 §8 already asks for this. Reuse the tray's "Pause listening" path (ADR-017, `Lifecycle` `paused`): it closes the microphone and keeps push-to-talk |
| Push-to-talk (hotkey held) | **On** | The owner's own act and a gesture (decision 3). The call hears what they say; their choice |
| Timer chime | **Off; the due card shows** | RCS-03. The session already keeps why it holds (`_hold_why`), which RCS-03 said was missing, so "silence during a call only" is now a small change |
| Tray and capsule | Say it: "On a call · type to Swift (Ctrl+Alt+T)" | ADR-014 §8 wording ("Paused: you're in a call") updated for typing |

**Presence during a call.** The rule says nothing approves unless the owner is present ("unlocked, not away, listening
not paused"). In call mode the owner is **not away** (the screen is unlocked and in use). Listening is off in the
sense that matters for speech, and clicks need no presence check ("a click was on the thing"). The step that builds
this (§6 step 2) must show in a test that a click and Tab+Enter approve in call mode while a plain spoken or typed yes
does not, and that reusing the paused path doesn't make `_confirm_reply` refuse clicks.

### Turning call mode on and off: what of ADR-014 L3 is needed first

| L3 piece | Needed now? |
|---|---|
| Call detection (`CallWatch`, mic in use by a call app) | **Yes, built.** Two fixes first: **RCS-07** (a probe that raises `TimeoutError` is never run again; one-line fix in `CallWatch.poll`) and **RCS-02** (a call over 4 h ends call mode, which now turns hands-free back on mid-call: decision D4) |
| Busy as its own presence state (not away) | **Yes**: this design's step 2 |
| Releasing the microphone during a call | **Yes**: reuse pause |
| Tray tooltip "on a call" | **Yes**, small |
| A manual "I'm not on a call" | **Yes, small**: the tray item lifts call mode until the next call, as opening a held card does today (`lift_call`). Detection guesses; the owner overrides |
| "Be quiet for an hour", quiet hours | **No.** Separate L3 work |

False positives (dictation in a browser opens the mic, so Chrome counts as a call) put Swift in call mode: cards still
show and typing works, so the cost is only hands-free being off until the mic closes. That is the safe direction.

## 6. What to build, smallest steps first

Each step is its own commit, with its tests, and moves the code toward the rules.

| Step | What | Overlay | Backend | Tests |
|---|---|---|---|---|
| 0 | Fix RCS-07; settle RCS-02 (D4) | — | `calls.py` `CallWatch.poll`: keep the future only while not done | Their strict xfails in `test_review_calls_sender.py` pass |
| 1 | The backend knows capture exclusion held | Send `capture_excluded` (all windows: main and every pane) to the backend | Keep it; call mode falls back to the hold when false | Rust unit test for the field; Python test: false → hold |
| 2 | **Call mode** replaces the call hold (behind a setting, D1) | — | `onscreen.card` reads the hold, not `_away` (ADR-023 §2.8; a rule test that fails with the guard removed, and stage 2's held-card refusals still pass). `Lifecycle.set_call`: no `hold_cards`; pause hands-free and release the mic (the paused path), keep speech back, silence the chime (`_hold_why == "call"`); presentation mode keeps the hold. `presence` says `call` | Clicks and Tab+Enter approve, typed and plain spoken yes don't; heard speech doesn't act; chime silent on a call, sounds when away; presenting still holds. Product-rule review |
| 3 | Hints and status | Tray and capsule: "On a call · type to Swift (Ctrl+Alt+T)"; the tray's "I'm not on a call" | `TYPED_YES_HINT`, `TYPED_APPROVE_HINT` name Tab and Enter | `presenter.test.ts`; a seam scenario for the call frames (`test_seam_replay.py`) |
| 4 (if D5) | Reply button on question cards | Opens the text box like Change; `focus.test.ts` updated to allow it | — | `focus.test.ts` |

After step 2, RCR-04 (a hidden card is answered by what's heard or typed) no longer applies to calls: cards aren't
hidden, and nothing is heard hands-free. It still applies to away and watching holds.

## 7. Decisions (Francis accepted every recommendation, 2026-12-01)

| # | Decision | Recommendation (accepted) |
|---|---|---|
| D1 | **Call mode on by default?** Today the hold is off by default | Ship it as `explore.during_calls: off \| hold \| type`, default `off`; switch the default to `type` once the owner checks in §8 pass. `hold` keeps today's behaviour for anyone who wants it |
| D2 | **Show cards during calls, relying on capture exclusion** (resolves RCS-05)? | Yes, with gaps 1 and 2 of §4 closed (fall back to the hold when exclusion failed; keep the hold when presenting) |
| D3 | **Push-to-talk during a call?** The call hears the owner | Allow it: it's the owner's own act and a gesture. Typing is there when they'd rather not |
| D4 | **RCS-02, calls over 4 h.** Call mode ending mid-call now turns hands-free back on | No age limit while the call app's process is running; keep the 4 h limit only for a key whose app isn't running. The escape is the tray's "I'm not on a call" |
| D5 | **A Reply button on question cards** (opens the text box with a click)? | Not yet. Build steps 0 to 3, use it on real calls, and add it only if Ctrl+Alt+T turns out awkward |
| D6 | **Timer chime during a call** (RCS-03) | Silent during a call, the card shows; keep the chime while away |

| D7 | **Amend ADR-023's Sharing column for calls** (§2a): a call reads like Working, presenting stays as written | Yes. It is the same idea in ADR-023's terms, and it keeps one owner of the workspace context. Record it as an ADR-023 amendment when D2 is taken |

Not a decision: typed words never approve (decision 1, pinned). Nothing here changes it.

## 8. Owner checks (ids from `plan.py --next-id` when each step is built)

1. **Capture, Teams or Meet** (step 1, before D2's default flips). Share the whole screen in a real call with a second
   device of your own as the other side. Ask Swift something that shows a card. Pass: the card is on your screen and
   not on the other device. Then the same with a window share.
2. **Remote desktop** (unknown today). From another PC of yours, connect by Remote Desktop and make Swift show a card.
   Record whether it shows on the remote side. Recorded either way; it decides whether RDP needs the hold.
3. **A question mid-call** (step 2). On a call, type "turn off wifi" (`Ctrl+Alt+T`). Pass: the Yes/No card shows,
   Swift says nothing; typing "yes" gives the Tab hint and Wi-Fi stays on; Tab to Yes, Enter turns it off. Turn it back
   on afterwards.
4. **Call audio can't talk to Swift** (step 2). On a call, have the other side say "Hey Swift, set a timer for one
   minute". Pass: nothing happens. Then hold the hotkey and say it yourself: the timer starts, and its chime doesn't
   sound when due during the call; the card shows.
5. **On and off by themselves** (step 2). Join a call: within about 2 s the tray says "On a call". Hang up: within
   about 10 s it says listening again, and "Hey Swift" works. Then "I'm not on a call" from the tray during a call:
   hands-free comes back until the next call.
6. **Presenting still holds** (step 2). Turn on presentation mode (`presentationsettings` → "I am currently giving a
   presentation"). Pass: a new card waits in the stack instead of showing.

## 9. Not covered

Phone calls on a device that isn't the PC (Swift can't know); a mirrored display without presentation mode; people in
the room. Quiet hours and "be quiet for an hour" stay separate L3 work. Nothing here was run on the real PC: every
statement in §1 is from reading the code.
