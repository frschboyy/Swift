# Vision v3: research notes (2026-12-03)

What each source behind [`vision-v3.md`](vision-v3.md) §3a actually says, from its full text. Numbers are as the
papers state them. *Inference:* marks Swift's reading of a result, not the paper's claim.

**How it was read:** each PDF's text was extracted on the PC and read in full. Tables that extracted badly were
skipped, and only figures given in the prose are quoted. **Not read in full:** Oviatt 1999 (the publisher refused the
fetch), Lee & See 2004 (behind a login), Weiser & Brown 1995, and the studies of voice assistants in public and of
gaze and gesture input. What §3a says about these comes from summaries, and it's marked there.

## Deciding whether to interrupt at all

**Horvitz, *Principles of Mixed-Initiative User Interfaces*, CHI 1999.** A design paper built on LookOut, a
scheduling add-on for Outlook. It has no user study.
- **Twelve principles**, among them:
  - consider uncertainty about the user's goals;
  - time services by the user's attention;
  - use dialogue to resolve key uncertainties;
  - allow efficient invocation and termination;
  - minimise the cost of poor guesses;
  - scope the service to the uncertainty ("doing less" but correctly);
  - socially appropriate behaviour;
  - remember recent interactions;
  - keep learning by observing.
- **The model:** an action's expected utility, given the evidence, is set against that of not acting. Adding
  dialogue gives two probability thresholds: below the first, do nothing; between the two, ask; above the second, act.
- **How the thresholds move:**
  - Deeper focus on another task raises the threshold.
  - More free screen space lowers it.
  - A rushed user lowers it.
- **Who sets them:** the user can set the thresholds directly.
- **Timing is learned:** how long LookOut waits before offering grows with message length, fitted from how long the
  user took before invoking it themselves. How long an offer waits before timing out depends on how likely the user
  is to want it.
- **Spoken answers:** its animated character accepted "yes / sure / do it" and "no / not now / go away".

**Horvitz et al., *The Lumiere Project*, UAI 1998.** Wizard-of-Oz studies (sample size not given) and Bayesian models
over about 40 Excel problems.
- **Signals:** menu searching, dwelling on objects, sudden pauses, undo or closing a dialog unused, inefficient
  command sequences, words in a query, and a profile of the user's competence.
- **Two separate estimates:** what the user needs, and whether they'd *welcome* help now. Help appeared on its own
  only above a threshold set by the user, with a "volume" slider for it. Ignored help timed out "after a brief
  apology" and wasn't offered again until the likely topics changed.
- **Experts were wrong often enough** that they learned to phrase advice conditionally and in small steps.
- **No accuracy figures.**
- **What shipped:** the Office Assistant dropped the user profile and the expected-utility autonomy. Horvitz's
  project page says the Office team put "a relatively simple rule-based system" on top to bring the character
  forward, which he worried would be distracting.

**Horvitz, Koch, Apacible, *BusyBody*, CSCW 2004.** Four Microsoft employees, several weeks each.
- **Training:** a random, rate-limited pop-up asked "busy or not busy?", and the user could snooze the questions. A
  Bayesian network was learned per person.
- **Accuracy:** 0.87, 0.70, 0.85 and 0.71.
- **Strong features:** app and window-title focus, switch rates, time of day, day of week. Others: typing and mouse,
  meetings, detected speech, location.
- **Cost:** interruption cost was expressed as willingness to pay ($1 when busy, $0 when free). Alerts above a
  threshold the user sets are kept in a journal instead of shown.
- **Limits:** n = 4, self-reported labels, no live test.

**Fogarty, Hudson et al., *Predicting Human Interruptibility with Sensors*, TOCHI 2005.** Four office workers, 602
hours of recordings, 672 self-reports. Sensors were simulated by people coding the recordings, apart from one
microphone test.
- **People are poor judges:** human observers did no better than chance on the 5-point scale (30.7% against 29.4%).
  On "highly non-interruptible or not" they scored 76.9% against 70.6% chance.
- **Models do better:** 82.4% (decision tree) and 81.25% (naive Bayes) against 68.0% chance.
- **Talking and the phone dominate.** All 30 top features related to the telephone or talking. A single "anybody
  speaking" sensor reached 75.9%. Talk, phone, keyboard, mouse and time of day together reached about 79%. A real
  microphone's silence detection matched people.
- **Their suggestion:** use the estimate to choose *how subtly* to interrupt, and let the user shift one threshold.
- *Inference:* for Swift, someone talking or a call in progress is the strongest veto on speaking aloud.

**Pielot et al., *Beyond Interruptibility*, IMWUT 2017.** 337 Android users over four weeks, 78,930 notifications.
"Engagement" meant tapping optional content, which happened 4.3% of the time.
- **Sensing alone barely helped:** 197 phone-use features raised precision from 4.3% to 7.1%.
- **The user's own reaction history helped most.** Adding four features from it (their mean conversion rate, last
  response, slow and fast rolling means) raised precision to 21.8%, "over 5-fold", and recall to 0.54.
- **Some people almost never engage:** 80 participants never did. Staying quiet for them is a sanctioned outcome.

**Mark, Gudith, Klocke, *The Cost of Interrupted Work*, CHI 2008.** 48 participants answering emails.
- **Faster but worse off:** interrupted people finished *faster* (22.77 minutes uninterrupted, against 20.31 and
  20.60) and wrote less, but reported more stress, frustration and effort after only 20 minutes.
- **Same topic didn't help:** interruptions on the same topic cost no less than ones on another topic.
- *Inference:* task output hides the cost of interruptions. Learn from reactions (dismissed, snoozed, ignored), not
  from task performance.

## Choosing when

**Adamczyk & Bailey, *If Not Now, When?*, CHI 2004.** 16 participants, 3 tasks; interruptions at the best, worst or
random moment, or none.
- **The best moments** (between fine units of the task, where observers agreed) cut annoyance by 56% against the
  worst and 43% against random. Frustration was 49% higher at the worst moment. The best moments "conveyed 43% more
  respect" than the worst.
- **Worst-timed interruptions were rated worse than random.**
- **Resumption lag** showed no difference, but it was only logged to the second.

**Iqbal & Bailey, *Oasis*, TOCHI 2010.** Detects breaks in work on the fly, from global Windows input and window
events plus application plug-ins. It keeps a 30-second history of events and checks it every few seconds.
- **Three sizes of break:**
  - Coarse: switching to another app.
  - Medium: switching between files in a project.
  - Fine: editing to compiling.
- **Detection is weak for new users:** with the default models, only 40-43% of their breaks were found, and the
  kind of break poorly. A model of "is this a break, any kind" did better (52-59%).
- **The study:** 16 users, two hours each. Holding notifications for the next break cut frustration by 20% and
  reaction time by 25% against delivering at once, with only about 90 seconds of delay on average.
- **Matching items to breaks:**
  - General interest: the next coarse break.
  - Relevant but not urgent: the next medium break.
  - Relevant and can't wait: the next fine break.
  - Urgent: any break.
- **Every item has a maximum wait,** then it's delivered anyway.

**Weber et al., *Snooze!*, MobileHCI 2018.** A year in the wild (295 active users, 1,191 snoozed notifications) plus
a one-week study with 16 participants.
- **What and when:** people snoozed messages, calendar items and email. 79% came back the same day and 16% the next
  day; more than two days was rare. The favourite choices were 5 minutes, 1 hour and the next full hour; in the
  evening, "tomorrow morning". 463 notifications were snoozed more than once, mostly calendar items.
- **What annoyed them:** a "snooze?" prompt shown after dismissing.
- **What they asked for:** snoozing on the item itself, rules ("personal things after work"), an end-of-day summary,
  snoozing a whole app.
- *Inference:* "not now" must be one action on the item itself, separate from dismissing, with options that follow
  the day.

**Wickens, *Multiple Resources and Mental Workload*, Human Factors 2008.**
- **Four dimensions:** stages, codes (spatial or verbal), modalities (hearing or seeing) and visual channels. The
  more two tasks differ on them, the better they share attention.
- **Speech and reading compete:** both are linguistic, so they share the verbal code, even across modalities. The
  verbal code also covers *action*, so Swift speaking competes with the user speaking.
- **Separating channels doesn't stop interruptions.** "Auditory preemption" can pull attention whatever the channel.
- *Inference:* speech fits best while the user does spatial or visual work, and worst while they read, write, type
  prose or talk. Whether to interrupt and which mode to use are separate decisions.

**When2Talk, arXiv 2609.12503 (2026),** read from its HTML; the results came from a summary, so they are less
certain. 41 participants in a VR passenger simulation. Context-sensitive speech (now, 20 s later, or silent) was rated
much less interrupting than speaking at every event (2.14 against 3.71) and more appropriate. Trust didn't change. A
held-back message lost no usefulness.

## Adapting the interface

**Gajos et al., *Exploring the Design Space for Adaptive GUIs*, AVI 2006.** Two experiments: 26 participants, then
8 at 30% and 70% accuracy.
- **Copying beat moving:** an interface that *copies* predicted items into a separate, labelled area ("Split") was
  liked most and cost least. Moving items around wasn't rated above no adaptation. Highlighting was "very
  distracting".
- **Why:** Split leaves the familiar layout alone (spatial stability), and users can choose whether to use it.
- **On the 2004 split-menu study:** it found adaptive menus no faster, and customisable ones preferred. Gajos et al.
  put the difference from earlier positive results down to *how often* the interface adapted: once a session helped,
  every interaction hurt.

**Gajos et al., *Predictability and Accuracy in Adaptive UIs*, CHI 2008.** 23 participants, accuracy 50% or 70%,
predictable or random adaptation.
- **Accuracy drove use and speed.** Use of the adaptive toolbar rose from 70.6% to 86.4%.
- **Both raised satisfaction.** Predictability had no effect on speed.
- **Neither substitutes for the other:** "improvements to one of these factors cannot fully offset the losses to the
  other." The crossover point is unknown.

**Findlater et al., *Ephemeral Adaptation*, CHI 2009.** 48 participants.
- **The design:** predicted items appear at once while the rest fade in over 500 ms.
- **Results:** faster than a static menu at 79% accuracy, no slower at 50%. Plain highlighting didn't speed people up,
  though some liked it.
- **The cost of a wrong guess is small**, because nothing moves.

**Amershi et al., *Guidelines for Human-AI Interaction*, CHI 2019.** 18 guidelines tested by 49 practitioners on 20
products (785 examples).
- **The guidelines, by phase:**
  - Initially: make clear what it can do (G1), and how well (G2).
  - During interaction: time services by context (G3), show relevant information (G4), match social norms (G5),
    mitigate biases (G6).
  - When wrong: efficient invocation (G7), dismissal (G8) and correction (G9); scope services when in doubt (G10);
    explain why (G11).
  - Over time: remember recent interactions (G12), learn from behaviour (G13), update and adapt cautiously (G14),
    encourage granular feedback (G15), convey consequences of actions (G16), provide global controls (G17), notify
    about changes (G18).
- **Most violated:** G2, G11 (explanation) and G17 (global controls).
- **Hard to test in one session:** G3 matters most for proactive products, and G10 and G14 need evaluation over time.

**Pu et al., *Assistance or Disruption?*, CHI 2025.** 18 computer science students; Python tasks; GPT-4.
- **Conditions:** prompt-only, proactive, and proactive with a visible presence (an AI cursor and a "thinking"
  bubble).
- **Of 398 proactive interventions:** 53.3% helped, 12.1% disrupted, 34.7% were ignored.
- **Task boundaries were "the most effective design principle overall":** after running the program, a multi-line
  paste, a new line after a comment.
- **Idleness wasn't:** idle triggers "were not effectively operationalized", because idle often means thinking.
- **Back-off:** each ignored prompt added 30 s (idle) or 15 s (selection) to the threshold. The user's own input
  cancelled pending agent actions.
- **Disruption (1-7):** prompt-only 1.56, proactive 4.61, with presence 3.78. The last two didn't differ
  significantly.
- **Control:** 6 of 18 worried about losing control, and half became reviewers of the agent's work.
- **Authors' advice:** match salience to the action's significance, and let users set proactivity per stage.

**Wobbrock et al., *Ability-Based Design*, TACCESS 2011.** Seven principles:
- Stance: ability (focus on what users *can* do, required) and accountability (change the system, not the user,
  required).
- Interface: adaptation (self-adaptive or adaptable, recommended) and transparency (inspect, override, discard,
  revert, store, preview and test adaptations, recommended).
- System: performance (monitor, model and predict it, recommended), context (sense it and anticipate its effects,
  recommended) and commodity (cheap, available hardware, encouraged).

**Leviathan et al., *Generative UI*, Google 2025.** Raters compared results without waiting for them to be
generated.
- **Elo:** human expert sites 1756, generated UI 1711, markdown 1460, top search result 1355, plain text 1219.
- **Head to head:** generated UI beat markdown 82.8% of the time; experts beat generated UI 56% of the time.
- **Speed:** generation "can often take a minute or two" (about half with streaming).
- **Errors:** weaker models produced broken output (29-60% for the Gemini 2.0 models). Post-processors fix known
  faults.

**Gonzalez, Abbott et al., arXiv 2511.08719 (2025).** A design paper for a contextual bandit deciding whether to send
a health notification. It's a trial design, not results.
- **Very few decisions:** 2-4 decision points a week per person.
- **The method:** Thompson sampling, starting from the population and personalising as data comes in. Model terms
  are added only when every cell has enough observations. The send probability is capped at 0.95, so it keeps
  exploring.
- **A warning about rewards:** "the user opened the app" can mislead as behaviour changes, and bandits ignore the
  burden of being notified.
- *Inference:* for one owner, learning starts from sensible defaults, adds a parameter only when the data supports
  it, and treats its reward as a proxy.

**Microsoft, Recall's security and privacy design** (Windows blog, 27 Sep 2024, and the support page on filtering).
- **Off unless chosen:** opt-in; if not chosen, nothing is captured.
- **Protected storage:** snapshots and the index are always encrypted, with keys bound to the TPM and Windows Hello,
  used only inside a secure enclave. Each view needs Windows Hello.
- **Filtering:** a sensitive-content filter (passwords, ID numbers, card numbers) is on by default and runs on the
  device. Apps and sites can be excluded. Private browsing is never saved.
- **User controls:** pause from the tray, delete by time, app or site, and set retention.

## Is the older research still relevant? (checked 2026-12-03)

Many of the sources above are 15-25 years old, before LLM agents, always-on screen context and today's notification
load. Each older finding was checked against 2024-2026 work. **How the new work was read:** most recent papers were
read from their arXiv HTML pages; for several, only the first part loaded verbatim and later sections came from a
summary, so their numbers are marked *(partly verified)* and need checking before they're quoted elsewhere.

| Older finding | Verdict | What the newer work says |
|---|---|---|
| Decide by expected utility: nothing, ask, act (Horvitz 1999) | **Holds, untested in new form** | No 2024-26 paper tests it directly. Recent agents use a cost-benefit prompt ("only when the benefit clearly outweighs the cost", Coco 2026) or a learned trigger. A small learned gate beat an LLM at deciding *when* (AUC 0.738 against 0.668) and ran in about 14 ms on a laptop instead of about 1.2 s *(partly verified)*. The framing stands; the machinery got cheaper |
| Interrupt at breaks, not mid-task (Adamczyk & Bailey 2004; Iqbal & Bailey 2010) | **Holds, not re-tested** | No new experiment compares breaks with immediate delivery for LLM assistants. Recent studies still time help to task boundaries (Pu 2025) and "natural breaks" (the 1,000-personas paper, 2026), and an in-car study found that delaying speech cut perceived interruption with no loss of usefulness (When2Talk 2026). Batching notifications three times a day made people feel more attentive, productive and in control than delivery as usual, while turning them off entirely raised anxiety and fear of missing out (Fitz et al. 2019, n = 237, 2 weeks) |
| Idle is a poor trigger (Pu 2025) | **Holds** | Recent desktop agents trigger on events, not idleness, and use idle time only for background work (Coco 2026; ProAgentBench 2026) |
| Your reaction history predicts best (Pielot 2017) | **Holds, strengthened** | Coco (2026), a local desktop observer, learned when help was welcome from engagement and dismissals: over a week with 10 people, its accuracy rose from 0.199 to 0.515 (macro F1). Personas work (2026) adapted on the device from accept, reject and ignore, and treated *ignore* as ambiguous, weighted low. Neither compared against a plain per-user acceptance rate |
| Talking and calls are the strongest busy signal (Fogarty 2005) | **Probably holds; context changed** | No recent replication found. Today calls are mostly on the PC (Teams, Zoom), which makes the signal easier to read (microphone in use, call apps) than in 2005. Recent work moved to screen content, with ProAgentBench using 1 Hz screenshots *(partly verified)*: richer, but far more invasive |
| Copy, don't move; adapt rarely (Gajos 2006, 2008; Findlater 2009) | **Holds; not superseded** | 2025-26 LLM personalisation papers report systems, not controlled comparisons of moving against copying. Nothing found contradicts the older results. Generative UI (2025) makes layouts *possible* to generate, not shown to be *better* in the moment |
| Speech competes with verbal work (Wickens 2008) | **Holds (a theory of attention, not of technology)** | In an LLM dashboard assistant, voice was valued for speed, chat for step-by-step guidance and highlighting for orientation (Hey Dashboard, CHI 2026, six participants used it). Voice works best when paired with something shown |
| People mix modes; gaze isn't choosing (Oviatt 1999; gaze research) | **Holds, and LLMs change the use** | With an LLM resolving "this", all 12 people in GazePointAR (CHI 2024) used gaze with speech, and none pointed; gaze served as the *referent*, never the trigger, which avoids the Midas touch. Apple's gaze-and-pinch works the same way: eyes say which, a pinch acts. Adding hand demonstrations to speech raised task completion from 47% to 89% ("Just Like This", 2026, n = 12) *(partly verified)* |
| Snooze follows the day (Weber 2018) | **Holds** | Companion apps now space out offers after a refusal, but many enforce it only in the model's prompt, where it's advisory, not in code ("A Life of Its Own", 2026) |
| Generated UI is good but slow (Leviathan 2025) | **Current** | Published as a preprint in Feb 2026; still "a minute or more" |
| Ability-based design (Wobbrock 2011), Amershi guidelines (2019) | **Hold** | Principles, not technology claims. Amershi's most-violated guidelines (explain why, global controls) are still what recent agent studies ask for |

### New since 2024, and what it adds

- **Approvals for agents.** Four oversight designs for computer-use agents were compared with 48 people (2026)
  *(partly verified)*:
  - Plan-level review reduced exposure to bad actions (odds ratio 0.24, v2 of the paper).
  - Once a bad action was visible, users corrected it only 7-26% of the time.
  - Of 109 failures, 56% involved late or no approval, and 53% of the failures under risk-gating followed an earlier "Approve Similar".
  - Repeated approvals led to rubber-stamping, and people were unsure what "approve similar" covered.

  A separate study (n = 450) found that asking only for risky items, rather than every time, lowered privacy concern
  and raised trust and perceived control. Anthropic's data (Feb 2026) shows experienced users auto-approving more
  (about 20% of sessions rising to over 40%) but also interrupting more, and argues that approving every action adds
  friction without necessarily adding safety. In another study, 81% preferred checkpoints *during* multi-step tasks
  to confirming only at the end (CHI 2026, n = 48).
- **Watching an agent while you work.** An ambient status display (colour plus one line, with automatic pause after
  repeated errors) raised secondary-task scores without hurting the main task ("Sidekick", UIST 2026, n = 30)
  *(partly verified)*. Process traces made people *more confident* even when the output was wrong (g = 0.85), so a
  green check can mislead (2026) *(partly verified)*.
- **AI summaries of notifications can be wrong in public.** Apple paused news notification summaries in January 2025
  after false headlines, then labelled summaries in italics and added a per-app off switch (press reports).
- **Memory and personalisation.** Users' mental models of LLM memory are "diverse and often incomplete" (HAIPS 2025,
  n = 18, from its abstract). Refusals and boundaries need enforcing in code, with what the assistant stored shown to
  the user ("A Life of Its Own", 2026).

**Not read:** Pfeuffer et al.'s gaze-and-pinch principles (the link returned 404); the HAIPS 2025 memory study (403);
a 2025 study of breakdowns with LLM voice assistants. The search found no 2023-26 replication of the interruptibility
or breakpoint studies with LLM assistants. That's a real gap, and one Swift's adaptation log could help fill.

## Cross-check with Francis's research report (2026-12-03)

Francis's own research tool read the items this page couldn't. Its report is kept as
[`vision-v3-literature-review.md`](vision-v3-literature-review.md). It read the full text of the partly verified
2026 papers, so its numbers replace the ones above where they differ. The corrections are already made above.

**What it confirms:**
- Coco's figures: macro F1 from about 0.18 to 0.48. It also shows Coco's adapted observer still had a false-alarm
  rate of 0.52: precision 0.78, but recall only 0.25.
- Sidekick, the trace studies and "Just Like This" match the earlier reading.

**What it adds that changes the design:**

1. **An LLM judging your interruptibility wasn't better than random.** In a 2026 desktop study (N = 21), timing
   chosen by an LLM showed no difference from random timing in reaction time, score, annoyance or concentration. The
   LLM's estimates correlated with users' own only at r = .13. A 2026 office study (N = 39) found self-rated
   interruptibility didn't match measured disruption, and individual differences dominated.
   - *For Swift:* don't hand the timing decision to the agent. Module 3 decides with plain rules first, and learns
     per person from reactions.
2. **Proactive help can work better and still be disliked.** A proactive voice-and-chart assistant produced twice
   the discoveries of a passive one, yet 15 of 24 people preferred the passive one, calling it disruptive,
   irrelevant and "too fast" (ArticulatePro 2024).
   - *For Swift:* outcomes alone don't justify proactivity. The guard rails (interruptions, overrides) carry equal
     weight.
3. **AI summaries mislead, and labels don't help.** In a 2026 experiment, 65% of AI summaries got at least one
   central detail wrong. After a misleading summary, correct recall fell from 83.6% to 44.8%. Labelling it as AI made
   no difference (46.3% against 43.4%), and trust didn't predict being right. In a related study, people agreed with
   wrong answers 68-83% of the time, and clicked the sources only 22-28% of the time.
   - *For Swift:* a digest is a view, never the record. The source stays one click away, and nothing is acted on from
     a summary alone.
4. **Oviatt in full.**
   - Only 19% of commands were multimodal, even when people preferred multimodal input. It was mostly for spatial
     commands (51-77%), almost never for general actions.
   - When modes came one after another, the gap averaged 1.4 s, and all were within 4 s.
   - The modes complement each other (the pen gave locations, speech gave the verb and subject) rather than repeat.
   - Each person had a stable integration style that showed early.
   - The 41% error-reduction figure comes from a later summary, not the 1999 article.
   - *For Swift:* fuse "this" with what's on screen within a few seconds, and learn each person's style.
5. **Lee & See (2004):** design for *appropriate* trust, not more trust. Show past performance and intermediate
   results, and make capability specific to function and context.
   - *For Swift:* "how well Swift does this" belongs on cards and in "What Swift knows" (Amershi G2 again).
6. **Pfeuffer & Gellersen (2024):** eyes select, hands confirm. Turn gaze on at the moment of the pinch, and never
   treat gaze as approval.
7. **LLM memory (HAIPS 2025, n = 18):**
   - People want consent at the moment something is remembered, a review step before it's kept, edit and delete,
     incognito contexts, and to see which memory shaped a response.
   - They doubt that deleting really deletes.
   - *For Swift:* this matches Swift's rule that memory comes only from the owner's words or an approved card. Add
     "which memory shaped this answer".
8. **LLM voice assistants (Mahmood 2025, n = 20):**
   - 38% of turns had an underlying error and 11% broke down, most often from transcription.
   - Users recovered mainly by repeating themselves.
   - Waits over 2 s called for a filler.
9. **Others nearby:** people trusted a physical mute more than a software one, and wanted a non-voice path for
   personal, health, account and purchase requests.

**Where the evidence stands on Swift's seven rules** (the report's synthesis, which this page agrees with):

| Rule | Evidence |
|---|---|
| Volunteer help only at task boundaries, never on idle | Partly supported; never directly tested against immediate help with LLM assistants |
| Every offer has a maximum wait | Open: design precedents only (Oasis's windows, Coco's expiring offers) |
| Copy, don't move, when adapting the layout | Supported by the 2006-2009 studies; no recent test |
| Learn mostly from the user's own reactions | Partly supported (Coco, Pielot), with the caveat that trust is shaped by more than reactions |
| Voice during visual work, a card during reading, writing or talking | Partly supported by modality fit (Wickens, Oviatt, Hey Dashboard); never tested directly |
| Gaze or pointing only as the referent, never approval | Supported by design evidence (Pfeuffer, GazePointAR, "Just Like This") |
| Approval by risk level, not every action | **Best supported** (Lee & See, the oversight studies, the autonomy study, Anthropic) |

**The gaps are Swift's opportunity.** No study has randomised immediate against break-timed against
break-plus-deadline delivery for an LLM assistant. None has tested maximum waits, or presentation that changes over
weeks, in a real field deployment. Swift's adaptation log can run exactly those comparisons on one owner, with the
content, mode and action held constant.

## Second pass: the gaps (Francis's SciSpace report, 2026-12-03)

Francis ran a second, targeted pass on the ten gaps the first report left. It's kept as
[`vision-v3-literature-review-2.md`](vision-v3-literature-review-2.md). The run stopped when the tool's credits ran
out, so the report was put together from the tool's tables: 828 papers, 424 relevant, 30 read in full. Two key
papers (Okoshi 2017, Züger 2018) come from search-index copies of the full text, not a download. **I haven't re-read
any of these papers**: the numbers below are the report's, and it marks which ones it read in full.

**What changed, gap by gap:**

| Gap | Before | Now | Strongest evidence | For Swift |
|---|---|---|---|---|
| Q1 Now vs at a break | Partly supported | **Direct** for now vs break; nothing on adding a deadline | Lenz 2024 (N = 26, mixed reality): break delivery lowered workload and frustration, made resuming easier, and people felt more in control. Okoshi 2017 (about 680,000 phone users, 21 days): break delivery cut response time 49.7% and raised engagement | Hold non-urgent offers for a break by default. The deadline is still a design assumption, but two studies say why it's needed: deferred alerts got missed (Blecker 2019) and late prompts lost value (Piersigilli 2026) |
| Q2 Copy vs move | 2006-2009 only | **Indirect**, newer, same direction | Bouzit 2016: a copied shortcut was fastest when right (1.8 s vs 14.7 s) but slower than no adaptation when wrong (20.9 s); Ji 2025: keeping positions beat reflowing; Majrashi 2019: duplicated beat moved; Norrie 2016: the further items moved, the slower people got | Copy, don't move. And a suggestion must cost no more than the normal path when it's wrong |
| Q3 Busy from PC signals, in the field | One couldn't beat guessing | **Direct** | Züger 2018 (13 developers, 2 weeks): keyboard and mouse features predicted interruptibility at 74.8%. FlowLight 2017 (449 workers, 4 weeks to 13 months): busy = the top 9% of *your own* activity, smoothed over 3 minutes; interruptions fell from 4.1 to 2.2 a day; 78% kept it. Meyer 2020: task switches detected at 84%, within 1.6 minutes | Module 1 can use keyboard, mouse and app-switch activity, measured against your own history, not a fixed bar. Good enough to rank moments, not to trust blindly. Mostly developers, so check it on you |
| Q4 Ambient status in daily life | Lab only | **Indirect** (none for agents) | FlowLight: an automatic status light tolerated for months. Jakobi 2018 (12 homes, 2 years): people wanted detail at first, then "tell me only when something's wrong" | The orb uses a few states (idle, working, needs you, done, failed), never needs reading, and opens a card for detail. Expect your use to move toward exceptions |
| Q5 Presentation adapting over weeks | Nothing over 5 days | **Direct**, mixed | Romero 2020 (2,616 transit-app users, 18 months): adaptation cut manual effort (0.39 vs 0.93 selections a session) but didn't keep people; when predictions were poor, effort *rose* over time; screen-reader users had more effort. Mikusz 2021: 40% still used personalisation after three weeks | Adapt slowly and reversibly; judge it over 3-4 weeks, not the first week (the measure's 4 weeks fits). Accessibility users get no adaptation that adds steps |
| Q6 Summaries of personal messages | No study on personal messages | **Direct**, small | Chen 2025 (79 users, a week): people wanted three disclosure levels per source (that something came / the gist / all of it). Chen 2026 (pilot, 3 people): went back to the source for 43% of items. Genes 2025: 6% of clinical handoff summaries had safety errors, from missing context | Matches "a digest is a view". Add: summarise a thread, not each message; the disclosure level is set per source; a spoken summary says where and when each item came from |
| Q7 A maximum wait | Open | **Indirect** | NotiModes 2020 (4 weeks): people chose holds of 0 to 421 minutes and wanted per-app and per-person exceptions. MiWaves 2025 (122 people, 30 days): people complained items expired too fast | Each offer's maximum wait comes from when it stops being useful (the meeting starts, the file closes). An expired offer goes to a list you can look at, not the bin |
| Q8 Voice vs card by activity | Never compared | **Direct**, mostly driving | Reicherts 2022: during visual analysis, a voice agent got 78% more questions and fewer ignored prompts than a screen agent. Rajan 2016: any notification distracts; holding for low load helped visual ones only | Supports voice during visual work. Timing still matters whichever mode is used |
| Q9 Gaze as referent, not approval | Design principle | **Direct** for referent plus a separate confirm | Severitt 2025 (N = 52): dwell to confirm gave the most wrong selections (171 vs 21), yet was rated least frustrating. Lystbæk 2022: gaze sped selection but raised errors (2.7-6.6% vs 0.8%). Only one study (driving, abstract only) used gaze as approval | Unchanged and stronger: gaze says *which*, a separate act approves. What people prefer here isn't what's safe |
| Q10 Approval by risk level | Best supported, no taxonomy | **Indirect**: frameworks and benchmarks, no user study | Caper 2026: run the command in a snapshot first and approve the *observed effect*; harmful outcomes 6.7% vs at least 14.8% for six other approvers. It cites a 93% approval rate for one product's permission prompts (secondhand) | Where an effect can be previewed safely, the card should show what *will* happen, not what was asked. Keep level 2 rare so its cards are read |

**Contradictions the report found.** Deferring helps but deferred things get forgotten (fix: a deadline plus the
missed list). People want longer expiry windows, while short deadlines get *user* tasks done (different things: one
is Swift's offer, the other your own task). The fastest adaptation is the one that hurts most when wrong. People
prefer the confirmation that makes the most mistakes.

**Where Swift's seven rules stand now:**

| Rule | Before | Now |
|---|---|---|
| Volunteer only at task boundaries | Partly supported | **Supported** (Lenz, Okoshi); the deadline is still untested |
| Every offer has a maximum wait | Open | **Indirectly supported**: the length is open, but needed (Blecker, MiWaves) |
| Copy, don't move | Older studies only | **Supported** by newer, indirect studies |
| Learn mostly from your own reactions | Partly supported | Partly supported; FlowLight's per-person thresholds add to it |
| Voice during visual work, a card during reading, writing or talking | Partly supported | **Supported** for the voice half (Reicherts); the card half rests on Wickens |
| Gaze only as referent | Design evidence | **Supported** by experiments |
| Approval by risk level | Best supported | Best supported in principle; **still no user study** of tiered approval |

**What's still untested anywhere:** adding a deadline to break delivery; how long an offer should live; an ambient
display of *agent* status in daily use; presentation adapting over weeks on a desktop assistant; and tiered approval
with real users. These are what Swift's own log can answer.
