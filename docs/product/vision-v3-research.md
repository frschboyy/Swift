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
