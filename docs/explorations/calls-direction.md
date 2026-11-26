# Calls: keep the cards, stop using the microphone

**Status:** direction accepted by the owner, 2026-11-26 ("Yes, that direction": decision 1 in §6). Nothing here is
built.
It replaces "hold during calls" (A3), and changes ADR-014 §3's "Busy" column, which the owner approved on 2026-10-27
(cards pause and notices queue during a call).

## 1. Recommendation

**The owner's objection is right, and the old reason doesn't hold.** A3 hides cards mainly because they might show on
a shared screen (`spikes/calls/REPORT.md`, "Risk"). That report never mentions that Swift's windows are already marked
"leave out of screen capture". So:

1. **On a call,** Swift closes its microphone and goes quiet. Cards, results, questions and timers show as usual.
   The owner answers by click or keyboard, and can type requests.
2. **Being wrong about a call gets cheap.** Today a wrong reading hides the cards. Then it would only switch off
   "Hey Swift", with a Resume button on the orb.
3. **A projector that copies the screen is a different case.** The mark can't help there (§2), so hiding cards stays
   only for that.

A3 as built gets it backwards: it hides the cards and **keeps the microphone listening**. ADR-014 always said a call
should switch hands-free listening off, and no code does that.

## 2. Are cards hidden from screen share?

**Windows' rule:** a marked window shows on a monitor and nowhere else
([Microsoft](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowdisplayaffinity)).
Microsoft also says it isn't a security guarantee.

| Question | Answer | How sure |
|---|---|---|
| Is every Swift window marked? | Yes: the overlay, every pane and the text box, all through one function (`win.rs` `init`) | Read in the code |
| Does the mark work on this PC? | Yes. A marked test window was missing from both capture methods tried (GDI and desktop duplication); unmarked, both saw it | Measured here, 2026-11-25 (`spikes/calls/capture_probe.py`) |
| Does a window lose it when it changes? | No: kept through click-through on and off, hide and show, and being placed again | Measured here, on the test window |
| Is it put back if it is lost? | No. It's set once, and a failure only prints a warning nobody sees | Read in the code |
| **WhatsApp desktop call, sharing the screen** | **Hidden.** Owner check, 2026-11-26 (Swift on `main`): the other person could not see Swift's overlays. Hover labels not tried | **Verified on the real PC** |
| **Teams, Zoom, Meet, Discord, OBS, Snipping Tool** | Expected to be hidden. [One write-up](https://www.producthunt.com/p/jobpath/how-apps-hide-windows-from-screen-capture-and-what-broke-in-macos-15) lists them all as hidden; Microsoft names no apps | **Owner check** |
| **Remote Desktop, virtual machines** | Not protected, or unpredictable ([IOActive](https://www.ioactive.com/the-drm-flag-that-isnt-drm/) and that write-up); unconfirmed by Microsoft | Treat as visible |
| **A projector or TV copying the screen, an HDMI capture box, a camera on the screen** | **Visible.** They receive the monitor's own picture | Follows from Microsoft's rule; owner check |
| **Wireless display (Miracast, a Teams room)** | Unknown | Owner check, if used |
| **The small hover labels over cards** | **Probably visible.** Windows draws them as separate windows, and a separate window owned by a marked one is *not* hidden (measured). Some repeat the request in full (`main.ts:1112`, `deckdraw.ts:136`), a file path, or a timer's name | Suspected; not seen on the real overlay |
| A debug build (what the owner runs) | Marked too, unless `SWIFT_DEV_ALLOW_CAPTURE` is set; only the UI test driver sets it | Read in the code |

So the premise fails for sharing in a call, holds for a copied screen, and has one gap: the hover labels.

## 3. Today against proposed

"Today" is with A3 on. It is off by default, so the owner's Swift does none of this now.

| On a call | Today (A3) | Proposed |
|---|---|---|
| Cards that need an OK | Hidden until the call ends | Shown as usual |
| Results and notices | Shown (RCS-05) | Shown |
| Swift's questions | Put away into the stack | Shown; answered by click or typing |
| "Hey Swift", reply windows, spoken answers | **Still on** | Off; the microphone is closed |
| Spoken approval without the hotkey | Blocked only because the card is hidden | Impossible: nothing is listening |
| Hotkey (hold to talk) | Asks, and can't approve a hidden card | Still asks; **never approves** (decision 2) |
| Typing | Works | Works; typed words never approve (no change) |
| Click, or Tab and Enter | Nothing to click | Approves |
| Swift speaking, greeting, chimes | Speech held; timer chime sounds (RCS-03) | All silent |
| A due timer | Waits until the call ends | Its card shows and stays until Done is pressed (already so) |
| What tells the owner | Tray line only | Orb and tray: "On a call · type to me", with **Resume** |
| Full screen on its own | Counts as presenting; holds | Nothing special |
| A projector or second screen | Swift opens where the pointer is | Swift stays on the main display; nothing hidden (decision 4) |

## 4. Against the product rules

- **On screen and in front:** satisfied. The card is visible; hiding it is how RCS-01 could happen.
- **No hands-free listening in a call:** met for the first time.
- **Typed words never approve:** unchanged. Typing and the keyboard press are different: Enter on a ringed Approve
  button is a click.
- **"Nothing approves unless listening isn't paused" needs its wording settled.** Read strictly it blocks clicks too,
  while ADR-017 keeps the hotkey working. Tried today with listening paused: a click **and** the hotkey both approve.
  Proposed reading: *while listening is off, nothing spoken approves, hotkey included; a click or key press on the
  button still does.* This also answers what the RCS-01 re-review asked the owner. It goes in `intake.approves`, the
  one place approval is decided, and needs an independent review.
- **Why the hotkey still asks:** it keeps a wrong "on a call" reading cheap, and Windows normally lets two apps share
  a microphone. An unmuted call hears the owner. Not tried in a real call.
- **Privacy:** better than A3. A voice in the meeting can no longer start a request.

**Depends on typing being good.** This makes the text box the main way in during calls, so it should land after the
"Typing: why it's hard to use" session's fixes.

## 5. The signal, and what happens to the old work

**Call = a known call app (Teams, Zoom, Meet in a browser, WhatsApp...) is running and has the microphone.** As built.
Not "any app": an app that holds the microphone all day (dictation, a noise-cancelling tool, another assistant) would
switch "Hey Swift" off for good. The cost: an app not on the list isn't noticed, and a call where the microphone never
opens isn't either. Both leave Swift as it is today.

**RCS-02 in plain words.** Windows keeps a note saying "Chrome is using the microphone". If Chrome or the PC crashes,
the note can stay behind though nobody is on a call. Such a note means "on a call", so A3 ignores notes over 4 hours
old. But a real 5-hour call is then ignored too. *Fix:* compare the note with when the app started. A note older than
the running app was left by an earlier run, so ignore it; otherwise trust it however old. The 4-hour limit goes. (On
this PC now: one leftover note, Zoom, from 3 August; Zoom isn't running, so it's already ignored.) What remains, a
note left by an app that kept running, costs only "Hey Swift", and Resume fixes it.

| Finding | What happens to it |
|---|---|
| RCS-01 | Its call half goes: a call hides nothing and listens to nothing. The away half and RCR-01 to 10 stay and come **first** |
| RCS-02 | Fixed by the rule above; its test is rewritten and the 4-hour test replaced |
| RCS-03 | Decided: silent on a call only; still sounds when the owner is away |
| RCS-04 | Closed as accepted: a stuck reading costs "Hey Swift" only, shows itself, and Resume ends it |
| RCS-05 | Decided: results are shown. Its "call audio starts a request" half is fixed by closing the microphone |
| Check 441 | Rewritten: cards visible to the owner, absent from the share, "Hey Swift" ignored, click approves, silent timer, Resume, normal again after |

**Found on the way (not fixed):**

1. With listening paused, Swift's question isn't shown. Typing "turn off the wifi" logged "question kept for later: the
   owner is away" and parked it (reproduced). **True today with the tray's Pause**, and it would break this mode, so it
   is step 2.
2. After an answer, the card can say "Listening for a reply" while the microphone is off (`_open_followup` doesn't
   check; read, not run).
3. The hover labels, and a lost mark going unnoticed (§2).

**`claude/a3-overlay-8654b0`: dropped** (decision 4). Hiding the stack, "Holding N till your call ends" and the
digest have nothing left to do.

**Is the rest smaller?** Yes. Calls stop using `hold_cards`, and with decision 4 nothing holds for a call or a
projector, so the call hold, its lift rule and their tests are deleted outright. The mode is mostly the existing
"Pause listening", switched on by the detector.

## 6. Decisions for the owner

| # | Decision | Recommended |
|---|---|---|
| 1 | On a call: cards stay, microphone closes, Swift is silent? | **Yes** (owner, 2026-11-26: accepted) |
| 2 | The hotkey on a call (and while listening is paused): ask but not approve, or off? | **Ask, never approve** (owner, 2026-11-26: accepted) |
| 3 | Timer sound on a call | **Silent, no setting for now**; the card stays. Add one if a timer is missed (owner, 2026-11-26: accepted) |
| 4 | Screen copied to a projector: hold cards, or leave them? | **Decided (owner, 2026-11-26): nothing is hidden. Swift stays on the main display**, whether one screen, Extend or Duplicate. See below |
| 5 | On by default? | **Not until check 441 passes** on one real call (owner, 2026-11-26: accepted) |

**Decision 4, what Windows allows.** With **Duplicate** (Win+P), Windows sends one picture to both screens, so a
window can't show on one and not the other. The capture mark doesn't cover a second screen, which counts as a monitor.
With **Extend**, the projector is its own screen, and Swift can stay on the laptop's screen and never go to the
projector. The owner chose the simplest rule: cards are never hidden for a projector, and Swift stays on the main display (the
Windows primary display). On Extend, the room never sees Swift. **On Duplicate, the room sees the same picture as the
main display, cards included**, and the owner accepts that. No projector detection, no hold and no pill are built.

What changes: today Swift opens on the screen the pointer is on (`place_on_cursor_monitor`, `area_at` in `lib.rs`).
It would always open on the primary display instead. That also applies at a desk with two monitors, and A13 "follow
the monitor I'm working on" (`explore.follow_monitor`, off) contradicts it. A13 should be dropped or kept as an
opt-in that never leaves the primary display for a projector. Not tried with a projector here.

## 7. Build steps and tests

Each is its own commit. Steps 1, 2, 3 and 5 touch product rules and need a review by someone else.

0. **Owner check first (2 minutes, no code):** with Swift as it is now, share the screen in a Teams or Meet call with
   yourself on a second device, open a card, rest the pointer on a label. This decides whether §2 is right.
1. RCS-01's root fix (RCR-01 to 10), in its own session.
2. **Questions show while listening is off.** Seam scenario: paused, typed Wi-Fi request → question drawn → click
   answers, typing doesn't approve.
3. **Nothing spoken approves while listening is off.** Rows in `test_intake.py` next to the table, plus the wording in
   `CLAUDE.md` and `action-authority.md`. Tests: hotkey refused, click and Enter accepted.
4. **Detector:** the app-start rule replaces the 4 hours; full screen removed. Tests: leftover note, 5-hour call,
   restarted app.
5. **Call mode:** `set_call` closes the microphone instead of holding cards; speech, greeting and chimes silent;
   Resume lasts until that call ends; a call ending never undoes the owner's own Pause or a lock. A test for each, and
   that a card arriving on a call is drawn. No reply window opens. Delete what's unused.
6. **Orb and tray words** (seam scenario, harness state).
7. **Capture safety:** check the mark again whenever a window is placed, put it back, and say so in Swift if it can't;
   remove hover labels that repeat the owner's words. Can go at any time.
8. **Main display only** (decision 4): the overlay and every pane open on the primary display, never by pointer
   position; a test in `placement` and an owner check with a second screen. The hold for calls and full screen is
   deleted (`hold_new`, `open_held`, `lift_call`, `call_lifted` and their tests). `claude/a3-overlay-8654b0` is
   dropped.
9. Findings, ADR-014, check 441, PROGRESS row.

**Not verified:** any real call, share, projector or Remote Desktop; the real overlay window in a capture; hover labels
on the real overlay; Teams' and Meet's own capture method.
