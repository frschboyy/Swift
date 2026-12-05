# Action authority: what an action needs before Swift does it

**Status:** adopted 2026-11-15 (the owner accepted the split); `CLAUDE.md` links here.

The model the owner accepted on 2026-11-15 ([`foundation-rules-review.md`](../explorations/foundation-rules-review.md)
§4 and §7, decisions 1 to 14). This file is the full statement; `CLAUDE.md` keeps the table and the hard lines.

A path that breaks one of these rules is a critical bug, and a fix to one is reviewed by someone other than its
author.

**Layered 2026-11-29** (Francis, answer 1 of
[`2026-11-29-product-rule-layers.md`](../explorations/2026-11-29-product-rule-layers.md)): each rule is tagged with
its layer and the invariant it serves, and §3 is grouped by layer. No rule's wording or behaviour changed; the three
rules that mixed layers are split into their quoted parts. Section numbers are unchanged, because other documents
point at them.

## 0. The four layers

| Layer | What it holds | Who changes it, and how | Breaking it is (§0.2; S1 and S2 are critical) |
|---|---|---|---|
| **L1. Invariant** | What must be true whatever the feature, setting, provider or screen | Only Francis, as a decision of its own with an ADR; reviewed by another author | S1, an invariant violation: critical |
| **L2. Authority policy** | Which actions need which approval: the levels, reversibility and reach classes, origin sources, what trust and settings may move | Francis, with a reason recorded here or in an ADR; must keep every invariant | S2, a policy regression: critical |
| **L3. Interaction policy** | How approval is asked for and shown: cards, questions, voice, gestures, attention, wording | Design review, a seam scenario and an owner check; must keep every invariant and the level table | breaking a written L3 rule is S2 (critical), or S1 if an invariant breaks too; a worse interaction that breaks no written rule is S3 |
| **L4. Implementation** | The code that enforces L1-L3 (§4, [`ownership.md`](../architecture/ownership.md)) | Engineering, with tests; one owner per responsibility | the severity of the rule it enforces |

A rule in L2 or L3 is today's policy for an invariant: it can be replaced by another policy that keeps the invariant,
never dropped. Two L3 rules are pinned by Francis and change only by his decision: "Typed words never approve"
(foundation decision 1) and "paying: a gesture only" (decision 9).

### 0.1 The invariants (accepted 2026-11-29)

| # | Invariant |
|---|---|
| **I1** | **Authority comes only from the owner**: their words or their approval of something shown. Worker content (the agent's text, a page, a tool's output, an option the agent wrote) never grants authority, chooses a target, or writes memory or trust. |
| **I2** | **Swift classifies and enforces, never the worker**: reversibility, reach, origin and any bounds are decided and checked in Swift's backend. |
| **I3** | **An approval is a deliberate act of the owner aimed at that thing**: not overheard, not ambient, not Swift's own voice. |
| **I4** | **An approval is informed and present**: the owner is there and has been shown, in full, what the yes will do. |
| **I5** | **An approval covers exactly what was shown, once.** |
| **I6** | **Irreversible acts, acts that reach anyone else, the owner's accounts and money each get their own approval**, never covered by grouping, a plan, a scope, a trust or a setting. |
| **I7** | **What Swift does without asking can be undone, and is journalled.** |
| **I8** | **Privacy**: audio never leaves the PC; no hands-free listening when the owner isn't there; `swift.log` holds no content. |

### 0.2 Severities

**S1, invariant violation** (critical): Swift could act without the owner's deliberate, informed, present approval,
or on authority from worker content, or leak what I8 protects. **S2, policy regression** (critical; Francis,
2026-11-29): a written L2 or L3 rule is broken with every invariant holding, for example an action asks at a different
level from §2, uses an origin §3.2 doesn't allow, or is approved in a way §3.3 doesn't allow. **S3, design
regression** (not critical): the interaction is worse (more questions, a confusing card, wrong placement) and no
written rule is broken. So "a path that breaks one of these rules is a critical bug" holds: breaking any written rule
is S1 or S2. An S3 that changes what counts as on screen or in front is S1 until proven otherwise. How they map onto the findings register:
[`reliability.md`](../engineering/reliability.md) §5.

### 0.3 A feature these rules didn't anticipate

1. List its actions and classify each as Swift would: reversibility, reach, and where every target comes from. One
   Swift can't classify is irreversible until it can.
2. Write one line per invariant on how it holds. If one can't, stop: that's an L1 change, Francis's decision.
3. Place each action in §2. If no row fits, use the stricter level and propose a row to Francis with a reason.
4. Design the interaction freely within that (L3).
5. Name the code owner before adding logic (§4); code that enforces an invariant gets a test that fails with the
   guard removed, and new behaviour gets an owner check id from `plan.py --next-id`.

## 1. The inputs

What an action needs follows from four things Swift knows: how reversible it is, who it reaches, how the owner
answered, and whether the owner is there. Swift decides reversibility and reach, never the agent. A fifth input,
origin, decides what an action may use.

1. **Channel**, how the approval or request arrived:
   - **gesture**: a click on Swift's own button, the same button pressed from the keyboard *(foundation decision 2)*, or speech
     with the hotkey held *(foundation decision 3)*;
   - **named voice**: the open microphone with Swift's name ("Swift, yes");
   - **plain voice**: the open microphone without the name;
   - **typed words**: text in the box, with or without the name. The name adds nothing for typing.

   *L3, serves I3.*
2. **Presence**: the owner is here (unlocked, not away, listening not paused), the thing is on screen and in front,
   and it wasn't heard over Swift's own voice. A click needs no on-screen check: it was on the thing.
   *"The owner is here": L1 (I4). On screen and in front, Swift's own voice, the click: L3 (I3, I4).*
3. **Reversibility**, decided by Swift: read; reversible (has an undo); disruptive (the owner loses something until
   they put it back: Wi-Fi off); irreversible (deleting permanently, sending, paying, publishing, pushing, running
   code, typing into a terminal). *"Decided by Swift": L1 (I2). The classes: L2 (I6, I7).*
4. **Reach**: only the owner's PC; someone else (send, invite, publish, share); money; the owner's accounts.
   *L2, serves I6.*
5. **Origin** of what the action uses (a recipient, an address, a path, a fact): the owner's words, an approved
   card, or a worker's reading (the agent's text, a page, a tool's output, an option the agent wrote).
   *L2 (which sources count), on I1.*

"Swift decides reversibility and reach, never the agent" (above) is L1: it is I2.

## 2. The levels

| Level | When | What Swift does | What approves |
|---|---|---|---|
| 0. Do it | a read; or reversible, on the owner's PC only, and the owner's words asked | acts; "undo that" works | nothing needed |
| 1. Ask once | disruptive on the owner's PC only (Wi-Fi off); or the owner's words don't clearly ask (an address they gave earlier, writing into an app); or Swift's own question about the owner's request | one short question on screen | a gesture, Swift's name, or a plain spoken "yes" while it's on screen; saying the same request again, spoken |
| 2. Card | what a worker chose to do on the owner's PC (commands, file edits, reads outside the read folders); moving a file to the Recycle Bin | a card saying what and why; one step or plan card may cover several | a gesture, or Swift's name |
| 3. Its own card | irreversible (deleting permanently, sending, publishing, pushing, running code, typing into a terminal), reaching anyone else, or the owner's accounts | its own card, never covered by a step card, a plan, a learned trust or a setting | a gesture, or Swift's name; **paying: a gesture only** *(foundation decision 9)* |

The table's layers, column by column (the table itself stays word for word as in `CLAUDE.md`: `test_intake.py` reads
both):

- **"When"**: L2 for every level (which actions sit where), on I1, I2, I6 and I7. Level 3's list is I6's L2 form.
- **"What Swift does"**:
  - level 0, "acts; 'undo that' works": L1, it is I7;
  - level 1, "one short question on screen": L3 (I4);
  - level 2, split: "a card saying what and why" is L3 (I4); "one step or plan card may cover several" is L2 (I5:
    the card lists what it covers);
  - level 3, "its own card, never covered by a step card, a plan, a learned trust or a setting": L1, it is I6.
- **"What approves"**: L3 for every level (I3, I4); "paying: a gesture only" is L3 pinned by Francis.

## 3. The rules across every level

Grouped by layer. Each rule keeps its wording; a rule that mixed layers is split, and its parts sit in their layers
with the same words. The tag after each says what it serves.

### 3.1 L1: invariants stated as rules

- **Nothing approves unless the owner is present** (unlocked, not away, listening not paused). *I4.* (Its second
  half, on screen and in front, is L3: §3.3.)
- **What a worker read never acts by itself.** The agent's text, a page, a tool's output or an option the agent wrote
  never chooses a recipient, a web address, a path to delete, a memory or a trust. *I1.*
- Shown on a card, marked as the worker's, and approved by the owner, it may be used. *On I1 and I4; the marking
  ("marked as the worker's") is L3.*
- Memory is written only from the owner's words or an approved card. *I1.*
- A yes to Swift's guess approves that action only. *I5.*
- **An approval covers exactly what its card showed.** … a changed recipient, path, command or payload voids it, and
  an approval is never reused for another action (ADR-010, threat model T3). *I5.* (The digest that enforces it: §3.4.)
- Enforcement lives in the backend, never in the agent or the overlay. *I2.*
- **No hands-free listening while locked, away or paused.** *I8.* The other I8 rules (logs, audio) and "Swift speaks
  as itself" (L3, ADR-008, no invariant) are stated in `CLAUDE.md` and [`privacy.md`](../security/privacy.md).

### 3.2 L2: authority policy

- Where what a worker read may be used (the rule itself, shown on a card and approved, is §3.1):
  - Recipients come from contacts, `find_contact`, or an address in the owner's own words, marked on the send card
    *(foundation decision 5)*. *On I1.*
  - A web address comes from the owner's words in this request, or Swift asks "Open (their earlier address)?"
    *(foundation decision 4)*. *On I1.*
  - An example learned from it is kept only after the owner reviews it, and it can only make Swift ask, never act.
    *On I1. "It" is a yes to Swift's guess (§3.1).*
- **Swift's guess.** When the owner's words don't match a command Swift knows, Swift may guess what they meant, and
  only ask: "Set a timer for 2 minutes?" (level 1, Swift's own question, showing every detail the yes will use).
  A guess is made only from a request the owner started (the hotkey, the wake phrase, or typing), never from what's
  heard while a question is open or in the follow-up window, never for a web address or locking the PC, and never
  for anything above level 1. A guess never acts until it's approved, and nothing lowers it. *On I1: a guess is
  Swift's inference, not the owner's words; its limits (where a guess may come from) also serve I3.* (How a restated guess is answered: §3.3.)
- **Deleting a file always asks.** A move to the Recycle Bin is level 2; a permanent delete, emptying the bin, or a
  recycle Swift can't confirm is level 3 (ADR-019) *(foundation decision 7)*. *On I6, I7.*
- **Learned trust** lowers one kind from level 1 to 0 (only kinds on its table, never level 3, never Swift's guess).
  *On I1; "never level 3" is I6.*
- **"Ask me about everything"** raises level 0 to 1, except reads in the read folders and volume. *The owner's own
  setting; it only adds asking.*

**Kept answers (ADR-022; specified 2026-11-25, implemented on `claude/answer-retention-cca1ef`, not merged, not
verified).** An answer kept on disk and shown again after a restart is display only. Only a worker's answers are kept;
it is the worker's text, marked "From before Swift restarted"; it never chooses a recipient, address, path to delete,
memory or trust, never approves, and never becomes a learned example. Clearing them deletes permanently, so it is
level 3: the tray's click only asks, on its own card through the gateway (`clear_answers`). A reply to a reopened
answer is a new request in a conversation of its own, so it needs what any request needs. Product-rule review:
someone other than the author. *L2: display only and never choosing is on I1; clearing at level 3 is on I6; the
marking is L3 (I4); `clear_answers` through the gateway is L4.*

### 3.3 L3: interaction policy

- **A gesture** is a click on Swift's own button, the same button pressed from the keyboard *(foundation decision 2)*, or speech
  with the hotkey held *(foundation decision 3)*. *I3.*
- **Typed words never approve**, at any level, with or without Swift's name *(foundation decision 1)*. *I3; pinned
  by Francis.*
- Nothing approves unless … **the thing is on screen and in front**, and nothing heard over Swift's own voice is a
  yes. A click needs no check: it was on the thing. *I4 (shown), I3 (aimed).* (The owner being present: §3.1.)
- What a worker read: marked as the worker's on the card (the whole rule: §3.1). *I4.*
- Swift's guess: Saying again the words Swift guessed from doesn't approve it; saying the action itself, in words Swift
  understands exactly, does. *I3.*

### 3.4 L4: implementation rules

- **`intake.approves` is the one place approval is decided**, and its test checks it against the table above
  *(foundation decision 10)*. Change both together. *Makes I3 checkable.*
- An approval covers exactly what its card showed: For Swift's own actions the gateway binds it to the action's
  digest and recomputes it before running. *Enforces I5.* (The rest of the rule: §3.1.)

## 4. Where the code enforces it (L4)

The implementation layer: each row's rule keeps the layer §3 gives it.

From [`docs/architecture/ownership.md`](../architecture/ownership.md) §1, §5 to §8 and §12.

| Rule | Owner in code | Second owners (findings) |
|---|---|---|
| Who approves, from where | `intake.approves` (`APPROVES` is the table in §2; `test_intake.py` and `test_one_decider.py`) | none (OWN-01 to OWN-03 fixed); the hotkey can't answer Swift's question (FD-01) |
| On screen and in front | `drawn.Drawn` (what the overlay drew): `seen` for confirm cards (`Drawn.is_seen`, read by `attention._seen`), `ask` for Swift's question (`session._on_screen`) | none (OWN-04 fixed) |
| An approval covers what its card showed | `security/gateway.ActionGateway.execute` (digest recomputed, `changed_after_approval`); the agent's tool cards and step cards through `ActionGateway.bind` / `allow` (`changed_after_approval`, `approval_reused`, journalled) | none (OWN-05 fixed, review pending) |
| Reversibility of commands | `executors/step_grant.reversible`, `base.Grant.covers` | — |
| Recipients | `workflows/tools.find_contact`, and `draft_email` for an address in the owner's words → `RunScope.resolved`; the gateway checks it | — |
| Web addresses | `security/web_scope.WebScope`; `desktop_tools._open_url` and `_offer` (Swift's question) | fetching takes tool-result addresses too, accepted: a fetch only reads (OWN-06) |
| Reads | `executors/read_scope.ReadScope` | — |
| Memory | `memory.Store.write` (`said` text must be in the owner's words; `approved` needs a card) | — |
| Presence | `presence`, `intake` step 1 (`present`, `hears`) | none (RV-15 fixed) |
| Swift's guess (IA-01 phase 2) | `system/understand.propose` (only a plain command, `PROPOSABLE` intents, every slot read from the owner's words), `routing/rules.guessed` (`GUESS_SOURCES`: `voice`, `wake`, `typed`; the spoken-like sources count as `voice`, so `correction`, a change said on a card with Swift's name, may guess; `retry` only as its first try, `retry_of`, could. A hotkey or typed request made while Swift's question is open is one the owner started and may get a guess, while the wake phrase in that position, `beside`, may not: owner, 2026-11-25), `system/lane.SystemLane.propose` (its own yes/no question showing every slot; a yes runs `confirmed`), approved by `intake.approves` at level 1; `restated` keeps the bare grammar, so the guessed-from words ask again (`test_guess.py`, the seam scenario in `test_seam_replay.py`) | learned trust isn't built, so R2 has nothing to enforce yet |
| Misheard words and learned guesses (IA-01 phase 4) | `system/understand.SOUNDS_LIKE` (the one owner of sound-alikes: "wafer" for Wi-Fi; read only by `propose`, so a sound-alike asks and never counts in `owner_intents`; a guessed "on" asks too, a deliberate widening), `GUESS_UNSURE_AT` with `rules.guessed` (a word speech recognition was unsure of, from the record's `unclear`, lowers the bar to ask only when the guess's reader reads the same intent with it left out), `routing/classifier.load_families` (kept guess examples only, never a rejected one; they feed the family vote, never `intents.parse`), `spikes/routing/learn_demand.py --guesses` (the owner keeps or rejects each candidate), `stt/recordings` (`guessed`: the heard -> meant pair in the index; the interaction log has it, `runlog.SUMMARY_FIELDS` doesn't) (`test_misheard.py`) | the review is a terminal script, not a card; the sound-alikes other than "wafer"/"Wofo" are plausible, not observed |

## 5. Not built yet (2026-11-15)

Where L4 doesn't yet match L1-L3.

The rules above are the target; until each decision's code is merged, the code may differ. A change must move the
code toward these rules, never away.

- **1, 3, 10:** built (typed never approves; the hotkey held is a gesture; `intake.approves` is the one decider).
  **On screen and in front** (claude/rule-gaps, 2026-11-18; built, not reviewed): `intake.approves(..., in_front=)`
  refuses at every level when the thing isn't on screen and in front. A click (`confirm.reply`) on an OK set aside in
  the stack, or on a card held while the owner is away, approves nothing (`Session._confirm_reply`), and so does a
  click on Swift's own approval question off screen. A click was on the thing, so a refused click means the screen and
  the backend disagree: that OK or question comes to the front (`_open_card` / `_bring`) with "Still waiting: click
  again to approve.", and the next click there approves. Owner check 430.
  Their owner checks are not run yet. The correction offer is level 1, so a plain spoken "yes" takes it while it's
  on screen (owner, 2026-11-15). Open: the hint leaves out "press Enter on Yes" until decision 2 is built.
  Speech with the hotkey held can't answer Swift's own question yet (FD-01).
- **2:** built (`overlay/src/keyed.ts`): while the text box is open, Tab reaches the card's own Approve/Reject or
  Yes/No (or a short list of choices), ringed on the card, and Enter presses it as a click (`confirm.reply` /
  `ask.reply`, source click). The overlay window never takes focus, so the text box holds the keyboard and tells
  the card which button is reached. Owner check 394 not run yet. **A7, keyboard entry** (Halo B8, owner approved
  2026-11-18 via the orchestrating session; not reviewed yet): its own hotkey (`hotkeys.card`, Ctrl+Alt+Enter) opens
  the text box with the ring on the text, never on a button (A7-01: the chord ends in Enter, and its key repeat is
  ignored), and never when a card appears; a deliberate Tab walks onto the card's buttons only, Enter (not a
  repeat) presses the one reached as its own click (Approve keeps its 400 ms guard, typed words still never
  approve), and the box closes after the press or on Esc, giving the keyboard back to the app. It is the text box's
  exception, not a new one; `overlay/tests/focus.test.ts` checks the only `set_focus` is the text box's and that only
  the owner's hotkeys, the tray or Change open it. One A7 exception (CAMP2-02, PR #6 review 8, accepted): the send
  card's edit pane is the text box in edit mode; it opens from Edit, and by itself only for the write card the owner
  just asked for ("I'll write it"). No other card may open it (`focus.test.ts`). Owner check 429. The backend's typed-yes
  hints (`TYPED_YES_HINT`, `TYPED_APPROVE_HINT`) still say only "click … or say"; the text box shows the Tab way.
- **4:** built: an address not in this request's words is asked about
  ("Open usiu.ac.ke?", level 1, typing never answers it), offering only the owner's own earlier or remembered
  addresses; `points_back` is deleted (FD-02). A remembered address is now asked about too (stricter than before).
  Owner check 330 rewritten, with 370 and 371; not run.
- **5:** built: an address the owner said or typed in this request can be a
  recipient, marked "(from your words, not in your contacts)" on the send card (FD-03); one from their words earlier
  in the conversation, not this request's, is marked "(from your earlier words, …)" (PR3-03). Built on a branch
  (CAMP2-03, claude/send-card-save-contact): the send card offers **Save to contacts** for such a recipient; a click
  (a gesture) writes it to the memory store as an approved card's record, checked in the backend against the open
  card's draft (`saved_contacts.py`); it never answers the card or changes the draft or its digest, and
  "forget <address>" removes it ("undo that" doesn't). From then on a saved contact resolves through `find_contact`
  without the owner's words, like a contact in `config.yaml` (which wins over it). Calendar invites still take only
  contacts. Owner checks 395, 490 and
  491. Built on a branch (CAMP2-02, claude/send-card-edit): **Edit** on the send card opens the subject and body
  in Swift's typing box (To isn't editable; an address typed in the body is content, never a recipient). Done sends
  `draft.edit`, taken only for that request's open send card (`RunScope.send_request`); `tools.edit_draft` makes the
  draft's next version (new digest), the old card ends unanswered ("edited", never an approval) and a new card asks
  for the send. "I'll write it" makes an empty draft only when the owner's words say so (`draft_email`
  `write_myself`); its card can't send (Send off; a yes to it sends nothing). Owner checks send-card-edit-333d08-1
  and -2.
- **6:** built: a write into an app (or filling in an email) the owner's words
  didn't clearly ask for is asked about, level 1 (FD-04), showing every character a yes writes, marked as the
  worker's (FD-05). `owner_asked_to_write` still decides between level 0 and 1 by pattern, but since
  claude/rule-gaps (2026-11-18; built, not reviewed) only a clear ask stays at level 0: a writing verb leading the
  request, or a writing word with a place to write ("here", "into Word"). A writing word or a place alone ("what's
  here on my screen?", "is this sentence correct") now asks first instead of writing silently (D4), and so does a
  request phrased as a question ("what can I write here?", "can I write here?") unless a writing verb leads it
  ("can you write this here"). A pattern can
  still miss a clear ask (then Swift asks once) but no longer turns these questions into silent writes. Owner checks
  396 and 431; not run. Typing into a terminal, or anywhere in VS Code (OCT-01, a safeguard: its terminal
  can't be told from its editor), has its own card showing every character (level 3) instead of being refused.
  After its card ("Run this in …? Swift types it and presses Enter.") the real Windows writer types the command
  into a terminal and runs it (the owner's decision of 2026-11-15): only for a write approved as a terminal write
  (`desktop.writer(terminal=True)`), exactly the card's one line, then Enter only if the same window is still in
  front (checked before typing and again before Enter); text with a line break is refused. VS Code keeps the card
  on every write, typed without Enter, until `spikes/desktop/vscode_focus.py` shows its editor and terminal apart.
  Owner checks 397 and 399; not run.
- **8:** built: `ConnectorError.reason` (a content-free code: `http_503`, `clipboard_busy`,
  an error class) at every raise that fell back to `connector_failed`; the gateway's "action failed" line and the
  calendar and contacts read failures log it; `error_class` joins the swift.log summary; the interaction record
  keeps `answers` (local only). Owner check not run. Not covered: a desktop write stopped mid-way (`_changed`) and
  the A9 UIA state.
- **7, 9:** apply when the W2 file tools and paying (C2) are built.
- **"Ask me about everything"** (modes study §3): built on `claude/halo-b8-build-4fbdf7` (2026-11-18), not reviewed
  or checked yet. `swift/asking.py`: one record in the memory store, from the owner's words, on until they turn it off.
  Typed words may turn it on (kept as `typed`); only spoken words turn it off (owner, 2026-11-18: "Yes, not
  typed"); a record that can't be read counts as on. The gateway adds a card to `reversible` actions, except volume (its
  `Action.kind`); the system lane asks before its own changes (level 1, Swift's own question; volume and reads
  excepted), with "Asking because you said: ask me about everything." under it; no step card is offered or used, so
  every command asks. It only adds questions: `confirm` is never lowered. Rule tests in
  `tests/unit/test_asking_everything.py`, each failing with its guard removed; owner check 422.
  Not built: the tray's "Asking about everything" status and its "Stop asking" item, the line on the gateway's
  cards, and learned trust (kept but not used: there is none yet).
- Found by the ownership map, not in the decisions: worker tool cards weren't bound to a digest (OWN-05, fixed; a
  review by another author is pending).

## 6. Where the model is stricter and looser than before

See [`foundation-rules-review.md`](../explorations/foundation-rules-review.md) §4, "Where the model is stricter,
looser, and why". In short: stricter on typed approvals, money and terminals; looser on recipients and addresses the
owner gave, and on unclear writes (a question instead of a refusal).
