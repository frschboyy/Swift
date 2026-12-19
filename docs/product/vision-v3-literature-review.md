# Evidence report: multimodal interaction, proactive assistance, oversight, and the seven design rules

## Scope and reading status

This report covers only the revised 17-item scope. Numbers are reproduced only when present in the cited paper or first-party source. “No direct match found” means no qualifying full-text study was located in the searched 2022–2026 literature; it does not prove that no unpublished or inaccessible work exists.

## 1. Oviatt, *Ten Myths of Multimodal Interaction* (CACM, 1999)

**Question.** What are the ten myths, what empirical evidence underlies them, and what do they imply for voice, screen, sound, silence, and the seven rules?

**Method and sample.** This is a synthesis/opinion article, not one unified experiment. Its principal evidence includes Oviatt, DeAngeli & Kuhn CHI’97: 18 native-English speakers (9 male/9 female) using a Wizard-of-Oz/simulated dynamic-map system; 72 tasks, 871 constructions, 167 multimodal, plus a 170-construction open-microphone follow-up. Oviatt & Kuhn ICSLP’98 used 18 paid volunteers, 216 tasks, approximately 2,700 utterances and 12,000 words; inter-rater reliability was >=.80. Oviatt CHI’99 is represented by an ACM abstract/record reporting over 2,000 multimodal utterances; its complete text was not independently extracted. The 1997 map article was read at abstract level only.

**Key results and the ten myths.**

1. **If you build a multimodal system, users will interact multimodally.** Users preferred multimodal input in spatial domains (95%–100%), but did not use it universally: CHI’97 found 19% of 871 constructions multimodal (CACM rounds this to 20%); 86% were spatial-location commands, 11% selection, and 3% general action. Spatial commands were multimodal 51%–77% of the time; general actions were about 1% (described in CACM as <1%).
2. **Speech plus pointing is the dominant pattern.** In the full CHI’97 corpus, point-and-speak was 14%; another discussion denominator gives 17%. Draw-and-speak was 86%.
3. **Multimodal input is simultaneous.** Synchrony did not imply simultaneity: 42% were simultaneous draw-and-speak, 32% sequential, and 12% compound. In simultaneous cases, writing preceded speech in 57%, speech preceded writing in 14%, and neither preceded the other in 29%. In sequential cases, pen preceded speech 99% of the time; mean lag was 1.4 seconds, with 70% <=2 seconds, 88% <=3 seconds, and 100% <=4 seconds.
4. **Speech is primary whenever it is present.** Pen conveyed location/spatial information 100% of the time; speech conveyed subject and verb 100% and most objects (85%); only 2% had duplicate but less-precise spoken location.
5. **Multimodal language is linguistically like unimodal language.** Speech-only locatives were sentence-initial 1%/final 96%, versus multimodal locatives initial 95%/final 0%. ICSLP’98 reports 696 speech-only, 452 multimodal, and 428 pen-only referring expressions; indirect constructions were 11%, 7%, and 2%, respectively. It reports 54% more references, 82% more co-references, and 105% more definite/indefinite noun phrases in speech than multimodal interaction.
6. **Multimodal integration is redundant.** Complementarity dominates: pen supplied location/size/shape and speech supplied subject/verb and most objects; only 2% had duplicate spoken location. Pen content was 48% graphics, 28% symbols/signs, 17% pointing, 7% words, 0% digits. CACM states speech/pen redundancy during correction was <1% in cited data.
7. **Combining error-prone technologies increases unreliability.** Mutual disambiguation can improve robustness when semantic/temporal constraints exploit different confusion patterns. CACM itself gives no single error-reduction percentage. A later Oviatt summary reports a 41% reduction in total spoken-language error versus speech-only for the CHI’99 architecture; that number is not printed in the CACM article itself.
8. **All users integrate modes uniformly.** CHI’97 Table 1 had 11 users: four simultaneous-dominant (86%, 92%, 94%, 100% simultaneous) and seven sequential-dominant (69%, 75%, 83%, 89%, 100%, 100%, 100% sequential). Each user’s dominant pattern appeared early and persisted.
9. **Different modes transmit comparable content.** Modes are qualitatively different, not interchangeable: speech conveys commands/conversation; pen conveys precise spatial shapes and relations; gaze can reflect attention rather than intentional command.
10. **Efficiency is the main advantage.** CACM cites a 10% speed-up for multimodal pen/voice over speech-only in a spatial domain, plus 36%–50% reductions in task-critical errors/disfluency. No pooled effect size is supplied.

**Limitations.** Heterogeneous prior corpora, tasks, denominators, Wizard-of-Oz map tasks, late-1990s pen/speech technology, small and culturally narrow samples, and limited non-spatial generalizability. CHI’97 used click-to-speak; the paper notes offline speech can contain up to 12,400% more unintelligible words than online click-to-speak, a system caveat rather than a multimodal benefit estimate. The 1997 journal article and CHI’99 paper were not fully independently read. No study directly tests proactive help, layout copying, online learning, approval policy, or sound/silence.

**Design implication.** Use task- and risk-sensitive multimodality: screen/pen should carry precise referents and shape while voice carries command/object/conversational content; permit sequential input and a bounded lag informed by the 1.4-second mean and <=4-second observed maximum. Preserve written/card channels for read-write-talk work. Treat gaze/pointing as referent evidence, not approval. Sound/silence was not tested, so use sound sparingly and preserve silence during visual/read-write work.

**Full text and links.** Full author-hosted CACM PDF: [Oviatt PDF](https://ics.uci.edu/~dfredmil/ics131-FQ03/week07everyday/Oviatt99.pdf). [CACM HTML](https://cacm.acm.org/research/ten-myths-of-multimodal-interaction/). [ACM DOI](https://dl.acm.org/doi/10.1145/319382.319398). [CHI’97 full PDF](https://aclanthology.org/W97-1401.pdf). [ICSLP’98 full PDF](https://www.isca-archive.org/icslp_1998/oviatt98_icslp.pdf). [CHI’99 ACM record](https://dl.acm.org/doi/10.1145/302979.303163) (not independently extracted here).

## 2. Lee & See, *Trust in Automation: Designing for Appropriate Reliance* (2004)

**Question.** How should trust be designed so that users rely on automation appropriately rather than misusing or disusing it?

**Method and sample.** Conceptual/integrative narrative review with no new participants, no systematic-search protocol, no formal quality appraisal, and no meta-analysis. It synthesizes laboratory, simulator, field, organizational, interpersonal, and human-automation work.

**Key results.** Trust should be calibrated to actual capability, with resolution (distinguishing capability levels) and specificity (function, mode, context, and time). Overtrust produces misuse; distrust produces disuse. A cited Lee & Moray time-series equation accounted for 60%–86% of variance in operators’ overall reliance patterns. Other cited results include 53.4% failure detection for high-complacency versus 18.7% for low-complacency participants, reliability thresholds ranging across studies from 90% to 70% to 60%, a 10-minute return to manual monitoring that improved later detection in adaptive-automation simulation, and questionnaire samples of 1,136 Japanese and 501 American respondents. These are prior-study findings, not new Lee & See data.

The recommendations are to design for appropriate rather than greater trust; show past performance and comprehensible intermediate results/process; expose context-dependent capability; explain purpose, design basis and application range; train expected reliability and intended use; and evaluate calibration, resolution and specificity. Anthropomorphic speech may induce false expectations.

**Limitations.** Heterogeneous narrative synthesis; no reproducible inclusion criteria or pooled estimate; sparse evidence on individual differences, culture, teams, organizations and meta-trust; laboratory generalization limits; automation lacks human intentionality, reciprocity and symmetric responsibility. No single reliability threshold guarantees distrust or disuse.

**Design implication.** Apply calibrated, function-specific, context- and consequence-sensitive reliance: stronger explicit authorization for high-consequence or time-critical actions, lighter oversight for low-risk reversible actions, and displays/training that expose capability and uncertainty. This strongly supports risk-tiered approval, but not the other six rules directly.

**Full text and links.** [Full PDF read](https://scispace.com/pdf/trust-in-automation-designing-for-appropriate-reliance-2uiy4o89ga.pdf). [Official SAGE record](https://journals.sagepub.com/doi/10.1518/hfes.46.1.50_30392). [PubMed record](https://pubmed.ncbi.nlm.nih.gov/15151155/). [DOI](https://doi.org/10.1518/hfes.46.1.50_30392).

## 3. Pfeuffer & Gellersen, *Design Principles & Issues for Gaze and Pinch Interaction* (2024)

**Question.** What does the gaze-plus-pinch design paper establish about referent selection, timing, accuracy, fatigue, false activation, and approval?

**Method and sample.** Perspective/design-synthesis article, not a new participant experiment. It distills prior work, personal experience and cited HCI research; no new participant count, recruitment, trial protocol or statistical dataset is reported.

**Key results.** Five principles are division of labor (eyes select, hands manipulate/confirm), minimal timing, flexible gesture, conditional “infallible eyes,” and multimodal design. The paper recommends using the last stable fixation, approximately 200–300 ms, as a predictive timing basis; this is a design suggestion, not a measured effect. It recommends activating eye tracking at the pinch event, target buffers and salient centers to reduce wandering-gaze activation. It discusses early/late gaze-hand mismatch, drag-and-drop re-finding, continuous gaze zoom, physical fatigue, overshoot and the Midas Touch problem, but reports no participant-level accuracy, fatigue, comfort, false-activation or sample-size numbers.

**Limitations.** Conceptual and retrospective; “infallible eyes” is conditional on good tracking, not a guarantee. It acknowledges inaccurate tracking, outliers, eye dominance, strain, small-target problems, long-term unlearning and unresolved transitions between gaze-plus-pinch and non-gaze interfaces.

**Design implication.** Use gaze to identify/select a referent and a separate pinch/hand action to confirm or manipulate; never silently treat gaze as approval. For higher-risk actions, retain explicit hand confirmation and risk-sensitive authorization.

**Full text and links.** [arXiv record](https://arxiv.org/abs/2401.10948), [PDF](https://arxiv.org/pdf/2401.10948), [Lancaster accepted PDF](https://eprints.lancs.ac.uk/223408/1/CGA_24_Design_Principles_2_.pdf), [Google Research metadata](https://research.google/pubs/design-principles-and-challenges-for-gaze-pinch-interaction-in-xr/), [IEEE record](https://ieeexplore.ieee.org/document/10568496/). Full text was read.

## 4. *Understanding Users’ Privacy Perceptions Towards LLM’s RAG-based Memory* (HAIPS 2025)

**Question.** What mental models, utility/privacy tradeoffs, protective strategies and control expectations do users have for LLM memory?

**Method and sample.** Qualitative semi-structured online interviews in Chinese with 18 participants aged 19–27, recruited online across engineering, life sciences, social sciences, IT and design. Compensation was 100 RMB. Interviews lasted approximately 30–60 minutes. Two researchers independently coded 20%; Cohen’s kappa was .90.

**Key results.** Four mental-model themes were identified, but no aggregate percentages were reported. Concerns included confidentiality, leakage, profiling, persuasion, aggregation/re-identification, secondary use, inaccurate memories and uncertain deletion. Exact reported quantitative values are n=18, ages 19–27, 100 RMB, 20% double-coded, kappa=.90 and 30–60 minutes; there were no trust means or privacy-prevalence percentages. Participants wanted consent at generation; review, edit, deletion, categorization and timed deletion; selective activation/incognito contexts; transparency about which memory affected a response and why; and visibility into inferred information and confidence. Users were skeptical that client-side deletion removed backend data.

**Limitations.** Small, young, highly educated Chinese sample; qualitative and nonrepresentative; participants sometimes conflated contextual, RAG and epistemological memory; centered on ChatGPT; no behavioral approval test.

**Design implication.** Make memory user-directed: context-free/incognito by default or explicit activation; generated memories pending review-and-commit; approve/edit/reject; expose source and influence; flag contradictions; require confirmation for significant inferences. This supports boundary-based offers and risk-tiered approval, not maximum waits, layout copying, reaction-learning, modality assignment or gaze semantics.

**Full text and links.** [arXiv HTML](https://arxiv.org/html/2508.07664), [arXiv record](https://arxiv.org/abs/2508.07664), [ACM DOI](https://dl.acm.org/doi/10.1145/3733816.3760750), [HAIPS page](https://haips.com/haips2025/). Full text was read.

## 5. Mahmood et al., *User Interaction Patterns and Breakdowns in Conversing with LLM-Powered Voice Assistants* (2025)

**Question.** What interaction patterns and breakdowns arise in LLM voice-assistant use, and how does context affect recovery?

**Method and sample.** Exploratory mixed-methods study with 20 US university participants (10 female/10 male), ages 19–57 (M=25.9, SD=9.24). Participants used GPT-3.5-turbo through an Alexa/Echo Dot prototype in medical self-diagnosis, trip/day planning and opinionated-AI discussion. Sessions lasted about 70 minutes, with about 33 minutes of interaction; 969 turns were logged. A second coder checked 10%, kappa=.82.

**Key results.** 367/969 turns (37.87%) contained an underlying error; 110/367 (29.97%) produced a breakdown; 110/969 (11.35%) turns were breakdowns. Transcription was the most common error, 153 (41.69% of errors). Intent-recognition failure was 58/110 (52.73%); 28/58 (48.27%) arose from transcription. ChatGPT apologized/clarified for 12/58, 10.91% of all breakdowns; participants recovered from these by repeating 10 or moving on 2. Participants initiated recovery for 46/110 (41.82%), repeating 40 or moving on 6. The paper says ChatGPT absorbed 81% of intent-recognition failures and proactively addressed 11%; the body denominator is 58/307=18.89% manifested failures, so the published rounded 81% should not be overinterpreted.

Waits under 2 seconds were unaffected; >2 seconds triggered filler and >6 seconds small talk. Short-wait patterns were 737 turns (76.06%) and long-wait patterns 52 (5.37%); Alexa’s default processing window was 8 seconds. End-intent included “That’s all,” “Bye,” “Stop” and “No, I’m done for now.”

**Limitations.** Short-term, low-risk, make-believe lab tasks; all conversations user-initiated; no proactive mixed-initiative test; English-only US university-centered sample; prototype/API errors; intent identification, not answer correctness; no modality comparison or approval policy.

**Design implication.** Use explicit end/stop boundaries and a wake-word interruption channel; give concise answers, optional detail, natural pauses and a bounded fallback. The 2-second/6-second thresholds are prototype observations, not universal maxima.

**Full text and links.** [arXiv HTML](https://arxiv.org/html/2309.13879), [PDF](https://arxiv.org/pdf/2309.13879), [DOI](https://doi.org/10.1016/j.ijhcs.2024.103406). Full text was read.

## 6. Voice assistants when other people are present

**Question.** What full-text evidence exists about social acceptability, privacy, avoidance of speaking aloud and alternatives when co-present people may hear?

**Method and sample.** Three verified full texts: Meng et al. (2021), interviews with 19 UK owners/visitors (10 owners, 9 visitors), ages 20–34; Lau et al. (2018), browser-extension experience-sampling survey of 116 primary/admin smart-speaker users (13 pilot, 103 main); Ahmad et al. (2022), online MTurk experiment, 270 recruited/261 retained, six microphone-control/feedback conditions.

**Key results.** Meng: 10/19 wanted owners to limit guest commands; four visitors were uncomfortable using another’s device for personal health/call purposes; over half were comfortable with basic entertainment, but permission and social setting mattered. Lau: 25.2% were uncomfortable with household members reviewing history; 56.8% of those who reviewed history encountered recordings initiated by someone else; four respondents told children not to say certain things to Alexa. 4.3% of sampled recordings were guest recordings; 7.68% of deleted recordings cited guests; 5.8% wanted filtering for guests or specific people. 28.3% had privacy concerns; 43% of those taking privacy action, equivalent to 7.8% overall, turned off the microphone; 77.8% would likely enable automatic deletion. Ahmad: physical versus software microphone control increased perceived usability by 10.738 points, control by .513 and trust by .413; p=1.55e-11, 1.37e-05 and 5.68e-05. 68% shown hardware control described it as reliable versus 48% shown software control. No study measured a general rate of avoiding speaking aloud because another person was present, and none compared voice with card/text.

**Limitations.** Small qualitative Meng sample; Lau primary-user/admin bias and self-report; Ahmad virtual prototype, MTurk, US sample and no actual speech avoidance.

**Design implication.** Make voice socially conditional: provide an explicit card/text fallback for personal, health, account, purchase and sensitive requests; show who may hear/access history; provide trustworthy mute; require permission at shared-account or third-party boundaries, not for every low-risk entertainment command.

**Full text and links.** [Meng PDF](https://tulipslab.org/papers/meng2021cscw.pdf), [Lau PDF](https://people.eecs.berkeley.edu/~daw/papers/spkr-popets19.pdf), [Ahmad PDF](https://homes.luddy.indiana.edu/kapadia/papers/tangible-privacy-cscw22.pdf), [Meng DOI](https://dl.acm.org/doi/10.1145/3449119), [Lau DOI](https://dl.acm.org/doi/10.1145/3274371), [Ahmad DOI](https://dl.acm.org/doi/10.1145/3555089). Full texts were read.

## 7. *Deep Personalization: Continuous Context Observation for Local Proactive Agents* (Coco)

**Question.** Can a local proactive desktop assistant learn from context and mostly implicit feedback when help is wanted for a specific user?

**Method and sample.** Coco separates a local multimodal Observer from an Execution Agent. It uses screenshots/timestamps, accumulated context, structured support decisions, proposition-observation memory, LoRA or evolutionary prompt adaptation, and feedback from engagement, dismissal, explicit requests and repeated/stuck behavior. OSWorld-Persona was synthesized from 108 sessions: 6,558 key frames and 3,279 support annotations in the body/Appendix C, with 2,279 train and 1,000 test; the abstract/project page says 3,259, an unresolved inconsistency. A separate week-long study had 10 participants.

**Key results.** Vanilla macro-F1 was .1861, .1827 and .1175; best adapted results were .4832, .4334 and .3485, described as 2.6x, 2.4x and 3.0x. Qwen-3.5-9B Coco-PE precision=.7759, recall=.2492, accuracy=.4832, false-alarm=.5233, F1=.4832. Removing accumulated context reduced Coco-PE F1 from .4832 to .3878, .4334 to .3983 and .3211 to .3040; Coco-LoRA on Qwen-3.5-9B fell .4551 to .2851. In the 10-person study, F1 proxy rose .199 to .515; six users began receiving helpful suggestions after adaptation. This is an F1 proxy, not fully observed ground-truth F1. On RTX 5090, Qwen-3.5-9B latency was 2.84 s, TTFT 1.22 s, KV hit 29.23%; on DGX Spark, 7.52 s, 2.83 s, 27.92%.

**Limitations.** Synthetic persona labels; N=10 for one week; heuristic missed-opportunity labels; possible undercounted false negatives; cloud-hosted Execution Agent and privacy risk; no energy study; possible overfitting/surveillance; preference editing disabled.

**Design implication.** Use a local Observer to learn mainly from the user’s reactions, offer only at task boundaries with a compact invitation, and let ignored offers expire. Coco directly supports progressive disclosure and an explicit “Help me with this” gate, but it does not test copy-not-move, voice/card assignment, gaze semantics or risk-tiered approval.

**Full text and links.** [Official arXiv HTML](https://arxiv.org/html/2611.13457), [record](https://arxiv.org/abs/2611.13457), [project page](https://nvlabs.github.io/deep-personalization/). Full text was read.

## 8. *Comparing Human Oversight Strategies for Computer-Use Agents*

**Question.** How do Risk-Gated, Action Confirmation, Supervisory Co-Execution and Structurally Enriched oversight affect problematic actions, intervention, trust and timing?

**Method and sample.** Within-subject Study 1: 48 participants, four conditions, 192 recordings, same Chrome-extension agent and researcher-built sites, four of six web tasks, high- and lower-consequence contexts. Two coders agreed on 183/192 (95.3%), kappa=.92. Study 2 interviewed 10 participants.

**Key results.** Problematic-action occurrence was 83.3% Action Confirmation, 87.5% Risk-Gated, 56.2% Supervisory Co-Execution and 60.4% Structurally Enriched; strategy effect p<.001. Conditional intervention was 22.5%, 26.2%, 7.4% and 24.1%; failure was 64.6%, 64.6%, 52.1% and 45.8%, with p=.018 for strategy effect. Plan-based strategies reduced odds of problematic action by 76% (OR=.24, 95% CI [.14,.42], p<.001), but did not reliably improve intervention after occurrence (p=.366). Higher-consequence sessions had occurrence 78.1% versus 65.6%, conditional intervention 13.3% versus 30.2% and failure 67.7% versus 45.8%. Of 109 failures, 61 (56.0%) involved late/no approval; 74/109 (67.9%) showed little deliberation; 28/53 (52.8%) of Risk-Gated/Structurally Enriched failures involved prior “Approve Similar.” Relevant cues existed in 100/109 (91.7%), but only 49/100 were explicit.

**Limitations.** Consequence was confounded with risk type/workflow; conditional intervention is selected on occurrence; fictional replicas and no real consequences; one agent/platform; no autonomous baseline; four of six scenarios per participant.

**Design implication.** Use explicit, scope-limited, renewable delegation; allow low-risk reversible actions to proceed; require approval before high-consequence, disclosure, payment, public-posting or irreversible transitions, with runtime state verification and approval renewal across semantic boundaries. Avoid universal per-action approval and vague “Approve Similar.”

**Full text and links.** [arXiv HTML](https://arxiv.org/html/2604.04918v2), [PDF](https://arxiv.org/pdf/2604.04918), [record](https://arxiv.org/abs/2604.04918), [author PDF](https://inonnno.github.io/Yinuo.me/static/media/oversight_paper.ba9ae100fea2058d34c7.pdf). Full text was read.

## 9. *Sidekick: Designing Communication for Effective Multitasking with Computer Use Agents*

**Question.** How should agent feedback work in background, resumption and foreground modes during multitasking?

**Method and sample.** Formative survey n=15 and contextual inquiries with 3 experts; experiment N=30, within-participant Manual, Baseline, Peripheral Text and Sidekick conditions. Participants did arithmetic while delegating a three-column/16-entry spreadsheet task; eight 8-minute sessions.

**Key results.** Sidekick used peripheral text/thumbnails/color in background, speech/text and replay on resumption, and synchronized speech/visual traces/foley in foreground. Yellow/orange/red thresholds were e>3/e>6/e>8, with red pausing. Total score condition effect with manual included Wald chi-square(3)=23.03, p<.001; means MN=115.22, BL=148.37, PT=138.62, SK=162.42. CUA-only effect was chi-square(2)=12.31, p=.002; SK=162.6 versus PT=138.9, p=.001. Spreadsheet score was SK=98.39, PT=68.90, BL=78.87; spreadsheet errors were BL=2.51, PT=2.32, SK=1.31, chi-square(2)=15.46, p<.001. Task switching p=.080 and monitoring time p=.278 were nonsignificant; monitoring means were BL=12.78 s, PT=10.45 s, SK=8.63 s. NASA-TLX was MN=63.83, BL=52.97, PT=56.46, SK=54.11, p<.001. SK was rated more helpful for multitasking than BL (p=.005) and PT (p=.020), and more timely for intervention (both p<.001).

**Limitations.** Repetitive spreadsheet task, intentionally injected errors, one agent/window, 30 participants, proposed slide-editing scenario not tested, varied modality preferences, and no direct risk-tier or maximum-wait experiment.

**Design implication.** Keep background status peripheral and lightweight; on return, pause and show a compact multimodal replay; synchronize optional speech with visual traces; customize modality and escalate on accumulated error rather than every minor event. This partially supports boundary-sensitive communication and risk-sensitive interruption, not copy-not-move or gaze approval.

**Full text and links.** [arXiv HTML](https://arxiv.org/html/2607.17527v1), [PDF](https://arxiv.org/pdf/2607.17527), [author PDF](https://rueiche.com/assets/pdf/sidekick.pdf), [ACM record](https://dl.acm.org/doi/10.1145/3830398.3830476). Full text was read.

## 10. *Overseeing Agents Without Constant Oversight*

**Question.** How can traces and review mechanisms support verification without continuous watching?

**Method and sample.** Three studies of Magentic-UI: formative think-aloud N=12; Wizard-of-Oz design probe N=12 (8 overlap), comparing Flowchart, Citation and Specification; controlled counterbalanced N=12 new employees, baseline versus requirements/assumptions/linked annotations/screenshots/text trace. Participants were large-tech employees with prior agent experience; soft 5-minute task deadline.

**Key results.** Formative task errors were 1/9, 5/10 and 10/12 across three tasks; in Task 3, youth-price estimation occurred n=6 and only n=3 noticed. Design-probe accuracy for incorrect questions was Flowchart 39.13%, Citation 52.17%, Spec 65.22%; correct-question accuracy was 91.67%, 83.33% and 100.00%; overall 57.14%, 62.86% and 77.14%. Controlled treatment versus baseline gave accuracy 77.08% versus 72.92%, Hedges g=.18, 95% CI [-.52,.94]; duration 221.28 versus 232.87 s, g=-.29; confidence 4.60 versus 4.17/7, g=.56. In No-Yes cases, confidence increased g=.85 despite missed errors.

**Limitations.** One agent, small employee sample, 12-person controlled study, artificial tasks and soft deadline, hand-created Wizard-of-Oz artifacts, browser access, exploratory unbalanced design, self-defined confidence scale.

**Design implication.** Require outcome-oriented review exposing assumptions, unknowns, contradictions, alternatives and execution evidence; use selective clarification and bounded return points rather than constant oversight. A reasonable process or visible annotation is not proof of correctness or approval.

**Full text and links.** [arXiv HTML](https://arxiv.org/html/2602.16844v1), [PDF](https://arxiv.org/pdf/2602.16844). Full text was read.

## 11. *Do Proactive Agents Need an LLM to Decide When to Act?*

**Question.** Can a lightweight temporal controller decide intervention timing and context better than an LLM on the always-on path?

**Method and sample.** Offline ProactiveAgent desktop benchmark plus FingerTip appendix. TGL uses BGE embeddings, node/time features, relation-aware message passing, trigger and entity-routing heads, threshold .5, and up to 20 ranked entities sent to a frozen downstream LLM. The paper does not give a total session/event count. Evaluation is offline and reward-model judged, across 14 downstream backbones.

**Key results.** TGL trigger AUC was .738 must-fire, .658 can-skip and .639 must-skip, versus strongest LLM comparators .668/.618/.597. Latency was 11.13 ms on RTX A6000 and 13.99 ms on Apple M3 Pro. TGL improved downstream F1 by 3.1–46.0 points, mean 16.7; Qwen2-7B 60.74 to 70.68, LLaMA-3.1-8B 55.06 to 72.07 and Qwen3-8B 26.14 to 72.14. Invoking generation on every event was 3.2 mean F1 points worse; learned entity routing added 8.6 points; full controller versus prompt-only self-gating added 12.7. Benchmark annotations were approximately 24% must-fire, 51% can-skip and 14% must-skip.

**Limitations.** Offline benchmark, no human interruption cost, no task-boundary labels, no maximum wait/cooldown, label mismatch (training positives 88% versus judge-labelled fire about 34%), reward-model rather than new human evaluation, no safety/approval or modality testing.

**Design implication.** Put continuous gating in a small fast controller and invoke generation only after trigger/context routing. Layer boundary deferral and explicit expiry on top; validate with human acceptance and interruption-cost data.

**Full text and links.** [arXiv HTML v2](https://arxiv.org/html/2605.30152v2), [record](https://arxiv.org/abs/2605.30152), [PDF](https://arxiv.org/pdf/2605.30152). Full text was read.

## 12. *Hey Dashboard!* and *Just Like This: Manner Deixis*

**Question.** How do users select modalities for dashboard onboarding and specify 3D behavior through speech, pointing, span and motion?

**Method and sample.** Hey Dashboard!: formative n=4, main qualitative task/interview n=6, ten Power BI tasks, three novice/three experienced users. Just Like This: within-subject N=12, speech-only, speech+pointing and all-channel conditions; 108 retained trials, 36 per condition, three castle tasks, nominal 3-minute limit.

**Key results.** Hey Dashboard! found voice valued for speed/naturalness, chat for step-by-step guidance, lasso/highlighting for orientation; all six experimented with speech; one hard task was unsolved. No inferential completion statistics were reported. Just Like This completion was 17/36 (47%) speech-only, 25/36 (69%) pointing and 32/36 (89%) all channels; Q(2)=14.25, exact p<.001, W=.59. All-channel versus speech-only was +41.7 percentage points, 95% BCa CI [27.8,61.1], adjusted p=.006, r_rb=1.00. Overtime was 42%, 25%, 8%; abandoned trials 11%, 6%, 3%. Nonverbal evidence followed clarifications in 0/141 speech-only, 89/115 pointing (77%) and 111/119 all-channel (93%). Physical-demand means were 2.9, 18.8 and 23.3, with adjusted all-channel versus speech p=.009; arm/hand tiredness was 0.0, 1.2 and 1.5, p=.003. Median fusion interval was 4.01 s, IQR 2.79–5.78, 90th percentile 8.20, maximum 27.56; it was not end-to-end latency.

**Limitations.** Small samples, cumulative channel conditions, exploratory accuracy with no individual measure surviving Holm correction, participant-declared completion, bounded vocabulary, flat display/tracker constraints, short tasks and no longitudinal personalization.

**Design implication.** Keep pointing/highlighting as referent evidence; use explicit preview/approval for behavior. Voice plus visual highlights suit visual authoring; persistent card/text traces suit read-write review. Preserve originals and copy/preview adaptive changes. Ask for the missing evidence rather than generic help, and learn from individual acceptance/correction/cancellation.

**Full text and links.** [Hey Dashboard! HTML](https://arxiv.org/html/2510.12386v1), [Hey Dashboard! PDF](https://arxiv.org/pdf/2510.12386), [Just Like This HTML](https://arxiv.org/html/2610.09099v1), [Just Like This PDF](https://arxiv.org/pdf/2610.09099), [ACM/author metadata](https://dl.acm.org/doi/10.1145/3772318.3791766). Full texts were read.

## 13. 2022–2026 breakpoint versus immediate interruption

**Question.** Do recent studies directly compare help delivered at task boundaries with immediate interruption?

**Result.** **No exact qualifying comparison found.** Near misses were Codellaborator (CHI 2025, in-person within-subject N=18 CS students, three Python tasks), an Augmented Humans 2026 desktop study (final N=21, two 20-minute scenarios) and InterruptBench 2026 (synthetic, 165 WebArena-Lite tasks per model).

**Key results.** Codellaborator logged 398 proactive instances: 212 effective (53.3%), 48 disruptions (12.1%) and 138 ignored/unnoticed (34.7%). Triggers included code-block completion 107, execution 102 and inline comment 78. Perceived disruption was CodeGhost 4.61, Codellaborator 3.78 and PromptOnly 1.56; Friedman chi-square=22.1, df=2, p<.001. It used 30-second idle and 15-second selection thresholds that lengthened after ignored offers, but timing was confounded with capability/presence. The 2026 desktop study found no significant LLM-gated versus random timing differences in reaction time (Z=1.27, p=.205), score (t(19)=1.06, p=.303), annoyance (p=.355), concentration (p=.368) or overall experience (p=.690); LLM/user interruptibility correlation was r(588)=.13. InterruptBench Addition success at k=30 was approximately 55% Opus, 44% Sonnet, 38% Haiku, 26% Qwen3, 30% DeepSeek and 23% Mistral; these were synthetic trajectory injections, not human interruption outcomes.

**Limitations.** No boundary-versus-immediate randomization; confounding; no natural boundary detector; no human participants in InterruptBench; no evidence on the other rules.

**Design implication.** Treat boundary timing and maximum wait as hypotheses. A decisive study should randomize immediate, breakpoint and breakpoint-plus-timeout delivery while holding content/modality/action constant and logging acceptance, cancellation, disruption and recovery.

**Links.** [Codellaborator arXiv](https://arxiv.org/html/2502.18658v1), [DOI](https://doi.org/10.1145/3706598.3713357), [InterruptBench](https://arxiv.org/html/2604.00892v1). Full texts were read for the cited near misses.

## 14. 2022–2026 PC-signal interruptibility field studies

**Question.** Do recent naturalistic field studies use mic/call/app/window/PC telemetry to predict interruptibility?

**Result.** **No qualifying 2022–2026 naturalistic PC-signal field study was found.** Closest: Lingler et al. 2026 controlled simulated-office lab, N=39, 1,145 recoverable interruptions and 458 manually annotated; Poreba & Sobernig 2026 lab replication N=10 using biometrics; Ma et al. ICSE 2024 lab N=20 using wristband physiology; Ohly et al. 2023 one-day notification field study, final n=247, but self-report only and no objective PC logs. The direct computer-interaction field precedent, Züger et al. 2018, is outside the date window.

**Key results.** Lingler expected 1,170 interruptions, lost 25 to technical problems, retained 1,145; mean self-rated interruptibility was 3.72 (SD=1.73, median 4) on 1–7. Examples included clicking/UI n=141 with mean resumption 3.46 s, reading n=92 with 2.86 s and writing/typing n=78 with 2.50 s. Self-rated interruptibility did not reliably match behavioral disruption and individual differences dominated. Poreba & Sobernig could not beat a majority-class biometric baseline. Ohly measured self-reported frequency/checking/productivity/strain, not telemetry.

**Limitations.** Lab and simulated-office designs, externally triggered interruptions, students/staff, small or imbalanced samples, self-report, no passive field telemetry in the window, and no tests of any of the seven rules.

**Design implication.** Treat all seven rules as unvalidated in the requested field setting. Future multi-day work should log app/window focus, switching, keyboard/mouse at privacy-preserving granularity, meeting/call/mic state, notification delivery, boundary markers and reactions; model within-person behavior and risk-tiered approval.

**Links.** [Lingler ACM OA](https://dl.acm.org/doi/10.1145/3808045.3808048), [Poreba/Sobernig](https://link.springer.com/article/10.1007/s10664-025-10739-6), [Ma PDF](https://kjl.name/papers/icse24.pdf), [Ohly](https://academic.oup.com/joh/article/65/1/e12408/7479297), [Züger 2018 precedent](https://doi.org/10.1145/3173574.3174165).

## 15. Ambient/peripheral displays for background AI agents

**Question.** Do full-text field or close-to-field studies evaluate ambient/peripheral displays for background/proactive AI-agent offers?

**Result.** **No direct combined field study found.** Cheng & Lindlbauer CHI 2025: 12 participants, 98 office hours, 740 analyzable notifications and generic peripheral widgets. Tabalba et al. ArticulatePro 2024: 24 participants in 12 dyads, proactive versus non-proactive voice/chart assistants in two 30-minute climate-data tasks; not ambient/peripheral. Zheng et al. TIMER 2025: N=41, three weeks of ambient self-tracking; not an AI agent.

**Key results.** Cheng raw participants responded to 87% of prompts and detected 49% of notifications; after preprocessing, 88% and 46%; 793 raw notifications, 740 retained. Noticeability prediction AUC=.81 with optimized windows/features, .76 without engagement; best timing window -10 to +20 seconds, pre-window AUC=.64, post-window .68. These were generic widgets and a recall prompt, not AI offers. ArticulatePro proactive Arti versus Marti produced more utterances (258.1 vs 212.6; t(11)=3.7, p=.002), keywords (165.16 vs 126.6; F(1,10)=9.6633, p=.0110) and discoveries (32.25 vs 15.83; t(11)=-3.25, p=.0005). Yet 15/24 preferred non-proactive Marti; users reported disruption, irrelevance and “too fast,” and exact ignored-chart rates were not reported. TIMER reduced screen time by 38 minutes, then an additional 32 minutes with customizable signals, but was not an AI-agent study.

**Limitations.** Cheng used generic content and retrospective noticeability, not acceptance/approval; ArticulatePro was lab-based and did not publish offer-level dismissal rates; TIMER is self-regulation. None tested copy/move, voice/card comparison, gaze approval or risk-tier approval.

**Design implication.** Use peripheral signals that can be noticed without forced response, detect likely missed attention, defer escalation, separate proactive from requested content and provide quiet/intensity controls. Boundary-only offers and expiry remain conservative hypotheses, not findings.

**Links.** [Cheng PDF](https://ycheng14799.github.io/files/publications/cheng2025noticeability.pdf), [DOI](https://doi.org/10.1145/3706598.3713511), [ArticulatePro arXiv](https://arxiv.org/html/2409.10797v2), [TIMER](https://www.researchgate.net/publication/395250929_From_Awareness_to_Action_Ambient_Display_and_Customizable_Attention_Signals_for_Self-regulated_Smartphone_Usage). Full texts were read where available.

## 16. Assistants changing presentation over weeks

**Question.** Do longitudinal studies measure an assistant autonomously changing placement, size, timing, modality or layout over weeks, with acceptance/control/creepiness outcomes?

**Result.** **No direct match found.** CALO: 10 participants, approximately two weeks, structured interviews and 11 five-step Likert questions. Akbulut et al.: preregistered five-day RCT, N=992, 4,960 conversations, personalization of response content rather than presentation. Mahmood et al.: 15 older adults, month-long in-home voice study, but experimenter-controlled deployment change rather than learned self-presentation.

**Key results.** CALO participants said they would trust it 25%–60% of the time, generally only with verification/override; they were especially reluctant to trust world-changing actions. Akbulut memory personalization reduced creepiness versus control (beta=-.19, SE=.08, p=.026, d=-.10); survey personalization did not (beta=-.06, p=.465, d=-.03). Competence and usefulness increased over sessions (both beta=.14, p<.001). Advice uptake was initially lower under memory (beta=-.34, p=.003) and survey (beta=-.39, p<.001) personalization, then increased over sessions (beta=.08, p<.001). Memory increased self-disclosure 3.29 versus 2.93, beta=.36, adjusted p=.005, d=.17.

**Limitations.** Heterogeneous near misses; five days is not multi-week presentation adaptation; no autonomous layout/presentation changes; CALO trust is qualitative and not a repeated longitudinal scale; no gaze, copy/move, modality-by-task or approval-policy test.

**Design implication.** Treat the rules as unvalidated requirements. Make every adaptation observable, reversible, source-preserving and user-overridable; study it in a multi-week randomized deployment logging changes, reactions, trust, creepiness, interruption and risk.

**Links.** [CALO PDF](https://dl.acm.org/doi/pdf/10.1145/1378773.1378804), [Akbulut arXiv](https://arxiv.org/html/2609.20077v1), [Mahmood DOI](https://dl.acm.org/doi/10.1145/3796236). Full relevant texts were read.

## 17. Accuracy and trust of AI notification/message summaries

**Question.** Do 2022–2026 studies measure both accuracy/errors and user trust/reliance for AI summaries of notifications or messages?

**Result.** **No direct notification/message-summary study found.** Adjacent full texts include Sim et al. 2026 video-summary/memory experiment, Wang et al. 2025 virtual-focus-group study with 326 valid participants and manually written AI summaries, Akpinar et al. 2026 survey of N=69 ML researchers/practitioners evaluating abstracts, and a 2025 ACM reliance study with final N=308 on controlled LLM answers, not summaries.

**Key results.** Sim: 65% of summaries inaccurately described at least one of 19 central details; mean 1.15 central-detail errors, 6.1% of described central details; 60% contained at least one hallucination/addition; mean 2.05 noncritical inaccuracies. After misleading summaries, 44.8% answered the critical traffic-sign question correctly versus 83.6% after consistent summaries, chi-square=53.937, p<.001. AI versus human labels did not matter: 46.3% versus 43.4% correct, chi-square=.136, p=.712. AI trust composite alpha=.959, M=3.10, SD=.97; trust did not predict correct memory, beta=-.344, p=.366. Wang reported trust M=3.77, SD=1.05; application perception M=4.98, SD=1.23; satisfaction M=5.52, SD=1.12; behavioral reliance was not measured. Akpinar found positive trust coefficients for LLM-generated beta=.544, human beta=.776 and LLM-edited beta=.831; LLM-edited abstracts were selected by 55% versus 27%–28% for alternatives, but no ground-truth accuracy measure was reported. The adjacent reliance study found agreement with incorrect answers 78.2% no explanation/source, 82.8% explanation, 68.2% sources and 76.9% both; source clicks were only 22.1%–28.2%.

**Limitations.** Video and research abstracts are not personal notifications/messages; Wang summaries were manually written; Akpinar was expert/cross-sectional; the reliance study used controlled QA. No exact notification/message-specific accuracy-trust number exists in the located full texts.

**Design implication.** Treat summaries as reversible assistive views, preserve the source, show uncertainty and source access, wait for explicit response before acting and require stronger approval for sending, deleting, filing, forwarding or other consequential message operations. Learn from corrections and explicit reactions, not trust or positive attention; do not infer approval from gaze/pointing.

**Links.** [Sim arXiv](https://arxiv.org/html/2609.28820v1), [Wang](https://www.sciencedirect.com/science/article/pii/S2949882125000829), [Akpinar arXiv](https://arxiv.org/html/2601.15556v1), [adjacent reliance study](https://dl.acm.org/doi/10.1145/3706598.3714020). Full texts were read; exact target evidence is absent.

# Synthesis against the seven rules

1. **Volunteer help only at task boundaries — partially supported, not proven.** Coco directly uses compact invitations, engagement gates and expiry; Oviatt supports task-sensitive rather than universal multimodality; Mahmood, Sidekick and Codellaborator support boundary-aware timing. But no qualifying study randomized boundary-only help against immediate help. The breakpoint search found no exact replication, and the PC-signal/ambient searches found no field validation.

2. **Maximum wait for every offer — open.** Oviatt’s pen-to-speech lag (mean 1.4 seconds; all <=4 seconds), Mahmood’s >2-second filler/>6-second small-talk thresholds, Coco’s auto-expiring offer and Codellaborator’s 30-second/15-second adaptive thresholds are compatible design precedents, not universal offer-time evidence. No study tested a maximum-wait policy directly.

3. **Copy, not move, when adapting layout — open, with a safety rationale.** No qualifying item directly tests copy-versus-move layout adaptation. Preserving originals and using previews/copies is a design implication, not an empirical finding.

4. **Learn mostly from the user’s own reactions — partially supported, but not exclusively.** Coco is the strongest direct support: engagement, dismissal, explicit requests and repeated/stuck behavior drive adaptation, with the 10-person proxy F1 rising .199 to .515. Oviatt’s stable user-specific integration patterns also support individual adaptation. Lee & See cautions that trust is shaped by context, culture, reputation and indirect information; missed-opportunity labels and synthetic benchmarks weaken claims of purely reaction-driven learning.

5. **Voice during visual work; card during read-write-talk — partially supported by modality-fit evidence, not directly validated as a rule.** Oviatt’s pen/speech complementarity, Hey Dashboard!’s voice-plus-highlighting and chat trace, Sidekick’s speech/visual replay and co-presence studies’ support for a non-voice path all support modality-sensitive design. No study directly randomized voice versus card by visual versus read-write-talk activity.

6. **Gaze/pointing is referent, not approval — supported conceptually and by direct gaze/gesture design evidence, but not as a universal approval experiment.** Pfeuffer explicitly separates eye selection from hand confirmation; Just Like This shows pointing grounds the target while motion specifies manner; Oviatt finds point-and-speak is a minority pattern; oversight and summary/reliance studies show attention, visibility and trust can coexist with error. No study establishes a population-level gaze/approval effect.

7. **Approval by risk level, not every action — supported, with qualifications.** Lee & See’s central calibration principle supports consequence-sensitive reliance. Voice/privacy studies show low-stakes entertainment is more acceptable than personal, health, account, purchase or setting-changing actions. Oversight results show per-action confirmation was not uniformly safer, plan-based strategies reduced problematic-action odds (OR=.24, 95% CI [.14,.42]), yet runtime intervention remained uncommon and “Approve Similar” could produce procedural approval. RAG memory and summary evidence support explicit approval for significant inferences or consequential message actions. Risk-tiered approval is the best-supported rule, but no study validates one universal taxonomy or threshold.

## Overall conclusion and open questions

The evidence most clearly supports complementary, task-sensitive modalities; separation of referent from confirmation; inspectable/reversible adaptation; selective rather than continuous intervention; learning from individual behavior with safeguards; and consequence-sensitive approval. The strongest unresolved gaps are copy-versus-move adaptation, universal maximum waits, direct voice/card comparisons by activity, naturalistic PC-signal timing, ambient-agent field deployment, longitudinal self-presentation changes and notification/message-summary accuracy plus trust.

### Unresolved source/access caveats

- Oviatt CHI’99 complete paper was not independently extracted; the 41% error-reduction figure comes from a later Oviatt summary, not the CACM text.
- The Coco corpus count is inconsistent: abstract/project page says 3,259 annotations, while the paper body and Appendix C sum to 3,279.
- No qualifying direct study was found for breakpoint-only versus immediate help, copy-not-move layout adaptation, recent naturalistic PC-signal interruptibility, combined ambient AI-agent field deployment, longitudinal autonomous presentation changes or notification/message-summary accuracy plus trust.
- Several design implications are indirect rather than direct tests of the seven rules; exact numbers should not be generalized beyond their samples and tasks.
