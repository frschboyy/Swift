# Cards that make room: visibility states and workspace awareness

- **Status:** exploration, 2026-11-29. Nothing here is built. Francis answered §11's eight questions on 2026-11-29 (§11a); no code until he agrees to start stage 0.
- **Brief:** Francis, 2026-11-29: cards block a movie, his work and normal use of the PC. His direction is in §1.
- **ADR draft:** [`ADR-023-cards-that-make-room.md`](../decisions/ADR-023-cards-that-make-room.md) (Proposed). It amends ADR-015 §3.3 and §9, ADR-018 §2 and §5, and ADR-014 §3 (the Busy state).
- **Read with:** ADR-014 (presence), ADR-015 (windows, countdowns, the stack), ADR-017 (the capsule), ADR-018 (the Deck), ADR-019 §11 (pins, History, Expand), [`action-authority.md`](../product/action-authority.md).

Francis's principle for this work: **"Swift should adapt to the user's workspace, not make the user adapt to Swift's interface."**
The constraint: no card takes up screen space just because it exists. The caution: don't solve this by hiding everything. Swift being visible is part of the experience, so it should be easy to reach without getting in the way.

## 1. Francis's direction (summarised)

1. **Four visibility states:** Active, Minimized, Parked and Hidden. Minimizing never loses a card or its progress.
2. **Workspace awareness:** watching, working, gaming or presenting, and an idle desktop each get their own behaviour. Swift reads only basic window and input signals, inside strict privacy limits.
3. **Notifications are separate from interactive cards:** an indicator, a notice he can expand, and a full card only when he asks or Swift needs him to act.
4. **A visibility setting:** Adaptive (the default), Minimal or Visible.
5. **The bottom-right stack becomes a compact launcher:** collapsed by default and opened only on purpose. It never opens a card just because a task started, keeps both unfinished and finished work, and can reopen any of it.

## 2. What the code does today, and why it gets in the way

Read from the code on 2026-11-29, not from the ADRs.

| What | Where | Why it gets in the way |
|---|---|---|
| A request's answer or error comes to the front when it finishes, even one that finished behind another card | `TAKES_FRONT = {"result", "error"}`, `session.py:387`, used at `:1016`; ADR-018 §4.1 | A background research answer lands over whatever Francis is doing |
| A due timer or reminder shows its card as soon as nothing is in front of it | `Session.notify_due`, `_due_blocked`, `_kick_due` (`session.py` ~3688) | It doesn't check what Francis is doing, only what Swift is showing |
| A working card stays full size for 30 s, then shrinks to one line | `shrinkWorking`, `overlay/src/main.ts:1250`; ADR-015 §3.3 | That's 30 s of a full card over his work for something he can't act on |
| The default anchor is bottom centre | `Anchor::default`, `overlay/src-tauri/src/placement.rs:34` | It covers subtitles, a video's playback controls and the middle of the taskbar |
| Smart placement moves the overlay only away from the text caret, and only up or down | `choose_anchor`, `placement.rs:188` | It knows nothing about video, a full-screen window or a second monitor |
| The Deck's edges show behind any card | `overlay/src/deck.ts` | More height used, even when he only asked one thing |
| The stack is in the bottom corner, with pins on a shelf above it | ADR-015 §9, ADR-019 §11 | Compressed, it takes about 300 × 72 px, plus the shelf, all the time |
| `explore.hold_during_calls` holds only OK cards, speech and due notices | `Session.hold_cards` (`session.py:4303`), `calls.py` | Answers, working cards and edges still show |
| "Presenting" means `SHQueryUserNotificationState` is BUSY, D3D full screen or presentation mode | `calls.WindowsProbe._presenting` | A maximised or windowed movie, or one on another monitor, doesn't count |
| The call hold counts the owner as away | `hold_cards` sets `self._away`; `began` calls `dialogue.forget()` and `_away_questions()` | On a call or watching a film Francis is still here. Treating him as away clears what was said and stops due speech "to an empty room" |
| Nothing detects working, watching or gaming | | |

What already exists and can be reused:

- **Idle time:** `GetLastInputInfo` in `presence.py`, polled every 2 s.
- **Whether the front window is full screen:** `win::foreground_fullscreen` (`win.rs:196`), read only, used by `follow.rs` (A13).
- **Which apps hold the microphone:** `calls.WindowsProbe` (ConsentStore plus process names).
- **The text caret's position:** `win::caret_pos`.
- **What the overlay drew:** `drawn.Drawn`, the `screen` acknowledgement after each frame. It is the one owner of "this OK card is on screen" (`seen`) and "this question is on screen" (`ask`).
- **Holding a card off screen while its countdown stops:** `Attention.set_held`, the `confirm.hold` message, and the stack's `held` reason.
- **Setting a card aside:** "Later" (`_skip_card`), and Swift's question's "Answer later" (it is parked).
- **The stack, pins and History** as backend lists sent to the overlay (`stack`, `history` messages; `recent.Gone`).
- **`comtypes` is already a dependency**, so Core Audio's audio sessions can be read without adding a package (§5.2).

## 3. The idea in one paragraph

Swift keeps one picture of **what Francis is doing** (the workspace context: free, working, immersive or sharing) next to the presence state it already has (here, idle, away). The **backend** decides which state each card is in, using the context, his visibility setting and the card's kind. Anything that can take a yes moves between states only on the backend's say, using the hold Swift already has, so a card that isn't shown can't be approved. The **overlay** decides only where things go and how they look, and reports facts back. Everything that isn't Active lives in **one launcher**: a small pill in the corner that opens into "Needs you", "Running", "Ready", "Pinned" and a link to History. An **indicator** on the orb says that something is there without showing what.

## 4. The state model

### 4.1 Four states, one meaning each

| State | What Francis sees | Takes a yes? | Countdown | Where it lives |
|---|---|---|---|---|
| **Active** | The full card, growing out of the orb | Yes, if it's an OK card or a question, on the usual rules | Runs (ADR-015 §4.2) | The main window |
| **Minimized** | A one-line pill next to the orb: icon, short title, state ("Researching · 1:12", "Ready", "Needs your OK") | **No.** The pill has no Approve or Yes; clicking it makes the card Active | Paused | The main window, beside the orb |
| **Parked** | A row in the open launcher | No | Paused | The launcher (the stack's pane) |
| **Hidden** | Nothing, or a dot on the orb at most. It is still reachable from the launcher, the tray, "what's waiting?" and the hotkey | No | Paused | Backend only |

- **Nothing is lost by changing state.** Every state is the same request record: its words, steps, artifacts, card and time left. The backend replays the card when it becomes Active again (ADR-015 §4.1), so the overlay never has to remember a card it hid.
- **At most one card is Active,** as now (ADR-013 §5.2).
- **At most three pills.** A fourth means the oldest becomes Parked. Pills sit on the side of the orb away from the screen edge and never on top of the Active card.
- **Minimized and Parked are the same backend state ("aside") drawn in two places.** For an OK card or a question, that state already exists: it is "Later" (`_aside`) or "Answer later" (parked, reason `asked`). Minimized adds only a pill next to the orb for things set aside in the last few minutes, so Francis doesn't have to open the launcher to get back to what he was just doing.

### 4.2 Each kind of card

"Approvable" means it can take a yes: an OK card (levels 2 and 3), Swift's question (level 1), the correction offer, or the workflow offer.

| Kind | Approvable? | Starts as | Moves to Minimized | Moves to Parked | Moves to Hidden | Back to Active |
|---|---|---|---|---|---|---|
| **Answer** to a request Francis just made | Only if it asks a question (then it follows the Question row) | Active, unless the context says otherwise (§6) | Its × or Minimize, or after its reading time | 2 min after it's minimized; it goes to Ready (unread) or History (read) | Never by itself | Clicking its pill or row, or "show me that again" |
| **Answer** that finished behind another card, or while Francis was immersed | No | **Minimized** ("Ready"), or Parked if three pills are already showing | | After 10 min without being opened | | Click, "what's ready?", or when the screen is free and the context is Free (§6) |
| **Working card** | No | Active for 3 s ("Got it: …"), then Minimized | After 3 s, or at once when the context isn't Free | When it's been running 2 min with no pointer on it | Never while running | Clicking its pill, "show me", Watch |
| **OK card** (levels 2 and 3) | **Yes** | Active if the context allows (§6); otherwise **held**: Parked with an amber indicator | "Later" (exists), or the context changing (backend) | It waits there; it gives up after 12 h as now | Never: an OK waiting always shows amber on the orb | A click on its row or pill, the hotkey and "show it", or the context becoming Free |
| **Swift's question** (level 1) | **Yes** | Active if the context allows; otherwise parked at once (reason `asked`, exists) | "Answer later" (exists) | Its reply window ends (exists) | Never | Same as an OK card |
| **Notice** (a timer or reminder due, a sign-in that expired, "Done", an error behind) | Only "Done" and "+5 min" on a timer, which are clicks on Swift's own buttons and reversible | An **indicator**, a **notice** or a card, by tier (§7) | The notice folds into its pill after 6 s | A notice that's never opened, after 10 min | An indicator for something already seen | Clicking it or its row |
| **Edges behind the card** (the Deck) | No | Shown only while a card is Active and the context is Free; otherwise counted on the orb ("2 running") | | | When no card is Active | When a card is Active and the context is Free |
| **The launcher** (today's stack) | Its rows aren't; opening a row makes that card Active | Collapsed: a small pill in the corner | | | When the context is Immersive or Sharing, or the setting is Minimal and nothing needs an OK | A deliberate open (§8) |

### 4.3 What moves a card

Only these things change a card's state. They're in priority order, and later ones never override earlier ones.

1. **Francis does something:** clicks, Minimize, Later, ×, opens the launcher, the hotkey, or says "show me", "what's waiting?", "hide that". This always wins, in every context and setting.
2. **Presence** (away, locked, paused): the existing hold (ADR-014 §4).
3. **The workspace context** changing (§5), after it has held steady for a short while (hysteresis).
4. **Timers:** reading time, the 3 s working collapse, the 2 and 10 min moves to Parked.

Two further rules:

- **Nothing moves under the pointer.** A card with the pointer on it, or with Read more or Expand open, doesn't change state because of rules 3 or 4. For a card that isn't approvable, the overlay can know this alone. For an approvable card, the backend must know it; that is ADR-018 Step 2's "busy" signal, and it waits for review item g (§10). Until then, an approvable card that is Active stays Active under rules 3 and 4. Only Francis, presence or a call takes it away.
- **Something new never takes the Active slot from an Active card,** except an OK card or question for the request Francis is speaking to right now (ADR-018 §4.1). An answer that finishes behind doesn't take the front any more (a change to `TAKES_FRONT` for requests behind).

## 5. The workspace context: what Swift detects and what it reads

### 5.1 Four contexts, per monitor

| Context | Means | Signals (all already available on Windows, no new permissions) |
|---|---|---|
| **Free** | The desktop, or a normal window, with no recent typing | No keyboard input for 2 min, and not Immersive. Or the front window is the desktop (`Progman`/`WorkerW`) |
| **Working** | Francis is using an app | Keyboard input in the last 60 s, and the front window isn't Immersive |
| **Immersive** | Watching or playing: a film, a game, anything full screen | The front window covers its whole monitor (`foreground_fullscreen`, exists). **Or** it covers at least 80 % of its monitor's work area, its process has an audio session playing (Core Audio, §5.2), and there's been no keyboard input for 20 s. **Or** `SHQueryUserNotificationState` says D3D full screen |
| **Sharing** | Others may see or hear: a call or a presentation | A call app holding the microphone (`calls.mic_call`, exists), or presentation mode or BUSY (exists) |

- **Immersive applies only to that window's monitor.** A film on monitor 2 makes monitor 2 Immersive. If Francis works on monitor 1, Swift goes on monitor 1 (A13's `follow_monitor` already moves the orb between monitors).
- **Gaming and watching aren't told apart,** because they behave the same: nothing over the window, summon-only. That also means Swift never has to know which app is a game.
- **Hysteresis:** a context must hold for 5 s before it takes effect, and Immersive must be gone for 10 s before it ends. That way alt-tabbing out of a film for a second doesn't flood the screen with what was held.
- **A doubtful reading favours the quieter context** (as `calls.py` does: holding is safe, showing isn't). It never favours a looser approval, because contexts never change approval levels (§9).
- **One owner:** the backend's `PresenceMonitor` poll, with a new small module `workspace.py` beside `calls.py`. The Rust fullscreen check stays the overlay's own for placement only. Two owners of "what is Francis doing" would be a bug (`ownership.md`), so the backend sends the context to the overlay in the `presence` message it already sends.

### 5.2 What Swift reads, and the privacy limits

| Reads | Why | Kept? |
|---|---|---|
| The front window's handle, rectangle, and its monitor's rectangle and work area | Full screen or nearly | No: compared, then dropped |
| The front window's class name, only to recognise the desktop (`Progman`, `WorkerW`) | Free | No |
| Seconds since the last keyboard or mouse input (exists) | Working, Free, Immersive | No |
| Whether the front window's process has an **active** audio session (Core Audio `IAudioSessionManager2` → session state and process id, through `comtypes`) | A windowed film | No |
| Which call apps hold the microphone (exists) | Sharing | No |
| `SHQueryUserNotificationState` (exists) | Sharing, Immersive | No |

**Never read:** window titles, the app's content, URLs, screenshots, UI Automation trees, media titles or artists (Windows' media session would offer them, which is a reason not to use it), and keystrokes (only the time of the last input). Process names are compared with the call apps list in memory, as `calls.py` already does, and are never logged or stored.

**What's logged:** `swift.log` gets `workspace | context=immersive monitor=2 reason=fullscreen` when the context changes: structure, no content, as the log rule requires. The interaction log gets nothing new. Nothing leaves the PC.

**Cost:** one more check on the existing 2 s poll. The audio-session read happens only when the front window is large and there's been no input for 20 s, so it is skipped while Francis types. The spike in stage 0 measures it.

**Off switch:** the Visible setting doesn't run detection at all, except the full-screen check, if Francis wants that kept (§11, Q4).

### 5.3 What's known and what isn't

- **Unproven:** whether a browser playing a film in a maximised window shows up as an active audio session that belongs to the front window's process. Chrome and Edge play audio from a separate audio process, not the window's own. The spike must check whether matching on the browser's process tree is enough.
- **Unproven:** whether Netflix's or a DRM player's full screen counts as `foreground_fullscreen` (it should; it's a window rectangle).
- **Known limit:** a film paused with no sound looks like a large window with no input, so it is Free after 2 min. That's acceptable: Swift then shows more, but still never over the window while it is full screen.

## 6. What each context does

Rows are the kinds of thing Swift shows; columns are the contexts. "Asked" means a request Francis made in the last 2 min, by hotkey, wake phrase or typing.

| | Free | Working | Immersive | Sharing |
|---|---|---|---|---|
| Answer to a request he asked | Active | Active, compact, placed away from the caret and the front window's centre (§8.2) | Active on another monitor if there is one; otherwise compact at the top corner on the orb's side, never over the window's middle third. Its reading time is as usual | Active (he asked) |
| Answer finished behind, or not asked | Comes forward when the screen is free (replaces the 20 s "Ready" edge; ADR-018 Step 2's "Ready answers") | Minimized pill "Ready" | Indicator only | Indicator only |
| Working card | 3 s, then pill | Pill at once after "Got it" | Indicator (spinner dot) | Indicator |
| OK card for the request he's speaking to now | Active | Active | Active (he asked) | Active (he asked) |
| OK card or question from a request behind | Active when the front is free | Pill with amber, "Needs your OK" | **Held:** amber dot on the orb and a row in the launcher, plus a soft chime and a short notice pill in the top-right corner that goes after 7 s (Francis, Q4). The pill has no Approve; a click on it opens the card | Held, as `hold_during_calls` does today |
| Timer or alarm due (his own) | Card with Done and +5 min | Notice (one line, Done and +5 min) | Chime, and a one-line notice in the window's top corner on the orb's side, clear of its middle third and its bottom 20 % (Francis, Q3) | Chime off, notice held until the call ends |
| Reminder, sign-in expired, error behind | Notice | Notice | Indicator | Indicator |
| Edges behind the card | Shown | Count on the orb | Hidden | Hidden |
| Launcher | Collapsed pill | Collapsed pill | Hidden (the orb's indicator stays) | Hidden |
| Speech (if replies aren't "never") | As set | As set | Off, except what he asked by voice | Off (exists) |
| Hands-free listening | On | On | On | Off (ADR-014 §3.2 Busy) |

- **Leaving Immersive or Sharing** releases what was held, **one at a time**, oldest OK card first. Swift shows the first as a card if the context is now Free, or a pill if Working, and the rest wait in the launcher. A "While you were watching: 1 needs your OK, 2 ready" notice sums them up, as ADR-014 §4 plans for coming back from away.
- **Idle** (Free with no input for 10 min, presence `idle`): Swift may bring forward Ready answers and show the summary notice. It still never shows two cards at once.
- **Summoning** (the hotkey, the wake phrase, typing, an answer) lifts the hold until the next film or game (stage 2, `Lifecycle.owner_here`). It was "for that request until it ends"; until the next film is simpler and errs on showing to an owner who just talked to Swift.

## 7. Notifications: three tiers

| Tier | What it is | Has buttons? | Takes a yes? | Sound |
|---|---|---|---|---|
| **Indicator** | A dot or count on the orb (amber only when an OK or question waits: ADR-018 rule 6), and the badge on the launcher | No | No | No |
| **Notice** | One line near the orb (in Immersive, in the top corner): icon, a few words, and an expand chevron. After 6 s it folds into a pill (in Immersive it goes after 7 s). Expanding it opens the full card | Only reversible clicks on Swift's own buttons: Open, Dismiss, and Done or +5 min on a timer | **Never.** A notice that an OK waits ("Needs your OK: …") only points to the card: its click opens the card Active, and the approval is a second click on the card's own Approve | A due timer or alarm; a soft chime for an OK waiting while Immersive |
| **Card** | The full card (Active) | All of its own | On the usual rules | As now |

- **A notice never stands in for an OK card.** An OK card that can't be Active is held: an indicator, a launcher row, and (while Immersive) a 7 s notice that points to it. This keeps "level 3 gets its own card" literal: the only place an Approve button ever appears is the card itself.
- **The tier is the backend's choice**, by kind and context (§6). The overlay only draws it.

## 8. The launcher and placement

### 8.1 The launcher (today's stack, pins shelf and Ready edges, merged)

- **Collapsed** (the default, and after every use): one pill in the bottom-right corner, about 120 × 36 px, with the orb's icon and a count. The count is neutral, or amber when an OK or question waits. It replaces the compressed stack (about 300 × 72) **and** the pins shelf.
- **Opened only on purpose:** a single click on it (Francis, Q5; it was a double-click under ADR-015 §9), "what's waiting?", or the tray. It never opens by itself, and a new task never opens it.
- **Open:** one panel growing upwards, in this order:
  1. **Needs you:** OK cards and questions, oldest first, amber;
  2. **Running:** working requests, with their elapsed time;
  3. **Ready:** finished answers not yet opened;
  4. **Pinned:** as the shelf today;
  5. **History…:** a link that opens the sidebar (ADR-019 §11).
- **Each row:** Open (makes it Active) and Cancel (asks "Cancel?" in place; ADR-018 §6a). Opening a row closes the launcher.
- **Folds** on a click outside (exists: `watch_outside`), Esc, or opening a row.
- **Hidden** in Immersive and Sharing, and in Minimal when nothing needs an OK. The orb's indicator and the hotkey still reach it.
- **Backend:** today's `stack` message gains the Running and Ready rows. The launcher stays a pane (`pane-stack`). This mostly merges things: the pins shelf and the 20 s Ready edges go away.

### 8.2 Placement

- **Today's default, bottom centre, covers subtitles and player controls.** The proposal is a **home** in the bottom-right, with the orb just above the launcher. Cards grow up and to the left from there, and pills sit to the left of the orb. All of Swift is then in one corner, the one Windows already uses for notifications. Francis's own chosen anchor still wins; this changes only the default for a fresh `overlay.json` (§11, Q1).
- **Never over an Immersive window.** If another monitor is Free or Working, cards go there (as `follow_monitor`). If not, an Active card goes in the top corner on the orb's side, at most 400 px wide, clear of the window's middle third and its bottom 20 % (subtitles and controls).
- **Working:** smart placement already flips away from the caret. Add one more rule: a compact answer never covers the front window's centre. It goes to the anchor's side of the work area.
- **Placement is the overlay's job** (Rust `placement.rs`, with tests), from the context the backend sends plus geometry it already reads. It doesn't affect whether anything can be approved.

## 9. How every approval rule still holds

The rule this design rests on: **the backend decides what is on screen and in front, and anything that can take a yes changes state only through the backend.** The overlay can minimize, move or hide only things that can't take a yes.

| Rule (`CLAUDE.md`) | How it holds |
|---|---|
| Nothing approves unless the thing is on screen and in front | Only an **Active** card is in front. Minimized, Parked and Hidden OK cards are held through the existing path (`Attention.set_held`, `drawn.hide`, `confirm.hold held=true`), so `onscreen.card` and `intake.approves(in_front=…)` refuse them. A pill and a launcher row have no Approve or Yes button |
| The backend decides what counts as on screen | The context is the backend's (§5.1), and so is each approvable card's state. The overlay's `screen` acknowledgement (`Drawn`) still confirms the Active card was drawn before a voice yes counts (`said_at < seen_at` refuses a yes said before it appeared) |
| A card that isn't shown can't be approved | Held cards aren't sent as cards, only as stack rows. A click on a row only opens it (makes it Active), then the next click on Approve approves. That's the same two steps as a refused click today (action-authority §5, check 430) |
| Level 3 gets its own card | An OK card is never a notice, never a pill with an Approve button, and never part of a summary. Opening one from the launcher shows it alone as Active. A summary notice ("1 needs your OK") only counts it |
| Paying: a gesture only | Unchanged. Contexts and settings never change `intake.APPROVES` |
| Typed words never approve | Unchanged. Typing "show it" may open a held card (a reversible display change); it never approves |
| No hands-free listening while locked, away or paused | Unchanged. Sharing turns the wake phrase off (ADR-014 §3.2 Busy). Immersive keeps it on, because Francis is here |
| Nothing heard over Swift's own voice is a yes | Unchanged. Immersive and Sharing turn speech down, never up |
| A countdown never answers for him | Not Active means paused (ADR-015 §4.2). It gives up after 12 h into the stack, as now |
| An approval covers exactly what its card showed | Unchanged. The gateway's digest binding doesn't depend on placement. A card that comes back is replayed in full, not from what the overlay remembered |
| Swift's guess | Unchanged. A guess is a level 1 question, so it follows the Question row and is held when it can't be Active. Its "only from a request the owner started" rule doesn't change |
| "Ask me about everything", learned trust | Untouched: no context or setting lowers or raises a level |
| `intake.approves` is the one decider | It stays so. Nothing in this design calls it differently. The new input is only `in_front`, which already exists |
| Swift speaks as itself | Notices and the launcher use Swift's words, never the provider's |
| Logs hold no content | Context changes log the context name, monitor number and reason code only (§5.2) |

**One rule needs care when building, and must be reviewed by someone other than its author:** separating the workspace hold from "away" (stage 2). Today a call sets `_away`, which also makes `onscreen.card` refuse everything, so the call hold is safe by accident of being "away". The new hold must keep the refusal (`onscreen.card` must check the held state, not `_away` alone) while not clearing the dialogue or silencing a due timer. A test must fail with the guard removed.

## 10. ADR-018 Step 2 and review item g

**What g is:** one versioned screen snapshot (`front`, ordered `behind`, `stack`) with an acknowledgement of the version drawn, which the backend's `_open_confirm` and `_on_screen` then read (ADR-018 §5; handoff §4 g). Half of it is built: `drawn.Drawn` and its `screen` acknowledgement, and one clock for a countdown. The versioned snapshot isn't.

**Why Step 2 needs it:** Step 2 keeps a due OK card **drawn on screen**, as an amber edge, while it isn't approvable, and lets the **overlay** report "busy" (the pointer on the card) so the backend can delay a swap. Both mean the overlay and backend could disagree about what's in front: the backend could count an edge as the card in front, and a voice yes could approve it.

**What this design avoids:** a held card here is **not drawn as a card at all.** It is a stack row and an indicator, both built from the `stack` message, which has no Approve. The backend decides every state change of an approvable card. That's the same kind of decision as `hold_cards` and `_skip_card`, which are safe today without g.

| Can be built before g | Needs g |
|---|---|
| The workspace context and its detection (stages 0, 2) | Delaying a swap of an **approvable** card while the pointer is on the card in front, or Read more is open (the overlay's "busy") |
| Placement away from video and subtitles (stage 1) | A due OK card waiting as a **visible amber edge** behind the Active card (Step 2's first bullet). Here it waits as a launcher row and an amber dot instead |
| The backend's workspace hold of OK cards and questions (stage 2) | "The card that was displaced comes back" (`presenter.promotion`), since the overlay would have to report which card it drew |
| Notification tiers, and answers finished behind going to Ready instead of the front (stage 3; Step 2's "Ready answers come forward by themselves", decided by the backend) | Ending the silent refusals at `presenter.ts:273–277` (g's own goal) |
| The launcher (stage 4; Step 2's "Cards in line leave the stack list and show only as edges" is reversed here: cards in line show only in the launcher) | |
| Overlay-only minimizing of answers and working cards, which can't take a yes (stage 3) | |
| The visibility setting (stage 5) | |

So this design **replaces most of Step 2** with backend-decided holds, and leaves g with a smaller job: only the "nothing swaps under the pointer" rule for approvable cards, and the silent refusals. ADR-023 records that Step 2's amber edge is superseded by the launcher's amber row (§11, Q6).

## 11. Open questions for Francis

1. **The default home.** Move the default anchor from bottom centre to bottom right, with the orb above the launcher so all of Swift is in one corner? *Recommended: yes.* Your own anchor in `overlay.json` still wins. *Alternatives:* keep bottom centre but lift it above the bottom 20 % when video plays; or top right.
2. **The visibility setting's meanings.** Proposed:
   - **Adaptive** (default): §6 as written.
   - **Minimal:** behave as if always Working, at most. Only what you asked for and OK cards for the request you're speaking to become Active. Everything else is an indicator or a launcher row, and the launcher stays hidden unless an OK waits.
   - **Visible:** today's behaviour: answers come forward, the launcher is always shown, and working cards collapse after 30 s.

   *Question:* should **Visible** still step aside for a full-screen window (film, game)? *Recommended: yes, full screen only.*
3. **A timer or alarm going off while you watch.** Chime plus a one-line notice on another monitor if there is one, else chime plus an indicator? *Recommended.* *Or:* a small notice over the film's top corner.
4. **An OK card from a request behind, while you watch.** Hold it (amber dot, launcher row, no sound) until you summon Swift or stop watching? *Recommended.* *Or:* a soft chime too.
5. **Opening the launcher.** A single click, or keep the double click you chose in ADR-015 §9 (a stray click doesn't open it over your work)? *Recommended: single click on the pill; the pill is small and in the corner, so a stray click is unlikely.*
6. **ADR-018 Step 2's amber edge.** Replace it with the launcher's amber row and the orb's amber dot, so Step 2 no longer waits for g except for "nothing swaps under the pointer"? *Recommended: yes.*
7. **Does the working card need its 3 s "Got it"** before it becomes a pill, or is the orb's spinner enough? *Recommended: keep 3 s, so you know Swift heard you (ADR-015 §11 bug 4: without it you repeated requests).*
8. **Separating the call hold from "away"** (§9). On a call, Swift would keep what you said before the call and say nothing. Today the call clears it. *Recommended: yes, it's part of stage 2.*

## 11a. Francis's answers (2026-11-29)

| Q | Answer |
|---|---|
| 1. Default home | **Bottom right**, the orb above the launcher. His own anchor still wins |
| 2. Visible and full screen | **Visible still steps aside for a full-screen window**, and only for that |
| 3. A timer while watching | **Chime plus a one-line notice in the film's top corner**, clear of the middle and the subtitles |
| 4. An OK from a request behind while watching | **Held, with a soft chime and a short notice pill in the top-right corner that disappears within 7 s.** Safety as built: the pill only says an OK waits and has no Approve or Yes; a click opens the card Active, and approving is a second click on it (§9). Not counted as on screen: it isn't the card |
| 5. Opening the launcher | **A single click** |
| 6. ADR-018 Step 2's amber edge | **Replaced** by the launcher's amber row and the orb's amber dot. Only "nothing swaps under the pointer" still waits for g |
| 7. "Got it" for 3 s | **Kept** |
| 8. The call hold and away | **Separate them:** a call keeps the conversation and holds only cards and speech |

## 12. Staged build plan

Each stage is one branch, merged only on Francis's word, with owner checks numbered by `plan.py --next-id` on the branch (`<branch>-<n>`) and renumbered at merge ([`strategy.md`](../testing/strategy.md) §4). Stages 2 and 3 change a product rule's code path and need a review by someone other than the author.

| Stage | What | Needs | Tests | Owner checks (proposed) |
|---|---|---|---|---|
| **0. Spike: detection only** | `spikes/workspace/probe.py`: logs the context every 2 s and nothing else. Measures the audio-session match for a browser film, cost per poll, and false Working or Immersive readings | Nothing | None (spike) | Watch a film maximised in a browser, then full screen, then on the second monitor. Play a game. Type in Word. Leave the desktop idle. Each reading is right within 10 s |
| **1. Placement** | The default home (Q1). Never over an Immersive window's middle third or bottom 20 %; the other monitor first. Rust `placement.rs` only | Q1 | `cargo test` for each rule, including two monitors | A card shown while a film plays maximised doesn't cover its subtitles. With two monitors it goes to the other one |
| **2. The context and the workspace hold** | `workspace.py` beside `calls.py`, polled by `PresenceMonitor`. The context goes in the `presence` message. A hold of approvable cards that's **separate from away** (Q8), with `onscreen.card` reading the hold. `hold_during_calls` becomes the Sharing context | Stage 0's readings; Q4, Q8 | Unit tests for the context rules from recorded readings. A rule test that a held OK card refuses a click, a named yes and the hotkey, and fails with the guard removed. The seam scenario: a card coming due during Immersive is held and comes back after it | An OK card from a request behind doesn't appear over a film: a soft chime, a top-right pill that goes within 7 s, amber on the orb, and it opens from the pill or the launcher. "Swift, yes" and a click on the pill approve nothing |
| **3. Tiers and minimizing** | The indicator, notice and card tiers. Answers finished behind go to Ready (a change to `TAKES_FRONT` for requests behind). The working card becomes a pill after 3 s. Pills next to the orb (at most 3) | Q3, Q7 | Presenter tests for pills and tiers. A seam scenario for an answer finishing behind | A research answer finishing while you type in Word shows as a "Ready" pill and doesn't cover the document. A timer while you watch chimes and shows as Q3 says |
| **4. The launcher** | The stack, the pins shelf and Ready merged into one collapsed pill and panel. `stack` gains Running and Ready rows. Hidden in Immersive and Sharing | Q5 | `stack.test.ts`, and `panes.rs` for its size and place. Line count: it should remove more than it adds (the shelf, the Ready edges) | The launcher never opens by itself. Every unfinished and finished request from the day can be reopened from it |
| **5. The setting** | Adaptive, Minimal, Visible: `overlay.visibility` in `config.yaml`, and a Visibility item in the tray. Visible skips detection apart from full screen (Q2) | Q2 | A test per setting that it never changes `intake.approves` | Each setting behaves as §11 Q2 says, switched from the tray without a restart |
| **6. After g** | Nothing swaps under the pointer for approvable cards; the silent refusals end | Review item g | As ADR-018 §5 | As ADR-018 §5 |

**Stage 0, closed 2026-11-30** (`claude/workspace-spike-3dde03`, `spikes/workspace/REPORT.md`).

**Stage 1, built 2026-11-30, not seen on the real PC** (`claude/workspace-stage1`; owner checks `480`, `-2`):
- The default anchor is bottom right (`Anchor::default`). A saved `overlay.json` keeps the owner's own place.
- Before a card shows (`Place::Raise`) or on the hotkey (`Place::Smart`), if the front window is full screen on the
  overlay's monitor, the cards go to another monitor. With one monitor, the picture's middle third and the bottom 20 %
  go to `settle` as covers, the same path as A10's windows Swift can't come in front of, so a top corner is chosen.
- Full screen (`win::fullscreen_monitor`, `placement::is_fullscreen`) uses the spike's findings: covering the monitor
  unless maximised with a title bar, or Windows saying a D3D game or a Store app is full screen (3, 7). BUSY alone
  doesn't count.

**Stage 2, built 2026-11-30, not seen on the real PC; product-rule review pending** (`claude/workspace-stage2`; owner
checks `482`, `-2`):
- `src/swift/workspace.py` holds the spike's rules and readers (the spike now imports them). `WatchProbe` reads the
  foreground window's monitor only, and reads the audio sessions only for a near-full window with 20 s without input.
- Watching uses the call hold (`calls.CallWatch`, `Lifecycle.set_watching`, `Session.hold_cards(…, "watching")`):
  OK cards and due cards are held and their countdowns stop, questions go to the stack, the overlay shows the moon
  pill ("Holding N while you watch") and hides the stack, and "While you were watching" sums up after. It begins
  after 5 s of watching and ends 10 s after (§5.1), so one reading doesn't move Swift's open question to the stack
  (review 695cdfbb #2).
- Review 695cdfbb (another author): pass with nits on the product rule. Fixed: the hotkey's press time is taken as the
  key goes down, before a summon can lift the hold (#3); 5 s to begin (#2); a due item held by a call or a film no
  longer says "While you were away" (#6); locked during a film, the tray says locked (#9). #1, a full-screen slideshow:
  **watching** (Francis, 2026-11-30), so talking to Swift lifts it. The code already does this: a slideshow's window
  covers the screen without a title bar, which `workspace.classify` reads as Immersive (`fullscreen`; BUSY itself
  isn't read since CAMP2-04, 2026-12-06). Only Windows' own
  presentation mode (`SHQueryUserNotificationState` 4, turned on in its settings) stays a presentation, with the call
  hold when `explore.hold_during_calls` is on. Open: RCR-04
  (what is heard can reject, stop or change a hidden card) now also hears a film's sound (#4, an open finding); COM
  stays initialised on the shared worker threads (#8).
- Asking Swift something (the hotkey, the wake phrase, typing) lifts the watching hold until the next film
  (`Lifecycle.owner_here` and `summoned`, through `Session.on_owner`). A yes said in the same hotkey press doesn't approve the card it brings
  back (`onscreen.card`'s said-before-drawn check). A call's hold isn't lifted by asking, as before.
- Only "away" forgets what was said; a call and watching keep it (Q8). A lock during a call still forgets.
- `calls._PRESENTING` is presentation mode only: Windows' BUSY and D3D are any full-screen app (spike finding 1).
- On by default: holding is the safe side. The setting that turns it off is stage 5.

**Left for later stages:**
- **Stage 2 holds everything a call holds, not only OK cards from requests behind** (§6 shows Active for the request
  being spoken to): asking lifts the hold instead. Answers and working cards aren't held; stage 1 keeps them off a
  full-screen window, and stage 3's tiers make them pills.
- **The soft chime and the 7 s top-right notice for an OK while watching (Q4), and the timer's corner notice (Q3):**
  stage 3's notice tier.
- **A film on a monitor other than the foreground's** isn't a hold: the owner works elsewhere, and stage 1 puts cards
  on the monitor they work on.
- **The shared corner** (the orb above the launcher): stage 4. Until then the stack goes bottom left when Swift is
  bottom right, as `panes.rs` already does.
- **A narrow card over full screen** (at 125 % and 150 % a top-corner card reaches 15–128 px into the picture): stage 3.
- **A windowed or maximised film** (near full, sound, no input) isn't known to the overlay: stage 2 sends the context.

## 13. Alternatives considered

- **Let the overlay decide all of it.** It already has the geometry, but it can't hide an approvable card without the backend agreeing, so it would wait for g. It would also make a second owner of "what is Francis doing".
- **Hide Swift entirely while immersed.** It's simple, but Francis asked for Swift to stay present. The orb with its indicator and the hotkey keep Swift there.
- **Recognise apps by name** (a list of players and games). That's more precise, but it means reading and maintaining process names for every app, and it misses browsers. The window's geometry, input and audio cover the same cases without knowing what the app is.
- **Use Windows' media session (SMTC) to detect a film.** It's accurate, but it exposes the media title and artist, and from Python it needs a new package (`winrt`). Core Audio through `comtypes` gives "is it playing" without any title.
- **Windows Focus Assist / Do Not Disturb as the signal.** It's under Francis's control and private, but it doesn't say what he's doing, and it can't be read reliably from a desktop app. It could become an extra Sharing input later.

## 14. Out of scope, noticed on the way

- `%LOCALAPPDATA%\Swift\logs\swift.log` hasn't been written since 2026-11-19 (noticed by the session that started this one). That's a finding to record and fix separately.
- The call hold clears the dialogue and the away questions because it reuses "away" (§2). Stage 2 fixes it; until then it's a known gap of `explore.hold_during_calls`.
