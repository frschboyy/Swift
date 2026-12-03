# Swift: Vision v3 (draft 3, 2026-12-03)

**Status: Francis accepted the six decisions in §10 on 2026-12-03, and this page was merged into `main` that day.**
The handoff §4 still shows the v2 order until it's updated. Draft 1 (2026-12-01) said "adaptive presentation"
and stopped there. Draft 2 answers Francis's questions of 2026-12-03: what "adaptive" really means, whether speech
should be the only way in, why each thing is out, the measure, whether the rules still fit, and how everything
planned connects back. Sources: the audit of 2026-12-01, the ChatGPT report *Beyond Static Interfaces* (Francis's
conversation), the research listed under Sources, [`interaction-layer.md`](../explorations/interaction-layer.md),
[`product-direction.md`](../explorations/product-direction.md), the handoff §4, and
[`2026-11-29-product-rule-layers.md`](../explorations/2026-11-29-product-rule-layers.md).

Once adopted, it replaces product-direction §8 (the operator order) as the agreed order in the handoff §4.

## 1. Why a v3

- **Swift isn't being used.** About 56 requests in the 14 days to 2026-12-01, against 236 on one test day in
  October.
- **November went into proving, not into the experience.** 1,026 commits, about 600 of them fixes, reviews, docs or
  owner-check bookkeeping. 354 findings, 127 open. About 330 owner checks, 1 passed on the current code.
- **The v2 vision was an operator** ("the owner's own operator on their PC": watchers, recipes, any agent behind
  it). The ChatGPT conversation describes something larger: an environment that learns how to work with you. v2's
  pieces still matter, but as parts of that, not as the goal.

## 2. What Swift is

> **Swift is an adaptive layer over Windows. It understands what you're doing, decides how, when, where and in
> which mode to work with you, does the work through whatever agent fits, and learns from how you respond, inside
> rules you control.**

The owner's principle, "Swift adapts to the user, not the user to Swift", is the ChatGPT report's central question
answered: *software should learn to adapt to humans*. v3 takes it literally. Today Swift's rules adapt to nothing:
every card, sound and placement is a fixed choice written in code, scattered across about six places.

What Swift is **not**: a voice assistant (voice is one mode), a chat window, a Copilot competitor feature by
feature, or a UI generator. The report's warning applies: *generating an interface is easy; knowing it was the right
one, and whether to change it again, is the hard part.* The loop is the product, not the surfaces.

## 3. What "adaptive" means: six modules and one boundary

"Adaptive presentation" in draft 1 was only module 5 below. The report's architecture has six layers, and Swift
needs all six, plus the boundary none of them may cross. Each module is one owner in the code (`ownership.md`):
one place that decides, so it can be logged, explained and later learned.

```
   You + Windows ──► 1 Sensing ──► 2 Context & you ──► 3 Adaptation engine ──► 4 Shaping ──► 5 Surfaces & modes ──► You
                                         ▲                    │   ▲                                                    │
                                         │                    ▼   │ never crosses                                      │
                                         └──── 6 Evaluation ◄─────┤ A  Authority (gateway, invariants I1-I8) ◄── workers│
                                                                  └────────────────────────────────────────────────────┘
```

| # | Module | It answers | What Swift has today | What's missing |
|---|---|---|---|---|
| 1 | **Sensing** | What's happening right now? | Presence (locked, away, asleep, idle: `presence.py`), the foreground window, full screen, calls (`calls.py`, off by default), time, monitors and DPI (`placement.rs`), theme, which way you came in (`intake.py`) | One snapshot of these with a timestamp; what app *kind* is in front (editor, video, browser); screen content (C9, privacy first); a camera, never by default |
| 2 | **Context and you** | What are you doing, and what do you prefer? | Runs and their state (`runs.py`), threads and follow-ups, the memory store with provenance (`memory.py`), learned trust | Activity ("coding", "watching", "in a call", "reading") with a confidence; presentation preferences learned from your overrides; uncertainty, so Swift asks when unsure |
| 3 | **Adaptation engine** | Given all that, what should Swift do with each thing it has to show or say? | Nothing in one place. `TAKES_FRONT` (`session.py:387`), the working-card shrink (`main.ts:1250`), the anchor (`placement.rs:34`), due-card timing (`Session.notify_due`), call holds (`calls.py`), the Deck's edges (`deck.ts`) | **The core of v3.** One policy: for each *facet* (question, approval, progress, result, due, notice), choose the mode, weight (0 silent … 5 Space), timing (now, at a break, digest, silent) and place. Stability rules so it doesn't jump around. Plain rules first; learned later |
| 4 | **Shaping** | What form should this result take? | B4 result layouts (comparison, diagram, mind map), one card renderer (Halo step B), workspace-aware cards (designed) | Choosing the form by context and by you ("dense" vs "guided"), not by the agent's text alone; later, small workspaces (the report's Track B) |
| 5 | **Surfaces and modes** | Where and how does it reach you, and how do you reach it? | Halo: orb, cards, the Deck, pins, History; voice in and out; hotkey; typing; clicks; the card's keyboard button | The surfaces in `interaction-layer.md` (glimpse, attached, Space, corner stack); input and output modes as peers (§4) |
| 6 | **Evaluation** | Did it help? | Run records; the interaction log; owner checks by hand | The adaptation log (each decision, why, and what you did next), a weekly report, and the measure (§6) |
| A | **Authority** | What may be *done*, and who approved it? | `ActionGateway`, digest-bound approvals, `intake.approves`, the eight invariants | Unchanged in purpose. It must stop asking "was it in front?" and ask module 3 "was this shown to you, and were you here?" (§7) |

**Bounded adaptation** (the report's principle, which `interaction-layer.md` already half-has as its growth rule):

1. Low-risk presentation changes happen on their own: a card smaller, a sound instead of speech, waiting for a break.
2. Big changes grow one step at a pause, and can be previewed or undone.
3. You can pin anything, which freezes it.
4. Swift can always say why ("Why here?").
5. You can always override, and the override is the strongest signal Swift learns from.
6. Nothing in modules 1-6 can lower what module A requires.

**The four scenarios from the report, as Swift's targets:**

- **Attention:** while you code or watch, Swift stays at the edge; it comes forward at a break or when you look.
- **Task:** a research run grows from a glimpse into a reading and comparison workspace when you engage with it.
- **Complexity:** a quick answer is one line; the same question, asked while you prepare something, gets a table.
- **You:** two owners would get different Swifts. Within the bounds you set, Swift learns density, mode and timing
  from you, not from a settings page.

## 3a. What the wider research adds

The ChatGPT report sets out the architecture but leaves the hard design questions open. The research below answers
several of them. Each finding was checked against the paper's full text; the details and numbers are in
[`vision-v3-research.md`](vision-v3-research.md). Rows marked *(summary)* rest on summaries, not the full paper.

| Finding | Source | What it changes in Swift |
|---|---|---|
| **The idea isn't new; the combination is.** Adaptive interfaces and assistants that model when to interrupt go back to the 1990s. What's still open: adapting across applications, with several modes, bounded by an authority model, on one PC, over months | Horvitz 1999, 1998, 2004; Gajos 2006, 2008 | What sets Swift apart is the *boundary* (module A) and working *across Windows*, not adaptation itself |
| **Three choices, two thresholds.** Compare acting with not acting given how sure you are; adding a question gives two thresholds: do nothing, ask, or act. Deep focus raises the bar; a rushed user lowers it. How long to wait before offering can be learned from how long the user takes before doing it themselves | Horvitz, CHI 1999 | Module 3 decides with **nothing / ask / act**, plus **when**. Module 2 must carry a confidence. The thresholds are something you can see and set |
| **"Do they need it" and "would they welcome it now" are separate questions.** Lumiere estimated both, offered help only above a threshold you set (a "volume" slider), and after being ignored it apologised, timed out and didn't offer the same help again until things changed. The shipped Office Assistant dropped most of this for simple pop-up rules, which Horvitz worried would distract | Horvitz et al., Lumiere, UAI 1998 | Module 2 keeps "would you welcome this now" as its own estimate. One "bother me more / less" control. An ignored offer is never repeated until the context changes |
| **Your own reaction history predicts best.** Adding a user's past responses raised precision more than fivefold; 197 phone-sensor features together barely helped. Some people almost never want proactive content, and the right answer for them is quiet | Pielot et al., IMWUT 2017 | Module 6's log of your reactions is the main input for learning, before any new sensor. A user who never engages gets silence, not more attempts |
| **Talking and calls are the strongest "busy" signal.** All 30 top features related to talking or the phone; one "anybody speaking" sensor matched human judges. People judging from video did no better than chance on a 5-point scale | Fogarty et al., TOCHI 2005; BusyBody, CSCW 2004 | A call or nearby speech vetoes Swift speaking aloud. App switching and time of day come next. Swift doesn't need the camera or screen to know you're busy |
| **Interrupt at breaks, with a deadline.** Interruptions at the best moments cut annoyance 56% against the worst, and seemed 43% more respectful; worst-timed ones were rated worse than random. Holding notifications for the next break cut frustration 20% and reaction time 25%, with about 90 seconds' delay. Detecting *that* there's a break works better than detecting what kind | Adamczyk & Bailey, CHI 2004; Iqbal & Bailey, TOCHI 2010 | "At a break" means a window switch, a pause after typing, a run finishing, unlocking. Each item carries a **maximum wait** by urgency, then it's delivered anyway. Urgent: any break; relevant: a small one; general: a big one or a digest |
| **Interruptions hide their cost.** Interrupted people worked faster and wrote less, but reported more stress and effort within 20 minutes. Interruptions on the same topic weren't cheaper | Mark et al., CHI 2008 | Swift can't judge itself by whether your work got done. It learns from your reactions: dismissed, snoozed, ignored, moved |
| **Idle doesn't mean ready; finishing something does.** In a CHI 2025 study, help offered at task boundaries (after running code, pasting) worked best; offering help when the user went idle failed, because idle often means thinking. 53% of proactive offers helped, 12% disrupted, 35% were ignored. Each ignored offer pushed the next one further away. A visible presence didn't significantly reduce disruption; half the participants slid into reviewing the agent's work | Pu et al., CHI 2025 | Swift volunteers only at task boundaries, never on idleness. Each ignored offer raises the bar. Proactivity starts low; adapting how Swift answers *your* requests comes before volunteering anything |
| **Copy, don't move; adapt rarely; accuracy first.** Copying predicted items into a separate area beat moving them; moving wasn't liked more than no adaptation. Adapting every interaction hurt where adapting once a session helped. Accuracy drove use, and predictability drove satisfaction; neither makes up for losing the other. A cue that only appears first, without moving anything, helped when right and cost little when wrong | Gajos et al., AVI 2006, CHI 2008; Findlater et al., CHI 2009 | Swift's first adaptations leave things where you know them: it adds a glimpse or offers "show here next time?" rather than relocating. It changes a placement rarely, only when confident, and keeps its rule simple enough to state in "Why here?" |
| **Speech competes with reading, writing and talking.** Two tasks share attention better the more they differ. Speech and reading are both linguistic, so they compete even across eyes and ears; Swift speaking also competes with you speaking. And a sound can grab attention whatever channel it uses | Wickens, Human Factors 2008 | Module 3 picks the mode from what you're doing: voice while you do visual or spatial work, a card while you read, write or talk. Choosing *whether* to interrupt stays a separate decision from choosing the mode |
| **Snoozing is a reminder, and it follows the day.** Most snoozed items came back the same day (79%); favourite choices were 5 minutes, 1 hour, "next full hour", "tomorrow morning". A "snooze?" prompt after dismissing annoyed people; they wanted snooze on the item itself, and rules like "personal things after work" | Weber et al., MobileHCI 2018 | "Not now" is one action on the item, separate from dismiss, with choices that follow the time of day. No follow-up prompt after a dismissal |
| **The rules for AI products, as tested on 20 of them.** Among the 18 guidelines: time services by context, efficient dismissal and correction, scope services when in doubt, explain why, update and adapt cautiously, global controls, notify about changes. Products most often failed on saying how well they work, explaining why, and global controls | Amershi et al., CHI 2019 | "Why here?" and a global "stop adapting" are not extras; they're where products usually fail. Adaptation is judged over weeks, not in one session |
| **Adapt to abilities, transparently.** Change the system, not the user; let users inspect, override, revert and preview adaptations | Wobbrock et al., TACCESS 2011 | Accessibility bounds module 3: no adaptation may break the keyboard or Narrator path, contrast or text size. Every adaptation can be reverted |
| **Generated interfaces are good but slow.** Raters scored generated pages close to expert-made ones and well above markdown, judged without waiting; generation "can often take a minute or two", and weaker models produced broken output | Leviathan et al., Google 2025 | Module 4 uses fast templates for anything in the moment; generation only for larger workspaces built in the background, checked before showing, with a plain fallback |
| **Learning from one person is slow.** A field bandit for notifications had 2-4 decisions a week per person: it started from population defaults, added parameters only when the data supported them, kept exploring, and warned that its reward was only a proxy | Gonzalez, Abbott et al., 2025 | Swift starts from sensible rules, learns slowly, and never trusts a single reward signal. Counts per context before any model |
| **Calm technology.** Use the periphery; move to the centre only when needed, and back *(summary)* | Weiser & Brown 1995 | Module 3's weights (0 silent … 5 Space) are this scale. Coming back down matters as much as coming forward |
| **Screen capture has to earn trust.** Recall is opt-in, encrypted with keys tied to Windows Hello, filters sensitive content on the device, and lets users exclude apps, pause and delete, and it's still distrusted | Microsoft's Recall design (2024) | C9's bar: off by default, each look gated, filtered before storing, excluded apps, pause and delete |
| **Windows already reports some context.** `SHQueryUserNotificationState` says whether a full-screen app or presentation mode is running | Microsoft Win32 documentation | A cheap, documented first signal for module 1 |

### Is it still current?

Many of these sources are old. Each older finding was checked against 2024-2026 work (the table is at the end of
[`vision-v3-research.md`](vision-v3-research.md)):

- **None is overturned.**
- **Several are strengthened.**
  - Learning from your own reactions: a 2026 local desktop agent learned when help was welcome from engagement and
    dismissals.
  - Triggering on events, not idleness.
  - Gaze as the *referent* for a spoken "this", never the trigger.
- **Two have never been re-tested with LLM assistants:** waiting for breaks, and talking or calls as the busy
  signal. A second pass (2026-12-03) found newer direct evidence for both ideas outside LLM assistants: delivery at
  a break beat immediate delivery in a 2024 lab study and a 2017 field trial with about 680,000 phone users, and
  keyboard, mouse and app-switch activity predicted interruptibility in real offices (about 75%).

Three things are new since 2024 and matter for Swift:

| New finding | Source | What it changes in Swift |
|---|---|---|
| **Approving everything breeds rubber-stamping; risk-gating works only if it flags what you'd flag.** Plan-level review cut exposure to bad agent actions, but once a bad action was on screen people corrected it only 7-26% of the time; more than half of the failures under risk-gating followed an earlier "Approve Similar", and were unsure what "approve similar" covered. Asking only on risky items raised trust and perceived control more than asking every time. 81% preferred checkpoints during a multi-step task to one at the end | Oversight study, 2026 (n = 48); autonomy and personalisation study, 2026 (n = 450); Anthropic, Feb 2026; confirmation-frequency study, CHI 2026 (n = 48) | Supports Swift's levels: level 0 doesn't ask, level 3 always has its own card. A step or plan card must say exactly what it covers. Cards should say *why* this one needs you and what can't be undone |
| **Show background work ambiently; don't trust a green check.** A colour-plus-one-line status, which paused the agent after repeated errors, helped people supervise without hurting their own work. Detailed process traces made people more confident even when the result was wrong | Sidekick, UIST 2026 (n = 30); agent-trace studies, 2026 | The orb and glimpse carry a running task's state. A "done" card says what was checked and what wasn't, never just a tick |
| **An LLM's guess at your interruptibility isn't better than random; passive help is often preferred.** LLM-chosen timing showed no difference from random timing (N = 21, 2026); its estimates matched users' only at r = .13. A proactive assistant doubled discoveries, yet 15 of 24 preferred the passive one (2024) | Desktop timing study, 2026; ArticulatePro, 2024 (from Francis's report) | Module 3's timing is plain rules plus your reactions, never the agent's judgement. Better outcomes don't justify proactivity on their own: the guard rails count as much as the measure |
| **AI summaries mislead, and an "AI" label doesn't help.** 65% of AI summaries got a central detail wrong; a misleading one cut correct recall from 83.6% to 44.8%, labelled or not | Summary-and-memory experiment, 2026 (from Francis's report) | A digest is a view, never the record: the source is one click away, and nothing is acted on from a summary alone |
| **Wait for a break, judged against your own activity, and don't drop what expires.** Delivery at a task boundary lowered workload and made resuming easier (N = 26, 2024) and cut response time by half in the field (about 680,000 users, 2017); deferred alerts were sometimes missed (2019). A status light that called you busy in the top 9% of *your own* keyboard and mouse activity halved interruptions over months (449 workers, 2017). Offers that expired too fast annoyed people (122 people, 30 days, 2025) | Lenz 2024; Okoshi 2017; Blecker 2019; FlowLight 2017; MiWaves 2025 (second pass) | Module 1's busy signal is relative to your own history, smoothed. Each held offer has a maximum wait set by when it stops being useful, and an expired offer goes to a missed list, not the bin |
| **Adapting over months saves effort but doesn't win people over, and wrong guesses compound.** In an 18-month trial (2,616 users), adaptation cut manual steps but didn't keep people; with poor predictions, effort rose over time, and screen-reader users had more work. A copied shortcut was fastest when right and slower than no adaptation when wrong | Romero 2020; Bouzit 2016 (second pass) | Judge adaptation over weeks, not days. A suggestion costs no more than the normal path when it's wrong. No adaptation that adds steps for keyboard or Narrator users |
| **Approve what will happen, not what was asked.** Running an agent's command in a snapshot first and approving the observed effect cut harmful outcomes to 6.7%, against at least 14.8% for six other approvers. Still no user study of tiered approval | Caper, 2026 (benchmark; second pass) | Where an effect can be previewed safely, the card shows it. Level 2 stays rare so its cards get read |
| **Refusals must be enforced in code, and AI summaries labelled.** Companion apps that kept refusals only in the model's prompt didn't reliably honour them. Apple paused AI news-notification summaries after false headlines, then marked summaries and added a per-app off switch | "A Life of Its Own", 2026; Apple, Jan 2025 (press) | Back-off after "no" lives in module 3's code, not in a prompt. Any digest Swift writes is marked as Swift's summary and can be switched off per source |

### How you tell Swift it got it wrong

The research above agrees on one thing: how you react to Swift is the signal it learns from, and different reactions
mean different things. This applies to what Swift does without being asked (offering something, bringing a card
forward, speaking up, changing how something is shown), not to approval cards, where Reject already rejects that one
action. Every reaction works in any mode: a word, a click, a key, later a gesture.

| You | It means | Swift does |
|---|---|---|
| Ignore it | Weak signal: maybe not now | Lets it fade at its timeout into a missed list you can open; doesn't repeat it until the context changes (Lumiere); raises the bar for the next offer (Pu et al.) |
| "Not now", or snooze it | Right thing, wrong time | Holds it until a break or the time you pick ("in an hour", "this evening"); no follow-up prompt (Weber et al.) |
| Dismiss it, or "no" | Not wanted | Drops it, and backs off that kind of thing in that context for a while; counts toward the interruption guard rail |
| "Stop" | End what's running | Cancels that run or speech at once (exists today) |
| "Pause" / "quiet" | Wrong moment for everything | No proactive output for a set time or until you resume; answers you ask for still come; listening rules unchanged |
| "Never do that" / "always do that" | A standing preference | Saved as a rule you can see, edit and undo in "What Swift knows" (from your words, so it's allowed today) |
| Move, shrink, expand or pin it | Wrong place or size | Learns the placement for that context only once it's seen it more than once; a pin freezes it (Gajos et al.: adapt rarely) |
| "Why here?" | Wants the reason | Says the rule or signal that decided, in one line (Amershi G11) |

## 4. How you talk to Swift: voice-native, not voice-only

**Recommendation: speech stays native and first-class, but stops being *the* mode.** Every mode is a peer, any mode
can start, continue or finish a task, and Swift chooses its own output mode the same way it chooses placement.

Why change:

- **Voice fails exactly where an adaptive system matters most:** in a call, in a shared room, while watching
  something, late at night, for long or precise content (a path, an email body, a table). A voice-only Swift has
  to go quiet in those moments. A multimodal one moves to a glance, a card or typing.
- **Output matters as much as input.** Today Swift's output is speech plus a card, always. Choosing between saying
  it, showing it, a sound, a badge or nothing is a module 3 decision, and the most visible way Swift adapts.
- **Your data supports keeping voice.** It's how you actually used Swift. So voice isn't demoted. It just stops
  being required.
- **Research backs this up** (Wickens from the full paper; the other two from summaries):
  - **Speech competes with reading, writing and talking**, but much less with visual or spatial work (Wickens, 2008).
  - **People mix modes in ways systems don't expect** (Oviatt, *Ten Myths of Multimodal Interaction*, 1999). Some
    requests use one mode, some several. Signals in different modes often come one after another, not together.
    Speech isn't automatically the main mode. A system with several modes can be *more* robust than speech alone,
    because each mode helps settle the others' mistakes.
  - **People avoid speaking to assistants in front of others** or about private things (studies of phone and watch
    assistants). So Swift should move to screen and typing when others are around or the content is private.
- **Camera input is promising but has two known traps** (gaze and gesture research):
  - The "Midas touch": looking at something isn't choosing it.
  - "Gorilla arm": holding an arm up in mid-air tires it within minutes.

  The combinations that work use gaze or a pointing gesture to say *which thing*, and a separate deliberate trigger
  (a key, a word) to *act*. For Swift, that means a camera can help resolve "this" or "that card", but never
  approves anything on its own.

The modes, as one set:

| Mode | In | Out | Today | Notes |
|---|---|---|---|---|
| Speech | Wake phrase, hotkey held, follow-up window | Swift's voice | Built | Still the default when nothing argues against it |
| Typing | Typing hotkey, the card's box | Card text | Built | Typed words still never approve (§7) |
| Pointer and keyboard | Clicks, the card's button from the keyboard, drag, pin | Cards, the Deck, pins | Built | The click is the strongest "deliberate" signal |
| Glance | — | Orb, glimpse, badge, sound | Partly (orb) | The low-weight end of module 3 |
| In-app | Selecting text, a file, a window as the subject | Writing into Word or Gmail, attached surfaces | Partly (desktop tools) | "This", "here", "that file" resolved from what's selected |
| Pen and touch | — | — | Not built | Cheap once pointer works on every surface |
| Camera: gestures, gaze, presence | Point, a palm to stop, looking at a card | — | Not built | Later, behind the sensing privacy rule (§7); an example of where v3 can go, not a promise |

Rules for coexistence, so the modes work together seamlessly:

1. **One intake for every mode.** `intake.py` already enforces "one set of rules for every way in"; new modes join
   it, never a second path.
2. **One task, many modes.** Start by voice, add detail by typing, approve with a click. The task (run) is the
   identity, never the mode.
3. **Mode follows context.** In a call, Swift answers on screen; in full screen, voice and orb only; at the desk
   and idle, voice and a card.
4. **Each mode declares what it can prove.** A click is aimed and deliberate. Speech with the hotkey is deliberate.
   A camera gesture is ambient until shown otherwise. Approval rules attach to that, not to a mode's name (§7).

## 5. What leads

**The adaptation loop leads**: modules 3 and 6 first, then 1 and 2, with the modes and surfaces growing as the engine
needs them. The operator roadmap (watchers, recipes, file tools) comes back as *content* the loop presents: a watcher
result is a facet like any other.

*Decided 2026-12-03 (§10, decision 1).*

## 6. The measure, explained

**One goal:** Swift is used on at least **5 days out of 7, for 4 weeks running**.

- **What counts as "used":** a day with at least one request *you* started (wake phrase, hotkey, typing or a click
  to start something). Owner-check sessions are tagged and don't count, so testing can't inflate it.
- **Why days, not requests:** request counts reward testing bursts (236 in one test day). A day you chose Swift over
  Copilot or a chat app is the honest signal, and it's what the v2 test ("after six weeks, do you still reach for
  Copilot?") was really asking.
- **Why 5 of 7, for 4 weeks:** high enough to mean habit, low enough to survive weekends. Four weeks rules out
  novelty.
- **Today's baseline:** 7 days used out of 14 (about 3.5 of 7), from `interactions.jsonl`, counted today.

**Two guard rails,** so that "used" means "helpful" and an adaptive Swift can't win by being pushy:

- **Unwanted interruptions per day:** Swift came forward (voice, a card in front) and within a few seconds you
  dismissed it, moved it, muted it or ignored it.
- **Manual overrides per day:** you changed where, when or how something showed up (moved, pinned, expanded,
  shrank, "be quiet", "show me").

Both should fall as Swift learns. They're counted by module 6, without content, and can't be measured until the
adaptation log is built (§9, step 5). Until then, only days used is counted.

What isn't a measure: findings closed, owner checks passed, commits. They're useful, but they say nothing about
whether you reach for Swift.

## 7. The rules: what carries over to v3

The rules were written for Swift v2: one overlay, voice first, Claude Code as the worker. On 29 Nov they were sorted
into four layers (`action-authority.md` §0). That sorting is what makes them portable: layers 1 and 2 are about
*actions* and carry over almost whole; layer 3 is about *one particular screen* and needs rewriting for v3.

| Layer | v2 content | For v3 | Why |
|---|---|---|---|
| **1. Invariants** (I1-I8) | Authority only from the owner; Swift classifies; approval deliberate (I3), informed and present (I4), exact and once (I5); irreversible, outward and money each on their own (I6); silent acts undoable (I7); privacy (I8) | **Keep I1-I7. Generalise I8.** | I1-I7 say nothing about screens or modes, so they hold in any v3. I8 names audio only. v3 adds the screen (C9) and maybe a camera, so I8 becomes: *raw sensing (audio, screen, camera) never leaves the PC; nothing is sensed hands-free while you're not there; logs hold no content.* |
| **2. Authority policy** | The four levels by reversibility, reach, origin and presence; trust lowers 1 to 0; "ask me about everything" | **Keep, add one class.** | It classifies actions, not presentation. New: **adaptation decisions are their own class**: Swift may change how things are shown without asking (they're reversible and touch only your screen), but no adaptation can hide, shrink away or delay an approval past its expiry, or speak a level-3 action's details aloud where others may hear |
| **3. Interaction policy** | "On screen and in front", typed words never approve, gestures (click, keyboard button, hotkey speech), paying by gesture only, Halo and Deck specifics | **Rewrite as v3 is designed.** | These are v2's answers to "how do we meet I3 and I4?". v3 answers through module 3: "shown to you and you were here" is reported by the presentation owner for any surface. "Typed words never approve" and "paying: a gesture only" stay pinned (you decided that on 29 Nov). New modes declare what they prove (§4 rule 4); a camera gesture approves nothing until a design review shows it deliberate and aimed |
| **4. Implementation** | `intake.approves`, `drawn.Drawn`, the gateway, the journal | **Keep the owners, change one interface.** | `intake.approves` stays the one decider. It stops taking `in_front=` and asks module 3 instead |
| **Memory and learning** | Memory written only from your words or an approved card; a learned example can only make Swift ask, never act | **Split in two. Your decision.** | For *actions*, keep it exactly. For *presentation*, v3 has to learn from your behaviour, or it isn't adaptive. Proposal: presentation preferences may be learned from overrides without a card, if they stay in layer 3, are listed in "What Swift knows", can be reset, and never touch module A. This loosens `interaction-layer.md` decision 6 ("learned placements only from your Yes") |
| **The process** | Owner checks for everything; every finding a register entry; a second reviewer for any product-rule change; S1-S3 | **Slim it down.** | ~330 hand checks don't scale. v3: module 6 measures instead; owner checks only for the core path and for each layer-1 or layer-2 change; findings below high wait; a second reviewer only for layers 1 and 2, design review for layer 3 (as decided 29 Nov) |

Francis accepted the I8, adaptation-class and learning-from-overrides changes on 2026-12-03 (§10, decision 4),
but none is in force until its ADR is written and reviewed. Each row that changes behaviour is its own decision, and the layer-1 and
layer-2 rows need an ADR and a second reviewer.

## 8. Everything planned, and where it goes in v3

Everything v2 planned (product-direction §8, the handoff §4, the ADRs), mapped onto the modules. **Out** means out
until the date or trigger given; nothing is dropped, and every design stays in `docs/`.

| Planned | Status | In v3 it becomes | When | Why not now |
|---|---|---|---|---|
| Run records, memory store, `WorkerTask`, step grant | Built | Modules 2, 6 and A's base | Now | — |
| Halo, the Deck, pins, History, B4 layouts | Built | Module 5 surfaces and module 4 shapes | Now, re-driven by module 3 | — |
| `session.py` split | Not built | Happens through module 3: presentation decisions move out first | With step 5 | It's the same work, so do it once |
| Settings in Swift's own store, settings by voice | Not built | Module 2 (your preferences, with provenance) | With step 5 | Needed by module 3, so not out |
| Quiet modes, call detection (ADR-014 L3) | Partly (`calls.py`, off) | Module 1 signals plus module 3 rules | With step 5 | Not out: these are the first context signals |
| The interaction layer's nine decisions | Waiting | Module 3 and 5 design | Before step 5 | Not out: they're the design for step 5 |
| One screen snapshot (review item g), table of lifetimes (h) | Half built | Module 5's acknowledgement for module 3 | With step 5 | Only if module 3 needs them |
| Notifications at rest, "while you were away" | Not built | Module 3's timing: "at a break" and "digest" | After step 5 | Needs the engine to decide timing, or it's another hard-coded place |
| **Watchers v1** (boss emails, tech news) | Not built | Content for module 3: a watcher's result is a facet | After 2027-03-01, or once module 3 runs | Watchers start runs you didn't ask for, the most interrupt-heavy feature there is. Without an engine to decide when to show them, they'd add the noise the guard rails measure |
| **Recipes from runs** ("every Friday") | Not built | Content; recipes run through module A unchanged | After watchers | Same reason, and a recipe is only worth making from something you already use daily |
| **The Swift window** (Activity, What Swift knows, What Swift may do) | Not built | Module 6's report and module 2's "What Swift knows", on a module 5 surface | Partly in step 5 (the report), the rest after | The report is needed early; a full settings window isn't |
| **File tools (W2)** and the authorised-scope ADR | Not built | Content; new action kinds in module A | After 2027-03-01, or when a daily task needs one | New action kinds mean layer-2 work and a second reviewer, slowing the loop. The scope ADR waits for W2 by your 29 Nov decision |
| **C9 screen awareness** | Design on a branch | Module 1's richest signal | After step 6, with I8 generalised | Highest privacy risk. Windows Recall's 2024 backlash shows the bar: off by default, behind Windows Hello, encrypted, private windows excluded, and still distrusted. Module 3 must first work on the cheap signals (presence, app kind, calls, `SHQueryUserNotificationState`), or there's nothing to use the screen for |
| **Calls work** beyond the design; the two parked `agents/` branches | Design merged; branches parked | Module 1 (detecting) and module 3 (holding, quiet) | With step 5 | They hard-code call holds in another place; module 3 should own that decision, then they're rebased onto it |
| **Context-aware speech** step 2 (monitor), step 3 (model) | Step 1 built | Module 5 (speech in), better with module 1's context | After step 5 | Speech already works well enough for daily use; a better model doesn't help if Swift isn't used |
| **Camera, pen, touch** | Not built | Module 5 modes, module 1 sensing | Camera after C9; pen and touch any time cheap | Camera needs I8 generalised and a design review for what it can prove |
| **Learned adaptation** (counts, Bayes, a bandit) | Not built | Module 2 and 3, learned | After about a month of log data | Nothing to learn from until module 6 logs; learning on no data is guessing |
| Cheap web lane, second worker, suggestions from patterns (L1), Gmail extension | "Later, on a trigger" | Workers behind module A; L1 is module 2 | Unchanged: on their triggers | Their triggers haven't appeared |
| **Operating web apps from inside the browser** (added 2026-12-04, Francis) | Not built; ADR-012 lists a Chrome extension | Workers behind module A: a Swift extension in Edge (the default browser) sets fields and clicks in the page's code, with no cursor, focus or mouse. It replaces the UI Automation fill of Gmail's compose window, which failed in the campaign (CAMP1-01, CAMP1-02, RA-19). Limited to sites the owner approves; what it reads is worker-read content and never acts by itself; sends and submits stay level 3. Alternative: Playwright on a separate Edge profile the owner signs in to | Step 9, first among content if the log shows web apps are needed often | Email already works through Swift's own send card and the Gmail API (decided 2026-12-04). A new way to act on the owner's accounts needs its own ADR and a second reviewer, which would slow the loop now. About 1 to 2 weeks plus the ADR |
| **A desktop of Swift's own** (added 2026-12-04, Francis) | Not built | Workers behind module A: a virtual machine or second Windows session where Swift clicks and types, checking each step and retrying, while the owner uses their own desktop | With the phone entrance (campaign idea, 2026-12-03), after v3 is on `main` | Several weeks plus an ADR, and gigabytes of disk and memory with its own sign-ins and updates (Windows Sandbox is lighter but forgets everything). It's also what lets Swift do screen work while the PC stays locked, so it belongs with the phone idea |
| Phone, voice ID, offline, smart home, messaging, connector host, Apple Calendar, parity, cross-platform | Deferred in v2 | Modes, sensing or workers | After v3 is on `main` | Each widens Swift; v3 needs depth first. Cross-platform can't start while the platform layer is still moving |
| New explorations and direction documents | — | — | After adoption, only for v3 modules | Every earlier direction added breadth; this one has to finish first |
| New owner checks | — | Module 6 replaces most | Only the core path, and one per layer-1 or layer-2 change | 217 were never run; adding more doesn't make them run |
| Findings below high | 127 open in all | — | When they stop daily use, or on v3's paths | The register grows faster than it closes |

## 9. The order, and where the work lives

**Branches:**

- `main` stays **today's Swift (v2)**: what you use daily. It only gets fixes found by the core-path campaign. Since
  `main` is never pushed, today's state is backed up as a branch, `backup/v2-2026-12-03`, pushed to GitHub.
  `origin/main` then changes only through merged pull requests.
- A long-lived **`v3`** branch, cut from `main`, pushed to GitHub. Each piece of v3 work is its own branch, opened
  as a pull request into `v3` and reviewed there. Fixes on `main` are merged into `v3` regularly.
- **`v3` becomes `main`** when it does everything the core path does and the measure holds on it. You decide when.

**Order:**

1. **Adopt this page** (you), and the push rule in `CLAUDE.md`.
2. **Core-path campaign on `main`**: the 22 checks in the appendix, in one or two sittings, with `/campaign`.
3. **Fix what it finds on `main`**: critical and high only, one finding per commit.
4. **Design module 3** (a few days): decide the interaction layer's nine questions, the facets, the first plain
   rules, and the adaptation-decision class (§7). This is the one new design document allowed.
5. **On `v3`, build modules 3 and 6** (2 to 3 weeks):
   - One presentation-policy owner, outside `session.py`: facet, urgency and context in; mode, weight, timing and
     place out. `TAKES_FRONT`, the shrink, due timing, call holds and the anchor move into it. It should delete more
     code than it adds.
   - `intake.approves` asks it "shown and present?" instead of taking `in_front=` (layer 1 and 2 work: a failing
     test first, a second reviewer).
   - The adaptation log and a weekly report.
   - Built-in comparisons: waiting for a break is now the default (the second pass found direct evidence for it).
     For low-stakes items, Swift varies only what research hasn't tested: whether a held offer has a deadline, and
     how long it lives, keeping content and mode the same. The log shows which one you respond to better (see the
     research notes).
6. **Use `v3` daily** as soon as step 5 runs, and watch the measure. If you aren't reaching for Swift, finding out
   why comes first.
7. **Modules 1 and 2:** the context snapshot, activity with confidence, presentation preferences from overrides.
   Then the modes grow (§4).
8. **Learn within bounds** after about a month of log data: counts per context first, always explainable and
   reversible, never touching module A.
9. **Then content:** watchers, recipes, file tools, C9, and operating web apps from inside the browser (§8), in the
   order the log shows you need them. A desktop of Swift's own comes later, with the phone entrance.

## 10. Decisions (accepted 2026-12-03)

Francis went through each decision on 2026-12-03 and accepted every recommendation.

| # | Decision | Answer |
|---|---|---|
| 1 | **What Swift is** (§2) and **what leads** (§5) | The definition in §2 as written. **The adaptation loop leads**: modules 3 and 6 first; the operator roadmap comes back as content |
| 2 | **Modes** (§4) | **Voice-native, not voice-only**, as written: every mode a peer, Swift chooses its output mode, voice the default, typed words and the camera never approve. The camera stays an example, not a commitment |
| 3 | **The measure** (§6) | **5 of 7 days for 4 weeks**, with the two guard rails once the adaptation log exists. No numeric target for the guard rails |
| 4a | **I8** (§7) | **Generalise to all raw sensing** (audio, screen, camera) |
| 4b | **Adaptation decisions** (§7) | **Their own class**, needing no approval, with hard limits: never hide, shrink away or delay an approval past its expiry; never speak a level-3 action's details where others may hear; never add steps for keyboard or Narrator users |
| 4c | **Learning presentation** (§7) | **Learn from overrides without a card**: listed in "What Swift knows", resettable, only after repeats, never touching module A. Action memory unchanged. Loosens `interaction-layer.md` decision 6 |
| 5 | **The out list** (§8) | **Accepted as written**; nothing brought forward. (The two "after 2026-03-01" dates were a typo for 2027-03-01, now corrected) |
| 6 | **The freeze** | **Accepted**: until step 5 is merged into `v3`, no findings work below high (blockers to daily use still fixed), no new owner checks except the core path, no new explorations except module 3's design |

Decisions 4a-4c each need an ADR and a second reviewer before they're built (§9 step 4).

Also decided on 2026-12-03: **pushing is allowed to any branch except `main`**; `main` changes only through a
reviewed merge. `CLAUDE.md` says so (merged 2026-12-03).

## Appendix: the core-path campaign (on `main`)

Only what you'd use every day. Setup for each is at its section in
[`owner-checks.md`](../testing/owner-checks.md). Chosen from each check's title and first step.

| Area | Checks | What it proves |
|---|---|---|
| Ways in | [1](../testing/owner-checks.md#check-1), [2](../testing/owner-checks.md#check-2), [44](../testing/owner-checks.md#check-44), [16b](../testing/owner-checks.md#check-16b), [112](../testing/owner-checks.md#check-112) | Wake phrase, a follow-up without it, the hotkey, typing, a mumble |
| Swift's own lanes | [71](../testing/owner-checks.md#check-71), [100](../testing/owner-checks.md#check-100), [393](../testing/owner-checks.md#check-393) | A timer, a missing detail asked for, Wi-Fi off asks and a held "yes" approves |
| Answers from the agent | [19](../testing/owner-checks.md#check-19), [17](../testing/owner-checks.md#check-17) | A quick answer, a long run |
| Calendar | [29](../testing/owner-checks.md#check-29), [4](../testing/owner-checks.md#check-4), [34](../testing/owner-checks.md#check-34), [36](../testing/owner-checks.md#check-36) | Look, add, undo, reject |
| Email | [37](../testing/owner-checks.md#check-37), [395](../testing/owner-checks.md#check-395) | A send card to a contact; an address that isn't a contact asks |
| You're away | [12](../testing/owner-checks.md#check-12), [13](../testing/owner-checks.md#check-13), [61](../testing/owner-checks.md#check-61), [485](../testing/owner-checks.md#check-485) | Locking, coming back, a timer due while locked, a yes said as the screen locks (RV-15) |
| Just merged | [484](../testing/owner-checks.md#check-484) | Clearing kept answers (REV-KEPT-1, REV-KEPT-2) |

The other ~310 checks are archived, not deleted. One comes back only when v3 work touches its path.

## Sources

Besides Swift's own documents and the ChatGPT report *Beyond Static Interfaces*:

- Horvitz, [Principles of Mixed-Initiative User Interfaces](https://erichorvitz.com/chi99horvitz.pdf), CHI 1999.
- Horvitz et al., [The Lumiere Project](https://arxiv.org/abs/1301.7385), UAI 1998, and Horvitz's
  [Lumiere page](https://www.erichorvitz.com/lum.htm).
- Adamczyk and Bailey, [If Not Now, When?](https://hci.rwth-aachen.de/materials/conferences/CHI2004/1p271.pdf),
  CHI 2004; Iqbal and Bailey, [breakpoint detection](https://experts.illinois.edu/en/publications/understanding-and-developing-models-for-detecting-and-differentia/),
  CHI 2007, and the [OASIS framework](https://ideals.illinois.edu/items/83111).
- Gajos et al., [Predictability and Accuracy in Adaptive User Interfaces](https://kgajos.seas.harvard.edu/papers/kgajos-chi08-predictability.pdf),
  CHI 2008, and [Exploring the Design Space for Adaptive GUIs](https://kgajos.seas.harvard.edu/papers/kgajos-avi06.pdf),
  AVI 2006; Findlater et al., [Ephemeral Adaptation](https://www.cs.ubc.ca/labs/edapt/papers/findlater2009.pdf), CHI 2009.
- Weiser and Brown, [Designing Calm Technology](https://www.johnseelybrown.com/calmtech), 1995.
- Amershi et al., [Guidelines for Human-AI Interaction](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/),
  CHI 2019.
- Pu et al., [Assistance or Disruption?](https://arxiv.org/abs/2502.18658), CHI 2025; the
  [proactive agents field map](https://github.com/tao-hpu/awesome-proactive-agents).
- Oviatt, [Ten Myths of Multimodal Interaction](https://cacm.acm.org/research/ten-myths-of-multimodal-interaction),
  CACM 1999.
- Studies of voice assistants in public: [smartphone assistants and social acceptability](https://informahealthcare.com/doi/abs/10.1080/10447318.2014.986642),
  [a survey of virtual personal assistants](https://ar5iv.arxiv.org/html/1807.04606).
- Gaze and gesture: [EyeTAP and the Midas touch](https://ar5iv.arxiv.org/html/2002.08455),
  [gaze and hand fatigue](https://arxiv.org/abs/2603.15991), [EyePointing](https://www.medien.ifi.lmu.de/pubdb/publications/pub/schweigert2019eyepointinga/schweigert2019eyepointinga.pdf).
- Google Research, [Generative UI](https://research.google/blog/generative-ui-a-rich-custom-visual-interactive-user-experience-for-any-prompt/), 2025.
- Wobbrock et al., [Ability-Based Design](https://makeabilitylab.cs.washington.edu/media/publications/Wobbrock_AbilityBasedDesignConceptPrinciplesAndExamples_TACCESS2011.pdf),
  TACCESS 2011.
- Windows Recall's changes after the backlash: [IT Pro](https://www.itpro.com/uk/security/microsoft-backtracks-on-windows-recall-feature-amid-industry-outcry),
  [TechTarget](https://www.techtarget.com/searchsecurity/news/366588749/Microsofts-Recall-changes-may-be-too-little-too-late).
- Microsoft, [SHQueryUserNotificationState](https://learn.microsoft.com/windows/win32/api/shellapi/nf-shellapi-shqueryusernotificationstate).

- Read in full since draft 2 (details in [`vision-v3-research.md`](vision-v3-research.md)):
  Horvitz, Koch, Apacible, [BusyBody](https://www.erichorvitz.com/busybody_cscw.pdf), CSCW 2004;
  Fogarty et al., [Predicting Human Interruptibility with Sensors](https://interruptions.net/literature/Fogarty-TOCHI05.pdf), TOCHI 2005;
  Mark, Gudith, Klocke, [The Cost of Interrupted Work](https://www.interruptions.net/literature/Mark-CHI08.pdf), CHI 2008;
  Pielot et al., [Beyond Interruptibility](https://minoskt.github.io/papers/UbiComp17_Engagement.pdf), IMWUT 2017;
  Iqbal and Bailey, [Oasis](https://www.interruptions.net/literature/Iqbal-TOCHI10.pdf), TOCHI 2010;
  Weber et al., [Snooze!](https://interruptions.net/literature/Weber-MobileHCI18.pdf), MobileHCI 2018;
  Wickens, [Multiple Resources and Mental Workload](https://interruptions.net/literature/Wickens-HF08.pdf), Human Factors 2008;
  Gonzalez, Abbott et al., [a notification bandit in a field trial](https://arxiv.org/abs/2511.08719), 2025;
  [When2Talk](https://arxiv.org/html/2609.12503), 2026;
  Microsoft, [Recall's security and privacy architecture](https://blogs.windows.com/windowsexperience/2024/09/27/update-on-recall-security-and-privacy-architecture/).

- The two research reports Francis ran: [`vision-v3-literature-review.md`](vision-v3-literature-review.md) (17
  items) and [`vision-v3-literature-review-2.md`](vision-v3-literature-review-2.md) (the ten gaps; numbers are the
  report's, not re-read here).

**How these were read:** the papers above, and those listed earlier on this page, were read from their full text
(extracted from the PDFs on the PC), except: Oviatt 1999 (the publisher refused the fetch), Weiser and Brown 1995,
the studies of voice assistants in public, and the gaze and gesture papers, which rest on summaries and are marked
*(summary)* in §3a. Lee and See 2004 on trust in automation couldn't be fetched (behind a login) and isn't used.
