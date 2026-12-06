# Targeted Literature Review — second pass (recovered report)

*Voice-native desktop assistant: one Windows PC, one person, months of use; background AI agents, proactive offers, adaptive presentation (voice, cards, small status display), approval before risky actions.*

## How this was recovered

- The SciSpace agent run "Targeted Literature Review" stopped when the free-tier 100 credits ran out, just before it wrote the final report. The "Final Files" folder was empty, and downloads of the 106 working files are behind the paid plan.
- The 14 combined paper tables were copied by hand from SciSpace's free in-app previews: title, year, authors, venue, relevance score/tag, reasoning, and abstract. Four tables are **truncated to their top-ranked rows**: T09 AI message summaries (88 of 245), T12 spoken vs visual (53 of 211), T13 gaze selection/confirmation (58 of 239), T14 risk-based approval (53 of 273). Every row SciSpace tagged *Highly Relevant* was captured in all 14 tables, so the missing rows are lower-ranked ones.
- DOIs, full author lists and open-access (OA) links come from OpenAlex, Crossref, Semantic Scholar, arXiv and Unpaywall, matched on title and year. The workbook `Targeted_Literature_Review_tables.xlsx` has the details.
- This report follows the original prompt. Numbers appear only where the full text (PDF/HTML) was actually read. Other sources are marked **abstract only**. Sources from the first pass are excluded (see the end). Where an OA copy existed but the server refused automated download, the source is listed under ACCESS FAILURES.
- Counts: 828 unique papers across the 14 tables after de-duplication; 424 tagged Highly or Partially Relevant. Of those 424, 366 have a resolved DOI, 268 have an open-access link, and 46 could not be matched in any database. 30 key papers were read in full text for this report (marked [FT]). Other cited papers are marked [AO].
- Evidence labels: **[FT]** = full text read (source given); **[AO]** = abstract only; **(older)** = before 2015.

---

## Q1. Immediate vs task-boundary vs boundary-with-deadline delivery

**Verdict: DIRECT (for immediate vs boundary only). NO MATCH FOUND for a boundary-with-deadline arm.** No study in the tables compared all three conditions.

**Sources**
- **Lenz, Fender, Chatain & Holz (2024), IEEE TVCG.** DOI 10.1109/TVCG.2024.3372034. [FT: author PDF, static.siplab.org]. Mixed-reality workspace, N=26, within-subjects. Task deliveries arrived either mid-task ("synchronous", i.e. immediate) or at the end of each task ("asynchronous", i.e. at the task boundary). Overall completion time did not differ. The writing task was faster with boundary delivery (p<.001, d=0.81). Raw NASA-TLX workload was higher with immediate delivery (p=.009), as were its Performance, Effort and Frustration subscales. With boundary delivery, tasks felt easier (p=.026), participants felt more confident (p<.001), resuming was easier (p<.001), they felt more in control of timing (p<.001), and they were more willing to use it daily (p=.007). "Keeping track of what to do" was not significant (p=.735). There was no deadline condition.
- **Okoshi, Tsubouchi, Taji, Ichikawa & Tokuda (2017), PerCom.** DOI 10.1109/PERCOM.2017.7917856. [FT excerpt: academia.edu copy via search index; the IEEE copy is paywalled]. Production Yahoo! JAPAN Android app, about 680,000 users, 21 days. News notifications were either delayed to a detected breakpoint or delivered immediately. User response time fell 49.7%. For example, mean response to the 8 AM push was 1,490 s with breakpoint delivery vs 3,306.9 s with immediate delivery. Content access gained 1.91% on average over 21 days, and the engagement gap between groups grew over the study. No explicit maximum delay was reported in the excerpt read.
- **Piersigilli et al. (2026), Applied Sciences.** DOI 10.3390/app16125755. [FT: MDPI HTML]. VR autonomous-driving passenger scenario, N=28, within-subjects. Proactive AI prompts came before, during, or after driving events, with modality held constant. Timing affected every measure (p<0.001, partial η² 0.35–0.59). Before and During beat After on trust, usefulness and satisfaction. During carried the highest cognitive load (During vs After dz=0.92).
- **Blecker et al. (2019), JMIR.** DOI 10.2196/12469. [FT: Europe PMC PMC6492060]. 12 inpatient providers, counterbalanced order. Interruptive alert at order entry vs non-interruptive sidebar alert. Qualitative findings: the interruptive alert impeded workflow and providers asked to defer it. 7/12 did not quickly notice the non-interruptive alert, and deferred items were sometimes forgotten.
- **Plabst (2025), PhD thesis (AR notifications).** DOI 10.25675/3.025626. [FT: mountainscholar PDF]. Indirect evidence on resumption cost. A visual cue at the interruption point cut resumption lag (t(80)=2.893, p=.005). Without a cue, lag grew from 15 s to 45 s interruptions (Exp. 2 length effect F(1,37)=76.689, p<.001).
- Also relevant, abstract only: Okoshi et al. 2015 *Attelia* (DOI 10.1109/PERCOM.2015.7146515) [AO]; Peck et al. 2015, adaptive vs immediate notification timing driven by brain-computer-interface workload sensing (DOI 10.1109/MC.2015.315) [AO; the author PDF returned HTTP 500]; *Examining the Effect of Interruptions at Different Breakpoints and Frequencies Within a Task* (Human Factors 2021, DOI 10.1177/00187208211009010) [AO].

**Design paragraph.** Make *hold-to-boundary* the default for non-urgent offers. The best controlled evidence (Lenz 2024) shows lower workload and frustration and easier resumption when deliveries wait for the task boundary. The field evidence (Okoshi 2017) shows faster responses and more engagement than immediate delivery. On a PC, the boundary detector can use app switches and pauses in input (see Q3). The literature does not test the "boundary with deadline" arm, so the deadline is a design assumption. Two findings argue for one: Blecker found that deferred or quiet items get missed, and Piersigilli found that late ("after the event") prompts lose value. Give every held offer a maximum wait tied to when its value expires (see Q7). When the deadline hits, surface the offer on the low-cost channel (status display or card) instead of speaking it. Add a resumption cue ("you were editing X") after any spoken interruption (Plabst 2025).

## Q2. Copying vs moving in adaptive layouts (Gajos/Findlater replications)

**Verdict: INDIRECT ONLY.** No 2015–2026 replication of Gajos/Findlater's split (copy) vs moving (relocate) comparison was found. The closest studies compare designs that keep the original layout stable against designs that reflow or relocate it.

**Sources**
- **Bouzit, Calvary, Coutaz, Chêne, Petit & Vanderdonckt (2016), BCS HCI.** DOI 10.14236/ewic/hci2016.26. [FT: author PDF, iihm.imag.fr]. Both adaptive menus keep the original menu and *copy* predicted items into an overlay prediction window. "Shortcut" jumps straight to the item; "Step-by-Step" keeps level-by-level navigation consistent with the original. 13 participants × 50 trials on smartphones. With correct predictions: Shortcut 1.77 s, Step-by-Step 6.42 s, control 14.73 s. With wrong predictions: Step-by-Step 14.51 s vs Shortcut 20.94 s (worse than the static control), and errors 4.46 vs 13.46.
- **Ji et al. (2025), Cognitive Research: Principles & Implications.** DOI 10.1186/s41235-025-00668-9. [FT: PMC12401781]. Foldable-phone icon remapping. Keeping icons in their spatial positions beat reflowing them in order. Exp. 1, N=40, small→large screen: 937 vs 1,063 ms; large→small: 809 vs 873 ms; F(1,39)=50.52, p<.001, η²p=.564. Familiarity with the old layout narrowed the gap (Exp. 2, N=29).
- **Majrashi (2019), IJHCS.** DOI 10.1016/j.ijhcs.2019.06.001. [AO]. Cross-device menus, 72 + 20 participants. Users performed better with *redundant* menus (items duplicated on both devices) than with *complementary* ones (items moved), and better with consistent item order.
- **Norrie et al. (2016), IJMHCI.** DOI 10.4018/IJMHCI.2016070101.oa (Crossref lists it as issued Oct 2015). [AO]. Adaptive Android home screen, 12 participants. Selection time correlated with how far items moved in the previous adaptation. Stable or alphabetical order and an easy-to-understand model improved times and ratings.
- **Gajos & Chauncey (2017), IUI**, "The Influence of Personality Traits and Cognitive Load on the Use of Adaptive User Interfaces". [AO; tagged Low by SciSpace, and a DOI was not resolved by the API pass]. A follow-up of Gajos's split (copy) interface. It reports that secondary-task cognitive load lowered use of the adaptive features only slightly, and that the benefit varies with personality.

**Design paragraph.** Never move a card, button or result the user has already learned. Copy predicted items into a separate "suggested" strip and leave the canonical position untouched. Every study above points the same way: duplication (Majrashi), position invariance (Ji) and minimal displacement (Norrie) all help. Bouzit adds the key risk: a direct jump to a prediction is fastest when right but worse than no adaptation when wrong. So the suggestion strip should be additive, and acting on it should be no more costly than the normal path when the prediction misses. Treat "copy, don't move" as well supported. Treat precise gains for a desktop voice assistant as untested.

## Q3. Field interruptibility from passive PC telemetry

**Verdict: DIRECT.**

**Sources**
- **Züger, Müller, Meyer & Fritz (2018), CHI.** DOI 10.1145/3173574.3174165. [FT read through the search-index copy of the ZORA PDF. The box could not download ZORA (TLS failure) and ACM DL returned 403]. Two-week field study, 13 professional developers, per-person random-forest models (interruptible / not). Computer-interaction features reached 74.8% accuracy vs 68.3% for biometrics; combining them gave 75.7%.
- **Züger et al. (2017), CHI, FlowLight.** DOI 10.1145/3025453.3025662. [FT: author PDF boyangcs.github.io]. Busy state computed from keyboard/mouse activity relative to the user's own history. Top 9% = busy, top 4% = do-not-disturb. The pilot's 13%/5% thresholds switched to busy too easily. Smoothing: more than 3 minutes of activity to become busy. 449 knowledge workers in 12 countries, at least 4 weeks (some up to 13 months). In 36 valid logs, interruptions fell from 4.1 to 2.2 per day (−49%, p<.000001); severe interruptions also fell (p<.001). 78.0% wanted to keep using it.
- **Shiratori, Fujimoto & Fujita (2020), IEICE Trans. Inf. & Syst.** DOI 10.1587/transinf.2019EDP7168. [FT: J-STAGE PDF]. Real office PC logs from 13 workers. Features: application type, operation rate, keystroke/click ratio, app-switch frequency. The model predicts how long a worker will *stay* uninterruptible. Leave-one-subject-out correlations between predicted and actual were above 0.3 for every participant; median actual 539 s vs predicted 519 s. A real-time variant uses only the first 3 minutes.
- **Meyer et al. (2020), IEEE TSE.** DOI 10.1109/TSE.2020.2984086. [FT: IEEE OA PDF]. 25 professional developers, two field studies. Task switches were detected from computer interaction with 84% accuracy and task types with 61%, within 1.6 minutes of the true switch on average.
- **Kobayashi et al. (2015, HCII; 2019, IEEE Access).** DOIs 10.1007/978-3-319-20901-2_34 and 10.1109/ACCESS.2019.2928696. [AO]. An email-delivery mediator holds mail until PC-activity-estimated interruptibility is high, especially at app switches. In real-office trials it shifted notifications toward breakpoints and reduced feelings of hindrance, but some deliveries still landed at low-interruptibility moments.
- **Tell et al. (2015), ICGSE, Approximator.** DOI 10.1109/ICGSE.2015.16. [AO]. Laptop-only sensing (key logger, mouse, webcam face detection) to estimate interruptibility.

**Design paragraph.** Passive PC telemetry is a usable but imperfect interruptibility signal. Field accuracy is in the mid-70s% for binary interruptibility (Züger 2018) and about 84% for detecting task switches (Meyer 2020). That is good enough to *rank* moments, not to guarantee them. Implement: (a) per-user relative thresholds, like FlowLight's top-9%/top-4% of the user's own activity distribution, with smoothing so state does not flicker; (b) app-switch and idle-gap events as the boundary trigger for Q1; (c) a predicted-remaining-focus estimate (Shiratori) so a held offer can be scheduled, not just blocked. Keep a manual override, since all of these systems still misfire.

## Q4. Ambient status displays for background agents

**Verdict: INDIRECT ONLY.** No field deployment of an ambient display showing the state of *background AI agents* was found. Long-term ambient displays exist for user availability, home energy and smart-home state.

**Sources**
- **FlowLight (Züger et al. 2017, CHI).** DOI 10.1145/3025453.3025662. [FT, as in Q3]. A physical LED status light driven automatically from PC activity. Large, long field deployment (449 users), with 46–49% fewer interruptions. 57.9% said colleagues respected the light, and 78.0% wanted to keep it. This is the best evidence that an automatic peripheral status indicator is tolerated over months, although it signals the *user's* state, not an agent's.
- **Hoggenmueller, Wiethoff & Tomitsch (2018), PerDis.** DOI 10.1145/3205873.3205876. [FT: LMU PDF]. A low-resolution lighting display of household energy data, deployed in 3 households for two months in total. It was preferred over the commercial web dashboard, and in 2 of 3 homes it was mainly used by a family member who had not used the dashboard. Dashboard use did not change in 2 of 3 homes.
- **Schwarzer et al. (2016), Ambient Surfaces in Scrum teams** (DOI 10.1145/2971485.2971493) [AO]: a long-term ambient build/status display in a company team space. **Müller et al. (2016), Ambient Timer** (DOI 10.1145/2914920.2915003) [AO]: a peripheral light counting down to the next appointment; users felt less distracted than with regular reminders. **Mennicken et al. (2016), Casalendar** (DOI 10.1145/2858036.2858168) [AO]: smart-home state shown in a calendar, 2 homes for one month. **Jakobi et al. (2018)** (DOI 10.1145/3287049) [AO]: 12 households over 2 years; people first wanted detailed system-state information from a web dashboard. Later they moved to "management by exception" on mobile or ambient displays, paying attention only when something went wrong.

**Design paragraph.** Use the small status display as a FlowLight-style glanceable channel. Keep a small vocabulary of states (idle, working, needs you, done, failed). Drive it automatically and never require it to be read. Jakobi's two-year study suggests people want detail early and attention-by-exception later, and Hoggenmueller shows an ambient display can reach people a dashboard does not, so support drill-down from the status display to a card. Because no study tests ambient displays for *agent* progress, treat specifics as hypotheses for a diary study: whether "needs approval" should pulse, how many concurrent agents one display can carry, and whether colour alone is enough.

## Q5. Presentation that adapts over 2+ weeks

**Verdict: DIRECT** (few studies, mixed results).

**Sources**
- **Romero, Steinfeld et al. (2020), MobileHCI.** DOI 10.1145/3379503.3403536. [FT: author PDF cs.cmu.edu]. Public transit app, 18-month A/B test, 2,616 users (1,314 adaptive vs 1,302 non-adaptive), with ML-pre-applied route filters. Adaptive users made fewer manual filter selections per session (0.39 vs 0.93). When predictions were poor, filtering and navigation *increased* over time. Abandonment did not differ (log-rank p=.51); the adaptive group dropped out 3% faster in the first 100 days. Blind users had more navigation effort under adaptation.
- **Mikusz et al. (2020/21), ACM TOCHI.** DOI 10.1145/3418352. [FT: Lancaster eprints]. Display personalisation over 165 days: 24,673 requests across 44 campus displays. People used it for factual information (live transport). Only 40% of users still made requests after three weeks.
- **Mehrotra, Hendley & Musolesi (2019), CHIIR, NotifyMeHere.** DOI 10.1145/3295750.3298932. [FT: author PDF]. 57,242 notifications from 24 users over 21 days. Individual models predicted which device a notification would be handled on, with 82% specificity and 91% sensitivity. This is an offline evaluation, not a live adaptive UI.
- **Hanheide et al. (2017), HRI**, an adaptive robotic info-terminal in a care home (long-term; learns when, where and how to offer information). DOI 10.1145/2909824.3020228. [AO; figshare returned 403]. **Myers et al. (2018)**, adaptable utterances in voice UIs (CEUR Vol-2082) [AO; CEUR returned HTTP 500].

**Design paragraph.** Long-term adaptation can cut effort, but it does not by itself retain users, and bad predictions compound (Romero). Engagement with personalised content also decays sharply after about three weeks (Mikusz). For a months-long desktop assistant: adapt slowly and reversibly; log every adaptation so the user can see and undo it ("I started reading summaries aloud because you skipped cards while typing"); hold back adaptation for edge populations such as screen-reader users; and evaluate any adaptive presentation for at least 3–4 weeks before trusting first-week gains. Per-user models of *where/which channel* (NotifyMeHere) are feasible from about three weeks of logs.

## Q6. AI summaries of notifications/messages

**Verdict: DIRECT** (small and early studies). Most rows in the table are benchmark NLP papers with no user evaluation.

**Sources**
- **Chen, Wang, Lee, Lin, Chou et al. (2025), PACM HCI (MobileHCI).** DOI 10.1145/3743703. [FT: author PDF people.cs.nycu.edu.tw]. NotiSummary, an Android app that summarises a user's own notifications with gpt-3.5-turbo-16k. In-the-wild: 130 installs, 107 requested a summary, 79 adult users analysed, and 21.52% (17) customised prompts. 20 interviews after a week of use. Users wanted three priority types and three disclosure levels (presence only / gist / full content) depending on criticality, and worried about summaries that ignore earlier conversation context.
- **Chen et al. (2026), CHI EA, "Clear Yet Insufficient".** DOI 10.1145/3772363.3798322. [FT: author PDF]. LLM task extraction from notifications. 3 participants over 3 days, so treat it as a pilot. About 19.67 items per day; items were rated clear and correct, yet users went back to the source notification for 42.86% of extracted items because rationale, urgency or ownership was missing.
- **Genes et al. (2025), Applied Clinical Informatics.** DOI 10.1055/a-2681-5008. [FT: PMC12473522]. GPT-4 emergency-department handoff summaries, 50 cases. Median quality and usefulness 4/5. 6% (3/50) had safety concerns (stability mischaracterised, imaging wrongly reported as pending, fluids that were never given). 42% of comments raised accuracy concerns. Errors were traced to an incomplete source snapshot.
- **Wang et al. (2023), NotiSummary, UbiComp adjunct** (DOI 10.1145/3594739.3610702) [AO; ACM DL returned 403]. **EmailSum, Zhang et al. 2021** (DOI 10.18653/v1/2021.acl-long.537) [AO]: an email-thread summarisation benchmark with no user study.

**Design paragraph.** Offer summaries as a *layer over* sources, not a replacement. Every summarised item needs one-tap or "open it" access to the original, because users return to sources for a large share of items (42.86% in a small pilot), and clinical summaries carried 6% safety-relevant errors that came from missing context. Summarise across a thread or conversation, not per notification. Let the user choose the disclosure level per source (presence / gist / full). Never let a summary alone trigger an action that needs approval (Q10). Spoken summaries should name the source and age of each item.

## Q7. Expiry or maximum wait for offers

**Verdict: INDIRECT ONLY.** No controlled test of how long a proactive *offer* should stay valid was found. The evidence comes from notification-delay modes, expiring JITAI prompts, and human deadlines.

**Sources**
- **Poguntke et al. (2020), Mensch und Computer, NotiModes.** DOI 10.1145/3404983.3410006. [FT: LMU PDF]. 4-week field study, N=13 (52 interviews), plus a focus group (N=7). Three hold modes: Fixed Interval (59 min), User-Defined (default 10 min), and Sender-Dependent (59 min unless the sender asks for immediate delivery). Users who adjusted the delay chose 0 to 421 minutes. They wanted per-app delays and exceptions for people or keywords, and feared missing urgent items.
- **Ghosh et al. (2025/26), MiWaves JITAI pilot.** DOI 10.1007/978-3-032-27582-0_15 (arXiv 2502.17645). [FT: arXiv PDF]. N=122, 30 days. Check-ins and messages expired after a set window (user-chosen 2-hour morning and evening windows plus a 1-hour grace period). 77% engagement. 8 participants explicitly complained that items expired too fast and asked for 3–4 hour windows.
- **Lieberman et al. (2021), Scientific Reports.** DOI 10.1038/s41598-021-93334-1. [FT: PMC8260724]. Preregistered RCT, n=7,711 mailed screening kits. 3-week completion: no deadline 4.7%, 1-week deadline 9.7%, 3-week deadline 7.2%. A short deadline alone matched a small financial incentive (9.1%).
- **Mukhdoom & Villarama (2025).** DOI 10.64780/msl.v1i1.110. [FT; low-visibility publisher, treat with caution]. Lab RCT N=120: constant vs 15-minute batched notifications. Field A-B-A design N=100: 30–60 min batching plus focus blocks. Notification rate fell about 50% and EMA stress fell about 6.5 points, partly reverting at washout.
- Abstract only: **Dingler & Pielot (2015)**, attentiveness to mobile messaging (DOI 10.1145/2785830.2785840) [AO]; **Huang et al. (2021)**, MOOC deadline calls-to-action (DOI 10.1287/isre.2020.0974) [AO]; **Guan et al. (2023)**, a 30-day voucher deadline (DOI 10.1016/j.socscimed.2023.116331) [AO]. *Weber et al. 2018 "Snooze!" appears in the tables but is a first-pass source and is excluded.*

**Design paragraph.** Give each offer a *value-based* expiry, not one global timeout. A held offer's maximum wait should come from when it stops being useful (meeting start, file closed, message answered). Where that is unknown, use defaults the evidence brackets: users tolerated holds of tens of minutes to a few hours (NotiModes, MiWaves), and too-short expiry windows caused frustration (MiWaves). When an offer expires, do not silently drop it: move it to a reviewable "missed offers" list. MiWaves users disliked losing the chance to respond, and Blecker found deferred items get forgotten. Allow sender- or category-specific exceptions for urgent items (NotiModes). Lieberman's deadline effect applies to *user* tasks the assistant reminds about, not to the assistant's own offers. A short explicit deadline can raise completion there.

## Q8. Voice vs visual output by concurrent task

**Verdict: DIRECT** (mostly driving and dual-task lab studies; little desktop office work).

**Sources**
- **Reicherts, Rogers, Capra, Wood, Duong & Sebire (2022), ACM TOCHI.** DOI 10.1145/3484221. [FT: UCL Discovery accepted manuscript]. 18 pairs (9 voice / 9 screen) doing collaborative visual data analysis with a prompting agent. With the voice agent: 96.97% vs 89.39% of visualisations explored (p=.017), 78% more questions (p=.002), more turn-taking (p=.026), and fewer prompts ignored (4.56% vs 9.30%, descriptive).
- **Rajan, Selker & Lane (2016), AutomotiveUI.** DOI 10.1145/3003715.3005413. [FT: CMU PDF]. N=20 on a driving-like tracking task; notifications were audio or visual, either mediated by task load or not. Attending to notifications was distracting regardless of modality. Mediation reduced steering deviation for *visual* notifications (18.15% vs 19.81%, p=.001) but not audio ones, and helped comprehension only for visual notifications.
- **Plabst (2025)** [FT, see Q1]: for *handling* AR notifications, touch beat gaze and voice input.
- Abstract only: **Wijayanto et al. (2020)**, visual-only vs auditory-only vs audiovisual navigation and situational awareness (DOI 10.1007/978-3-030-63335-6_39) [AO]; **Ward et al. (2023)**, dual-task interference with auditory vs visual word delivery during manual tracking (DOI 10.1177/21695067231192613) [AO]; **Zhao et al. (2024)**, visual vs auditory instructions for space-station procedures (DOI 10.34133/space.0130) [AO; server returned 403]; plus many driving take-over-request modality studies in table T12.

**Design paragraph.** Choose the channel from what the user is doing. When the eyes are busy (reading, writing, working in a visual tool), voice delivers prompts with less disengagement and more uptake (Reicherts). When the user is talking or listening (calls, meetings, dictation), use visual cards or the status display. Even so, any notification costs attention whatever the modality (Rajan), so the timing rules in Q1/Q3 still apply. Visual notifications especially benefit from being held to low-load moments. Keep spoken output short and send detail to a card.

## Q9. Gaze/pointing as referent vs as approval

**Verdict: DIRECT for gaze as referent with separate confirmation. INDIRECT for gaze as *approval* of consequential actions** (one driving study, abstract only).

**Sources**
- **Severitt et al. (2025), Frontiers in VR.** DOI 10.3389/frvir.2025.1576962. [FT: arXiv 2501.06073]. N=52 VR visual-search game comparing ways to confirm a gaze selection: dwell, head-orientation, nod, smooth pursuit. Wrong selections over all rounds: dwell 171, head+gaze 73, nod 114, pursuit 21. Mean time to target: dwell 2.05 s, head+gaze 2.14 s, nod 1.99 s, pursuit 2.67 s. Dwell was rated lowest in frustration and effort, despite having the most wrong selections.
- **Lystbæk, Rosenberg, Pfeuffer, Grønbæk & Gellersen (2022), PACM HCI (ETRA).** DOI 10.1145/3530886. [FT: Lancaster eprints]. N=16 AR menu selection. Gaze pre-selects and a hand gesture confirms. Gaze-assisted techniques beat hands-only on speed, but had higher error rates (2.66–6.56% vs 0.78% for hands-only Point&Pinch).
- **Illgner, Miličić & Baumann (2025), IEEE IV**, "Gaze Conformation for L2 Automated Maneuvers". DOI 10.1109/IV64158.2025.11097555. [AO]. Simulator study: drivers confirmed automated manoeuvres with a control glance or with the accelerator. Gaze confirmation got better ratings for UX, acceptance and intention to use, with no loss of trust, and drivers still intervened in system failures with both methods. This is the only study found where gaze is the *approval* itself.
- Abstract only: **Mohan et al. (2018), DualGaze** (DOI 10.1109/ISMAR-Adjunct.2018.00039) [AO]: a two-step gaze confirmation against Midas-touch errors; **Zhang et al. (2020)**, gaze pointing plus manual confirmation with target locking (DOI 10.1080/00140139.2020.1762934) [AO]. *Pfeuffer & Gellersen 2024 is a first-pass source and is excluded.*

**Design paragraph.** Use gaze or pointer position only to resolve *which* thing the user means ("this", "that window"), and require a distinct explicit act to approve. That act can be a spoken "yes, do it", a key press or a click. Gaze-only confirmation (dwell) produces the most unintended selections, and gaze-assisted pointing raises errors even with manual confirmation. For risky actions this error rate is unacceptable. Show the resolved referent visibly on the card or display ("Delete *Report_v3.docx*?") before asking for approval. Illgner's positive result for gaze approval comes from low-consequence, time-bounded driving manoeuvres with continuous supervision, so it should not carry over to irreversible desktop actions.

## Q10. Risk-tiered approval

**Verdict: INDIRECT ONLY.** Many 2025–26 frameworks and benchmarks gate agent actions by risk tier, but none of them tests tiered approval with real users.

**Sources**
- **Wu, Chen, Sun, Shi, Lyu & Lo (2026), arXiv 2610.40753, "Shall We Approve?" (Caper).** [FT: arXiv PDF]. Pre-executes each shell command of a coding agent in a snapshotted sandbox. The approver judges the *observed effects*, then commits or rolls back. Harmful-outcome rate on SABER: 6.7% vs at least 14.8% for six existing approvers. On YoloFS-Ext (harm hidden inside invoked tools): 7.8% vs at least 35.3%, while blocking only 1.0% of safe twin tasks. It cites Anthropic (2026) reporting that users approve 93% of Claude Code permission prompts. That is secondary product evidence: the first-party source was not opened here.
- **Wang, Poskitt & Sun (2026), ICSE, AgentSpec.** DOI 10.1145/3744916.3764546 (arXiv 2503.18666). [FT: arXiv PDF]. Runtime rules (trigger, predicate, enforcement such as asking the user, stopping, or correcting). Prevents unsafe execution in over 90% of code-agent cases, eliminates hazardous embodied actions, and gives 100% compliance in autonomous-vehicle law scenarios, with millisecond overhead. Benchmark only.
- **Kang (2026), arXiv 2606.22484, GAIE.** [FT]. Three oversight tiers (human-in-the-loop / human-over-the-loop / automated-with-monitoring) routed by regulatory impact, customer proximity, *reversibility* and data sensitivity. An analytical model (no user data) estimates that 84–97% of agent velocity is preserved.
- **Sha et al. (2025), arXiv 2507.08270.** [FT]. A three-way benign/malicious/sensitive taxonomy, with *verify* (ask the user) for sensitive items, trained with sandboxed reinforcement learning. Benchmark only.
- Abstract only: **Charles (2025)**, LLM-judged, uncertainty-aware risk-adaptive access control (DOI not resolved) [AO]; plus about 20 further 2026 governance frameworks in table T14 (enterprise, clinical, legal), none with user studies.

**Design paragraph.** Tier approvals by *consequence and reversibility*, not by command text. (1) Reversible, local actions run automatically with an undo trail. (2) Actions with external effects (sending, posting, purchasing) or irreversible ones (deleting, overwriting) get a spoken or card approval showing the concrete effect. (3) Anything the system cannot predict (unknown tools, failed sandbox) is blocked or escalated. Where possible, preview effects before asking, by dry-running or snapshotting (Caper), so the approval card says what *will* happen rather than what was requested. Approval fatigue is real: a 93% approval rate is reported for one product, cited secondhand. Keep tier 2 rare by making tier 1 genuinely safe. This remains the largest evidence gap: no user study measures error rates or fatigue under tiered approval.

---

## Summary table

| Q | Topic | Verdict | Strongest evidence (full text read) | Main gap |
|---|---|---|---|---|
| Q1 | Immediate vs boundary vs boundary+deadline | DIRECT (2 of 3 arms); deadline arm NO MATCH FOUND | Lenz 2024 (N=26, lower workload at boundary); Okoshi 2017 (≈680k users, −49.7% response time) | No study tests a maximum-wait/deadline arm |
| Q2 | Copy vs move in adaptive layouts | INDIRECT ONLY | Bouzit 2016 (copy overlay; jump is costly when wrong); Ji 2025 (position-invariant faster) | No modern Gajos/Findlater split-vs-moving replication |
| Q3 | Field interruptibility from PC telemetry | DIRECT | Züger 2018 (74.8% from PC interaction); FlowLight 2017 (449 users, −46–49% interruptions); Shiratori 2020; Meyer 2020 (84% task-switch detection) | Accuracy ~75–84%; mostly software developers |
| Q4 | Ambient status displays for background agents | INDIRECT ONLY | FlowLight 2017 (months-long automatic status light); Hoggenmueller 2018 | No display of *agent* status studied in the field |
| Q5 | Presentation adapting over 2+ weeks | DIRECT | Romero 2020 (18 months, 2,616 users; less effort, no retention gain); Mikusz 2021 (40% still active after 3 weeks) | No desktop voice-assistant longitudinal study |
| Q6 | AI summaries of notifications/messages | DIRECT (small/early) | Chen 2025 (79 users + 20 interviews); Chen 2026 (42.86% return to source); Genes 2025 (6% safety issues) | Small samples; no controlled accuracy-vs-trust test on personal messages |
| Q7 | Expiry / maximum wait for offers | INDIRECT ONLY | NotiModes 2020 (59-min holds; user-chosen 0–421 min); MiWaves 2025 (expiry windows judged too short) | No controlled test of offer lifetime |
| Q8 | Voice vs visual by concurrent task | DIRECT | Reicherts 2022 (voice during visual analysis: +78% questions); Rajan 2016 (any modality distracts; mediation helps visual) | Mostly driving; little desktop office work |
| Q9 | Gaze/pointing as referent vs approval | DIRECT (referent+confirm); approval INDIRECT | Severitt 2025 (dwell = most false selections); Lystbæk 2022 (gaze faster but more errors) | Gaze-as-approval only in Illgner 2025 (abstract only, driving) |
| Q10 | Risk-tiered approval | INDIRECT ONLY | Caper 2026 (effect-based approval, harmful outcomes 6.7–7.8%); AgentSpec 2026; GAIE 2026 | No user study of tiered approval, fatigue or errors |


## ACCESS FAILURES

### A. Key sources where an OA copy exists but this run could not download it, or only the abstract was usable

| Source | DOI / URL | What happened |
|---|---|---|
| Wang et al. 2023, NotiSummary (UbiComp adj.) | 10.1145/3594739.3610702 | ACM DL bronze OA PDF returned HTTP 403 to automated fetch; abstract only |
| *Traceable Texts and Their Effects* (CHI EA 2025) | 10.1145/3706599.3719830 | ACM DL returned 403; not used |
| *Alert Now or Never* (IMWUT 2022) | 10.1145/3478868 | ACM DL returned 403; not used |
| Züger et al. 2018 CHI | 10.1145/3173574.3174165 | ZORA repository unreachable from this machine (TLS EOF); ACM 403. Numbers taken from the indexed full text of the ZORA PDF |
| Okoshi et al. 2017 PerCom | 10.1109/PERCOM.2017.7917856 | IEEE paywalled; numbers from academia.edu full-text excerpt in search index |
| Hanheide et al. 2017 HRI | 10.1145/2909824.3020228 | figshare OA page returned 403; abstract only |
| Peck et al. 2015 IEEE Computer | 10.1109/MC.2015.315 | Author PDF (cs.tufts.edu) returned HTTP 500; abstract only |
| Myers et al. 2018 adaptable VUI utterances | http://ceur-ws.org/Vol-2082/paper_13.pdf | CEUR returned HTTP 500; abstract only |
| Zhao et al. 2024 space-station instructions | 10.34133/space.0130 | Publisher returned 403; abstract only |
| Mennicken et al. 2016 Casalendar | 10.1145/2858036.2858168 | ZORA unreachable (TLS); abstract only |
| Illgner et al. 2025 gaze confirmation | 10.1109/IV64158.2025.11097555 | IEEE paywalled, no OA copy found; abstract only |
| Majrashi 2019 cross-device menus | 10.1016/j.ijhcs.2019.06.001 | Elsevier paywalled, no OA copy found; abstract only |
| Kobayashi et al. 2015 email mediation | 10.1007/978-3-319-20901-2_34 | Springer paywalled; abstract only (2019 IEEE Access version has OA PDF, not read) |
| Schwarzer 2016; Müller 2016; Jakobi 2018 | 10.1145/2971485.2971493; 10.1145/2914920.2915003; 10.1145/3287049 | ACM paywalled, no OA copy found; abstract only |

### B. Highly Relevant papers (from the tables) with no open-access full text found by OpenAlex / Unpaywall / Semantic Scholar / arXiv

| Q | Title | Year | First author | DOI |
|---|---|---|---|---|
| Q1 | Attelia: Reducing user's cognitive load due to interruptive notifications on smart phones | 2015 | Tadashi Okoshi | 10.1109/percom.2015.7146515 |
| Q1 | Combating procrastination on massive online open courses via optimal calls to action | 2021 | Ni Huang | 10.1287/isre.2020.0974 |
| Q1 | E-Mail Delivery Mediation System Based on User Interruptibility | 2015 | Yasumasa Kobayashi | 10.1007/978-3-319-20901-2_34 |
| Q1 | Scaling Crowdsourcing with Mobile Workforce: A Case Study with Belgian Postal Service | 2019 | Utku G�nay Acer | 10.1145/3328906 |
| Q2 | AI � Based Approach for Mobile User Interface Adaptation | 2020 | Hajer Dammak | DOI not resolved (unmatched) |
| Q3 | A matter of time:the influence of context-based timing on compliance with well-being triggers | 2015 | van Ja Jef Schendel | DOI not resolved (unmatched) |
| Q3 | Sensing and Indicating Interruptibility in Office Workplaces |  | M Z�ger | DOI not resolved (unmatched) |
| Q4 | Ambient surfaces: Interactive displays in the informative workspace of co-located scrum teams | 2016 | Jan Schwarzer | 10.1145/2971485.2971493 |
| Q4 | HomeSound: An Iterative Field Deployment of an In-Home Sound Awareness System for Deaf or Hard of Hearing Users | 2020 | Dhruv Jain | 10.1145/3313831.3376758 |
| Q4 | Studies on user control in ambient intelligent systems | 2016 | Bernt Meerbeek | DOI not resolved (unmatched) |
| Q5 | Designing an Adaptive Web Navigation Interface for Users with Variable Pointing Performance | 2018 | Aqueasha Martin-Hammond | 10.1145/3192714.3192818 |
| Q5 | Enhancing User Engagement through Adaptive Interfaces in Mental Health Wearables |  | S Karimi | DOI not resolved (unmatched) |
| Q5 | Enhancing User Engagement through Adaptive Interfaces in Wearable Technology |  | Y Zamani | DOI not resolved (unmatched) |
| Q5 | The Influence of Interface Complexity on Purchasing Decisions Among Users With Cognitive Accessibility Needs |  | A He | DOI not resolved (unmatched) |
| Q6 | Automated email processing via a transformer based framework for open-set email categorization, abstractive summarization and sentiment analysis | 2026 | Soundarya Suresh | 10.1007/s00521-026-12094-z |
| Q6 | Chatsum: an intelligent medical chat summarization tool | 2021 | Hasan Zafari | 10.1109/bhi50953.2021.9508585 |
| Q6 | Contextual Summarization of Email Threads |  | F Khan | DOI not resolved (unmatched) |
| Q6 | Deciphering Email Threads: A Comparative Study of Large Language Models | 2025 | Sonia Khetarpaul | 10.1109/ice63309.2025.10984035 |
| Q6 | Email Intelligence with NLP: Summarization, Spam Detection, and Hybrid Filtering Models | 2025 | Gourang Sharma | 10.1109/ic2sdt68218.2025.11383717 |
| Q6 | Exploring ChatGPT for Email Content Compression and Summarization | 2023 | R. Bhuvaneswari | 10.1109/c2i659362.2023.10430953 |
| Q6 | Improving the reliability of language models for summarization | 2024 | Kundan Krishna | 10.1184/r1/25901644.v1 |
| Q6 | Large-scale summarization of chat transcripts in the absence of annotated summaries |  | PK Biswas | DOI not resolved (unmatched) |
| Q6 | Multi-message conversation summaries and annotations | 2021 | Gupta Vipul | DOI not resolved (unmatched) |
| Q6 | Next-Generation Multilingual AI Assistant for Intelligent Email Management in Business Environments | 2025 |  | DOI not resolved (unmatched) |
| Q6 | Performance Evaluation of Text Summarization Models on SAMSUM Chat Data | 2025 | Jitendra Bhatia | 10.1007/978-981-96-4536-7_16 |
| Q6 | SmartMail: An AI-Powered Email Summarization and Intelligent Priority Scoring System | 2026 | P Anand | 10.1109/icosics70095.2026.11746654 |
| Q6 | VoucherGPT: A Novel Approach for Personal Email Voucher Management Using Large Language Models | 2024 | Sarang Gupta | 10.1109/sds60720.2024.00031 |
| Q7 | AdAlarm: An Advanced Alarm Application that Reduces Repetitive Scheduling Effort through a Grouped �Bubble� Abstraction for Users with Recurring Daily � | 2026 | RM Upadhyay | 10.13140/rg.2.2.17210.35520 |
| Q7 | Combating Procrastination on MOOCs via Optimal Calls-to-Action | 2018 | N Huang | 10.5465/ambpp.2018.14171abstract |
| Q7 | I'll be there for you: Quantifying Attentiveness towards Mobile Messaging | 2015 | Tilman Dingler | 10.1145/2785830.2785840 |
| Q7 | Time's ticking! Effects of deadline on the utilization of health services: Evidence from a cluster-randomized controlled trial | 2023 | Hongyu Guan | 10.1016/j.socscimed.2023.116331 |
| Q7 | mRAPID Study: Effect of Micro-incentives and Daily Deadlines on Practice Behavior | 2023 | Michael Sobolev | 10.1007/978-3-031-30933-5_5 |
| Q8 | An experiment to evaluate audio-visual instructions about parts position in an assembling task | 2016 | Kojiro Matsushita | 10.1109/sice.2016.7749091 |
| Q8 | Attentional models of multitask pilot performance using advanced display technology | 2003 | Christopher D. Wickens | 10.1518/hfes.45.3.360.27250 |
| Q8 | Comparing the Influence of Two User Interfaces for Mobile Radios on Driving Performance | 2017 | Zeljko Medenica | DOI not resolved (unmatched) |
| Q8 | Dual-Task Interference while Receiving Information on a Head Mounted Display, Visually on the Same Depth Plane, or Audibly | 2023 | Matt D. Ward | 10.1177/21695067231192613 |
| Q8 | Effectiveness of Multimodal Display in Navigation Situation. | 2021 | Xin | 10.1145/3490355.3490361 |
| Q8 | Effects of In-Vehicle Navigational Display Modality on Situational Awareness and Driving Performance | 2020 | Titis Wijayanto | 10.1007/978-3-030-63335-6_39 |
| Q8 | Eyes-free in-vehicle gesture controls: auditory-only displays reduced visual distraction and workload | 2017 | Jason Sterkenburg | 10.1145/3131726.3131747 |
| Q8 | Subjective evaluation of road situation alerts using visual, speech and auditory modalities with elderly drivers | 2021 | Luka Rukonic | 10.1007/978-3-030-80012-3_26 |
| Q8 | Visual and cognitive demands of manual and voice-based driving mode implementations on smartphones | 2023 | Christi Monk | 10.1016/j.aap.2023.107033 |
| Q9 | DualGaze: Addressing the Midas Touch Problem in Gaze Mediated VR Interaction | 2018 | Pallavi Mohan | 10.1109/ismar-adjunct.2018.00039 |
| Q9 | Eye Tracking and Gesture Based Interaction for Target Selection on Large Displays | 2018 | Anjie Zhu | 10.1145/3267305.3267607 |
| Q9 | Fast Human-Computer Interaction by Combining Gaze Pointing and Face Gestures | 2017 | David Rozado | 10.1145/3075301 |
| Q9 | Gaze Conformation for L2 Automated Maneuvers | 2025 | Johannes Illgner | 10.1109/iv64158.2025.11097555 |
| Q9 | Gaze vs. Mouse: A Fast and Accurate Gaze-Only Click Alternative | 2015 | Christof Lutteroth | 10.1145/2807442.2807461 |
| Q9 | Gaze+Gesture: Expressive, Precise and Targeted Free-Space Interactions | 2015 | Ishan Chatterjee | 10.1145/2818346.2820752 |
| Q9 | Gaze-based moving target acquisition in real-time full motion video | 2016 | Jutta Hild | 10.1145/2857491.2857525 |
| Q9 | Moving target acquisition by gaze pointing and button press using hand or foot | 2016 | Jutta Hild | 10.1145/2857491.2857535 |
| Q9 | Multimodal Gaze-Based Interaction in Cars: Are Mid-Air Gestures with Haptic Feedback Safer Than Buttons? | 2023 | Oleg �pakov | 10.1007/978-3-031-35702-2_24 |
| Q9 | Tagswipe: Touch assisted gaze swipe for text entry | 2020 | Chandan Kumar | 10.1145/3313831.3376317 |
| Q9 | Tap, dwell or gesture? exploring head-based text entry techniques for hmds | 2017 | Chun Yu | 10.1145/3025453.3025964 |
| Q9 | Target selection by gaze pointing and manual confirmation: performance improved by locking the gaze cursor. | 2020 | Shaoyao Zhang | 10.1080/00140139.2020.1762934 |
| Q10 | AEGIS: Evidence-Driven Runtime Governance for Autonomous AI Agents | 2026 | Anil Kumar Sharma | DOI not resolved (unmatched) |
| Q10 | Deterministic Enforcement Engine: A Clinical-Regulatory Layer for Autonomous Care Systems | 2026 | Michael Munz | DOI not resolved (unmatched) |
| Q10 | Dynamic Risk-Based Access Control for Autonomous Agentic AI Systems: Architecture, Policy Enforcement, and Security Evaluation | 2026 | Nethika Perera | DOI not resolved (unmatched) |
| Q10 | First, Do No Harm: A Clinical-Safety Architecture for Bounded Agentic Autonomy | 2026 | H.S. Singh Rao | DOI not resolved (unmatched) |
| Q10 | International Journal of Intelligent Systems and Applications in Engineering (IJISAE) | 2026 | Gokulakrishnan Seshiah | 10.53555/ijisae.v12i11s |
| Q10 | Keeping Agents on a Leash: An Eight-Domain Control Model for AI Agents with Delegated Authority | 2026 | Anton Dziatkovskii | DOI not resolved (unmatched) |
| Q10 | Risk-Adaptive Authorization for Agentic AI Systems | 2026 | Badal Bhushan | 10.1109/southeastcon63549.2026.11476129 |
| Q10 | Risko-riented admission of ai solutions to automatic execution of tasks in bpm systems based on criticality policies | 2026 | Aleksandr O. Anurov | 10.36871/2618-9976.2026.04.018 |
| Q10 | The Vergara Agentic Autonomy Scale (V0�V6): A Risk-Gated, Operational Standard for Agents Acting on Business Systems | 2026 | Fernando Vergara | DOI not resolved (unmatched) |
| Q10 | Trust Is Not a Score: Runtime Assurance Contracts for High-Risk AI Agents | 2026 | Serhii Zabolotnii | DOI not resolved (unmatched) |
| Q10 | TrustGuard: A Risk-Aware Human Oversight Framework for Safe Autonomous AI Agents | 2026 | Pavan Gowda C B | DOI not resolved (unmatched) |
| Q10 | Uncertainty-Aware, Risk-Adaptive Access Control for Agentic Systems using an LLM-Judged TBAC Model | 2025 | Fleming Charles | DOI not resolved (unmatched) |
| Q10 | Where Accountability Lives: Mapping Human Responsibility to Workflow Artifacts in Agentic Software Development | 2026 | Sabry E. Farrag | DOI not resolved (unmatched) |
| Q10 | agent-risk: Risk Assessment for Changes to AI Agents | 2026 | Yue Zhao | DOI not resolved (unmatched) |

### C. Partially Relevant papers without an OA copy

88 Partially Relevant papers have no OA link. They are listed with DOIs in `Targeted_Literature_Review_tables.xlsx` (sheet *All unique papers*: filter `best_tag` = Partially Relevant and `oa_url` empty).

## CONTRADICTIONS

1. **Deferral helps vs deferral loses items (Q1/Q7).** Okoshi 2017 and Lenz 2024 favour holding deliveries to a boundary (faster responses, lower workload). Blecker 2019 found 7/12 providers did not quickly notice the quiet, deferrable alert, and deferred items were forgotten. Piersigilli 2026 found "after the event" prompts rated worst. Resolution: hold to a boundary, but with a value-based deadline and a missed-items list.
2. **Short vs long windows (Q7).** Lieberman 2021: shorter deadlines (1 week) raised completion more than longer ones (3 weeks). MiWaves: users complained that expiry windows were too short and asked for longer ones. These are different things (a user-task deadline vs a system prompt that expires), but they pull in opposite directions for an "offer expires" design.
3. **Fastest adaptation vs most robust (Q2).** Bouzit 2016: the direct "Shortcut" jump was fastest with correct predictions (1.77 s), yet slower than no adaptation at all when wrong (20.94 s vs 14.73 s). Step-by-Step was slower when right but robust when wrong.
4. **Adaptation reduces effort but not abandonment (Q5).** Romero 2020: adaptive filters cut manual filtering, yet abandonment did not improve, and the adaptive group dropped out 3% faster in the first 100 days. FlowLight 2017 showed sustained use (78% wanted to continue), while Mikusz 2021 saw engagement fall to 40% after three weeks. Long-term acceptance seems to depend on the feature, not on adaptation itself.
5. **Voice beats screen vs any modality distracts (Q8).** Reicherts 2022: voice prompts raised engagement during a visual task. Rajan 2016: attending to notifications hurt tracking regardless of modality, and load-based mediation helped only visual notifications.
6. **Preferred vs accurate confirmation (Q9).** Severitt 2025: dwell had the lowest frustration and effort ratings yet the most wrong selections (171 vs 21 for smooth pursuit). Illgner 2025 (abstract only): users preferred gaze confirmation of driving manoeuvres. Lystbæk 2022: gaze assistance sped up selection but raised errors versus hands-only. User preference and safety point in different directions.
7. **FlowLight effect size.** The abstract reports a 46% reduction in interruptions, while the interruption-log analysis reports 49% (4.1→2.2 per day, 36 logs). These are different subsets of the same study, not a conflict between studies.

## Excluded first-pass sources

Per the brief, these were not re-summarised even where they appeared in the tables: Horvitz 1999, Lumiere, Fogarty 2005, BusyBody, Pielot 2017, Adamczyk & Bailey 2004, Iqbal & Bailey 2010, Mark 2008, Pu CHI 2025, Gajos 2006/2008, Findlater 2009, Wickens 2008, Weber 2018 (Snooze!, present in T10), Amershi 2019, Wobbrock 2011, Leviathan 2025, Abbott 2025, Oviatt 1999, Lee & See 2004, Pfeuffer & Gellersen 2024, HAIPS 2025, Mahmood 2025, Coco, Sidekick, Hey Dashboard!, CALO, Akbulut. An older (2003) Wickens et al. cockpit study in T12 was not used, because newer controlled studies covered the same comparison.
