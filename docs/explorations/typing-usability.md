# Typing to Swift: why it's hard to use, and what to change

**Status:** 2026-11-26: the owner said "yes, build all the fixes" and §6's recommended defaults hold (Ctrl+Alt+T; a second press closes and keeps the words; a click elsewhere still closes; tap-to-type not built). Steps 1-8 of §5 are built on `claude/typing-fixes-ed9469` (§9 says what, and what only the real PC can show). Steps 9 and 10 are not.
The owner's words (2026-11-25): "I may press the hotkey but it might not respond on the first go, and am I supposed
to press it or hold it".

Every Swift document tells you to press Ctrl+Alt+Space. **On this PC that key belongs to another app, and your
`config.yaml` sets typing to Ctrl+Space.** That alone would look like "it doesn't respond". Behind it are real faults.

**How this was checked.** "Proven" means reproduced: on this PC, or by running the overlay's real `main.ts`
(`overlay/tests/typing-usability.test.ts`, and by hand in the dev harness). "Read" means the code says so and nothing
was run. "Unproven" means a guess worth checking.

## 1. The short answer

**Press it once and let go.** Holding does nothing extra. You couldn't have known: two of Swift's keys are pressed, one
is held, and two of the three differ only by Shift.

| Key (yours) | What it does | Gesture | Pressed again |
|---|---|---|---|
| Ctrl+**Shift**+Space | talk | **hold** while speaking | starts again; a short tap says "Hold to talk" |
| Ctrl+Space | text box | **press** | **closes** the box |
| Ctrl+Alt+Enter | Tab and Enter on the card's buttons | **press** | nothing; with no card on screen, the first press does nothing either |

So yes, the three gestures explain the confusion. The tap message teaches "hold" for a key one Shift away.

## 2. What goes wrong, most often felt first

The order is a judgement: hotkey presses aren't logged, so nothing counts them.

| # | What you'd feel | Cause | How sure |
|---|---|---|---|
| 1 | The key in the instructions does nothing, or opens another app | Ctrl+Alt+Space is the default, and what the owner checks name (eight times). Another app has it. Your own key is Ctrl+Space; Ctrl+Alt+Space is in your file as the debug key, switched off | **Proven** on this PC (TYPE-01): with Swift closed, Windows refused that key as already registered, twice. Ctrl+Space was free. Which app: unproven (perhaps the Claude app's quick entry). The README already says this key was taken on the laptop; typing was then given it |
| 2 | The first press seems dead; a second press and the box flashes or never comes | Each press builds a new window from nothing, and nothing on screen changes meanwhile. The second press means "close", so the box shuts as it appears | Closing: **proven** (TYPE-02). How long the wait is: **not measured**. The page alone took about 100 ms in the harness, and the window is built before that |
| 3 | The first letters go missing | The new window takes the keyboard before the text field exists in it | Read (TYPE-06). Not measured |
| 4 | Words you already sent are in the box again, **or** words you hadn't sent are gone | Swift learns an unsent box's words only when its window reports losing the keyboard. Closed by the hotkey, the words are kept only if the dying window reports. Closed by Enter, the same report brings the sent words back | If it reports, **proven** (TYPE-03). If it doesn't, read. One of the two must happen; only the real PC shows which |
| 5 | You type, press Enter, and nothing ever happens | While Swift is reconnecting, the box closes, the words are thrown away and nothing says so. Talking in the same moment does say so | **Proven** (TYPE-04) |
| 6 | The box is there but typing goes to the other app | Windows may refuse to hand over the keyboard. The window library then sends a fake Alt tap to the app in front and tries again, so that app's menu may open. The box can't tell, so the next press **closes** it instead of taking the keyboard | Read in the library (TYPE-07). Whether it happens here: unproven. Check 414 has no result yet |
| 7 | You don't know what Enter will do | Over a question it says "Follows “…”", though Enter **answers** it. Over a working request it says only "Enter sends". Esc isn't mentioned. With card buttons to reach, it doesn't mention Tab (check 394 expects it to) | **Proven** in the harness (TYPE-08) |
| 8 | "The typing shortcut isn't working" shows once and fades | A passing notice at start-up, hidden if the talk key failed too. The key isn't tried again until Swift reconnects | Read (TYPE-09) |
| 9 | Pressed twice before it works | The box's window died without reporting, and Swift still thinks it's open (HA-UI-06). After the overlay page reloads, a box left open isn't given the keyboard | The first: **proven** that the press is wasted (HA-UI-06's test), not how often a window dies so. The second: read. Both rare |
| 10 | Sent twice | Enter pressed twice before the window goes sends twice | **Proven** (TYPE-05). Rare. The A7-01 fix stops a *held* Enter, not two presses |
| 11 | The overlay freezes until Swift restarts | While registering a key, Swift holds a lock and waits for the main thread. A hotkey arriving in that instant makes the main thread wait for the same lock | Read (TYPE-10). Never seen. Very rare, but the worst |

**Checked and not a cause:**

- *Holding the key repeats it.* Windows is asked not to repeat (`MOD_NOREPEAT`).
- *Cards, the reader or the stack take the box's keyboard.* They open without focus. A click in another app closes the
  box and keeps the words, as designed.
- *Esc is taken while the box is open.* Swift hands Esc back while it's open.
- *A window that failed to open is never retried* (O-03). It is retried after a second now, and its test passes, though
  the register still calls it open. A press within that second still closes it (row 2).

**How much typing is used.** `swift.log` has 12 "typed" lines since 23 October. Five are 13 letters long, some seconds
apart, on 18 November: that fits clicks on the "Show me again" chip, which are logged as typing (not proven; the log
holds no words). So about 7 real ones, against about 940 finished requests. The last, on 25 November, worked.

## 3. What the box is like now

Opened in the dev harness: a 512-wide dark bar, blue edge, a keyboard icon, "Type to Swift", and "Enter sends". The code
opens it where the cards appear, clear of the card. Over a card needing your OK it turns amber: "Typing can't approve.
Enter sends this as a change." It looks finished. What's poor is getting to it and knowing what it will do.

**After Enter** the box closes and the request starts on a card, as when spoken. During work, words Swift can't place get
a hint ("Heard “…”") instead of starting anything.

**How you'd learn the key:** a question's footer ("Or type Ctrl+Space") and the tray menu. Nothing else: "Swift is
ready" and the tray tooltip name only the talk key.

**A click on the orb already opens the box** (your decision, 18 November), and so does the tray's "Type to Swift". The
click is easier to find and has no key clash. It can't close the box, and nothing says it's there.

**What the harness can't prove:** it has no pane windows. A browser prompt stands in for the box, or the box's page is
opened as a normal tab. So: real opening time, keyboard hand-over, the dying window's report, the hotkeys themselves and
several monitors are all outside it.

## 4. Recommended design

1. **Press, never hold.** A held press counts as one press. Say it wherever the key is shown: "Press Ctrl+Space to type".
2. **Feedback at once.** The orb says "Type…" the moment the key arrives, before any window exists.
3. **A second press never loses anything.**
   - still opening: ignored;
   - open without the keyboard: takes the keyboard;
   - open with the keyboard: closes and keeps the words.
4. **Where it opens:** unchanged (where the answer will appear, or where you last dragged it).
5. **How it closes:** Esc, Enter, a second press, a click elsewhere. Unsent words are always kept; sent ones never return.
   The box tells Swift its words as they change, so nothing depends on a dying window.
6. **Enter that can't be delivered** keeps the box open with the words and says "Reconnecting. Your words are kept."
7. **The box says what Enter does:** "answers “Which day?”", "tells the request that's working", "sends a change",
   "sends". Also "Esc closes", and "Tab: card buttons" when there are some.
8. **Click the orb** is the way in that needs no memory. Hover text: "Click to type, or press Ctrl+Space".
9. **One key for the box.** The A7-01 fix makes Ctrl+Alt+Enter open the box on the text, which is what the typing key
   does. Tab reaches the buttons either way, so the second key can go.
10. **Typed words never approve.** Unchanged. Tab then Enter stays a press of the card's own button.

## 5. Fixes, smallest first

Each is its own commit.

| Step | Fix | Closes | Test it needs |
|---|---|---|---|
| 1 | **The key:** new default in `settings.py`, `config.example.yaml` and ADR-015; the checks say "the typing hotkey"; README line | TYPE-01 | settings test for the default; owner check A |
| 2 | A second press while opening is ignored (`main.ts`) | TYPE-02 | drop `todo` on TYPE-02 |
| 3 | `type-send` acts only on an open box; a late `type-close` is ignored; the box sends its words as they change; a failed send keeps them and says so | TYPE-03, 04, 05 | drop their `todo`s; add one: words survive a close by hotkey with no report from the window |
| 4 | The orb says "Type…" on the press | half of TYPE-06 | overlay test: the capsule changed before `open_pane` answers |
| 5 | The box's words: what Enter does, Esc, Tab, "Press … to type" | TYPE-08 | overlay test and harness state for each; seam scenario for a question |
| 6 | The lock is let go before registering (`lib.rs` `register`, `unregister`) | TYPE-10 | Rust test: the lock is free while the registrar runs |
| 7 | `open_pane` on a live box takes the keyboard; on a stale entry it opens a new one. The time from key to drawn box is logged | TYPE-07, HA-UI-06 | Rust test of that choice; `focus.test.ts` (it counts focus calls). **Focus rule: independent review** |
| 8 | A key that can't be registered stays in the tray menu ("Ctrl+Space: used by another app") and is tried again each minute | TYPE-09 | overlay test |
| 9 | Remove `hotkeys.card` (decision 3), after the A7-01 fix merges | the three gestures | `focus.test.ts`; `action-authority.md` §5; check 429 rewritten. **Independent review** |
| 10 | *Only if check C shows a wait over about 300 ms:* keep one hidden box window and show it | rest of TYPE-06 | Rust and live. `lib.rs` warns that the window library hides such windows again |

Steps 1–4 remove most of what you'd feel. `claude/fix-a7-01-1876d9` edits the same lines in `main.ts` and `pane.ts`, so
it should merge first.

**For the calls mode** (`calls-direction.md` on `claude/determined-feistel-808db2`): steps 1–5 and 7 come first. That study
also found that a typed request's question is put away while listening is paused; it is that plan's step 2, not repeated here.

## 6. Decisions for the owner

| # | Decision | Recommended |
|---|---|---|
| 1 | Which key opens the box? Ctrl+Space is also "suggest" in VS Code and "select column" in Excel, and Swift takes it from both. Ctrl+Alt+T was free when tried | **Ctrl+Alt+T** as the default; your own file changes only if you want |
| 2 | Second press with the box in front: close, or do nothing? | **Close, words kept** (it closes now) |
| 3 | Drop Ctrl+Alt+Enter, so one key opens the box and Tab reaches the card? | **Yes** |
| 4 | Tap the talk key to type, hold it to talk (one key to remember)? A too-short "hold" would then take your keyboard | **Not now**; look again after steps 1–5 |
| 5 | Should a click elsewhere close the box? Keeping it open lets you look something up, but it stays over your work | **Keep closing**, words kept |
| 6 | Start with steps 1–4? | **Yes**, then 5–7, before the calls mode |

## 7. Owner checks only the real PC can answer

Not in `owner-checks.md` yet: a test campaign takes no new checks (strategy §4.1). They need Swift as it is today.

- **A. The key.** With Swift running, press Ctrl+Space, then Ctrl+Alt+Space. *Expected:* the first opens the box; the
  second opens something else, or nothing. Say what. In VS Code, does Ctrl+Space open Swift instead of suggestions?
- **B. Where typing goes.** Check 414 as written, with Ctrl+Space. Does the other app's menu light up (letters over
  Word's ribbon)?
- **C. How long.** Film the screen with a phone and press once, five times: how long from key to box? Type at once each
  time: are first letters missing?
- **D. Unsent words.** Open, type "abc", press the key, press it again. Is "abc" there?
- **E. Sent words.** Type "what time is it", press Enter, press the key again. Is the box empty? (Today one of D and E
  should fail.)
- **F. The click.** Click the orb while in another app, and type. Is it easier than the key?
- **G. Second monitor.** With the pointer on the other monitor, press the key. Where does the box open?

## 8. Not checked

The real box window (Swift wasn't running, and no window was opened on the owner's screen); which app owns
Ctrl+Alt+Space; the other PC's keys; the freeze in row 11; touch and screen readers.

## 9. What was built (2026-11-26, branch `claude/typing-fixes-ed9469`)

One commit per step, each labelled as `reliability.md` §3 asks.

| Step | Commit says | Label | Findings |
|---|---|---|---|
| 1 | Default key Ctrl+Alt+T (settings, example config, ADR-015 §10, README, harness); the owner checks say "the typing hotkey" | root (for the default) | TYPE-01 |
| 2 | A press while the window is opening is ignored | root | TYPE-02 |
| 3 | `type-send` needs an open box; a late `type-close` is ignored; the box sends `type-draft` as its words change; a failed send keeps the box and says "Reconnecting. Your words are kept." | root | TYPE-03, 04, 05 |
| 4 | The orb says "Type…" from the press | partial: the wait for the window is not shortened | TYPE-06 |
| 5 | The box's words come from `typehint.ts`: answers / tells it / sends a change / sends; "Esc closes"; "Tab: card buttons"; a question's footer says "Or press <key> to type" | root | TYPE-08 |
| 6 | The Hotkeys lock is let go before the plugin is called (`ShortcutHost`, Rust test) | root | TYPE-10 |
| 7 | An open box that hasn't said it has the keyboard takes it on the next press; a register entry with no window opens a new one; key-to-page time logged. **Focus rule: needs an independent review** | partial for TYPE-07 (cause only read), root for HA-UI-06 | TYPE-07, HA-UI-06 |
| 8 | A taken typing key stays in the tray ("…: used by another app") and is tried again each minute | root | TYPE-09 |

**Not built:** step 9 (remove `hotkeys.card`) waits for the A7-01 fix on `claude/fix-a7-01-1876d9` to reach `main`. Step 10
(a hidden window kept ready) waits for check C below. The box still closes on a click elsewhere, by design.

**Differences from §4 worth knowing.** A second press with the box open and the keyboard *not* reported takes the keyboard
(it does not close); with the keyboard it closes and keeps the words. If the keyboard report never comes (it should: the
window sends `type-focus` when it takes focus), the first extra press asks for it and the next closes. The
"Press … to type" wording is built only in a question's footer; the tray and orb hover texts still name the key as before.

**Proposed owner checks (not in `owner-checks.md`: a test campaign takes no new checks).** A to G above, plus:

- **H. The new key.** With Swift running, press Ctrl+Alt+T. *Expected:* the box opens at once and the orb says "Type…".
  Type "what time is it" and press Enter. *Expected:* it answers; press the key again: the box is empty.
- **I. Press twice.** Press the key twice quickly. *Expected:* one box, not a flash and nothing. Then press it once
  more with the box in front: it closes; press again: your unsent words are back.
- **J. The box's words.** Ask something that makes Swift ask a question, press the key. *Expected:* "Enter answers …".
  During a long request: "Enter tells the request that's working". Over a card with buttons: "Tab: card buttons".
- **K. A taken key.** Start another app that holds Ctrl+Alt+T (or set `hotkeys.type` in a copy of `config.yaml` to a key
  you know is taken). *Expected:* the tray menu says "used by another app"; close the other app, wait a minute: the key works.
- **L. Time.** After a few presses, open the overlay log: lines "typing box up N ms after the key". Say the usual N.
  Over about 300 ms, step 10 is worth building.

**What only the real PC shows:** whether the `type-focus` report arrives on a real window (check B, I); the real
hand-over of the keyboard and the fake Alt tap; whether the freeze in TYPE-10 ever happened; how the 512 px box looks
with the longer hint line (Esc and Tab text) and a long question; the wait the owner feels (check C, L).
