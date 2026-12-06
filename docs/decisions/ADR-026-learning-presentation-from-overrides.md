# ADR-026: Learning presentation from overrides, without a card

- **Status:** Proposed (draft 2026-12-05, learning model added 2026-12-06). Francis accepted the decision on
  2026-12-03 ([`vision-v3.md`](../product/vision-v3.md) §10, 4c) and set the bar on 2026-12-06 (design D11); not in
  force until a second reviewer passes this ADR. Built in roadmap step 7, not step 5. Touches the
  memory rule (layer 1 for actions; this ADR keeps it there and adds a presentation-only rule).
- **Decided by:** Owner (2026-12-03); ADR review pending
- **Design:** [`module-3-presentation-policy.md`](../design/module-3-presentation-policy.md) §2.2a, §4.4, §7, §8 (decision 6)
- **Amends:** [`interaction-layer.md`](../explorations/interaction-layer.md) decision 6 ("learned placements only
  from the owner's Yes"). **Keeps:** "Memory is written only from the owner's words or an approved card" (I1) for
  everything that can act, and "a learned example can only make Swift ask, never act" (§3.2).

## 1. Why

An adaptive Swift has to learn how you like things shown from what you do: moving a card, shrinking it, saying
"not now". Asking "Show here next time?" after every move is the follow-up prompt the research found annoying
(Weber et al. 2018), and the override is the strongest signal there is (vision §3).

## 2. Decision

1. **A presentation preference** (where, how big, when, which mode, for a kind of item in a context) may be learned
   from your overrides without a card.
2. **Only past a clear bar** (§2a): at least **80% likely**, resting on at least **3 separate occasions** (three
   drags in one minute count once), and **not explained better** by "making room" or by moving it back.
3. **Announced once, then listed.** The first time it applies, Swift says so once: "Putting results on screen 2
   from now on. [Undo]". After that it's on the Why page (and "What Swift knows") with its evidence ("you moved
   results to screen 2 on 2, 3 and 4 Dec"), its confidence and when it first applied, and **resettable** one by one
   or all at once ("reset how you show things"), by voice or click.
4. **Never touches module A:** a learned preference can't change an approval level, a hold, what counts as
   shown or present, or any limit of ADR-025. It is an adaptation decision and passes `presentation.limits`.
5. **A pin beats it**, and "stop adapting" switches all learned preferences off without deleting them.
6. **It only chooses within a rule's range** (design §2.2a step 4): between edge positions, say, never promoting
   an item to the front.
7. **Your words beat it:** "always put these here" applies at once as a stated preference and outweighs everything
   observed.
8. Action memory is unchanged: contacts, trusts, learned examples and anything else that can act are still written
   only from your words or an approved card.

## 2a. The learning model [P]

Neither a pile of if-statements nor a neural network: a small statistical model of your preferences with every
inference visible. A network is ruled out because one person gives dozens of these events a week (it would fit
noise), its answers can't be explained on the Why page, and it can't be held inside limits.

1. **Events with context.** Each reaction (moved from → to, resized, pinned, dismissed, opened, ignored, made
   bigger) is logged (design §7.1, no content) with: facet; task kind; who started it; workspace; the *type* of app
   in front (editor, browser, terminal, media, meeting), never its name; which monitor; what was under the card
   when you moved it (the text cursor, the focused element, the pointer) as a role; the time of day in broad
   buckets.
2. **Each preference is a probability that updates with evidence.** "Where do results go while I'm working" holds a
   probability per screen region, built from counts. Old evidence fades over two to four weeks [P, unmeasured], so
   changed habits win.
3. **Shared evidence between similar situations.** "Results while coding" with 2 observations borrows from "results
   anywhere" with 6; specific evidence takes over as it builds up.
4. **The bar** (§2.2): ≥ 80%, ≥ 3 separate occasions, no better explanation.
5. **Only inside a rule's range**, never touching approvals (§2.4).

**Telling "making room" from a place preference:**

| Signal | What it suggests |
|---|---|
| Before the move, the card covered the text cursor, the focused element, or where you clicked next | "Making room": learn **"don't cover what I'm working on"**, not the destination |
| Destinations land in the same spot on screen whatever was underneath | A place preference ("bottom-right") |
| Destinations vary but always keep away from the cursor | An avoidance preference |
| You moved it back later | Noise |
| You said on the Why page "I moved it because it was in the way" | The evidence is relabelled |
| You said "always put these here" | Applies at once; outweighs everything observed |

The useful comparison is "same spot on screen" against "same distance from what I'm working on": the first means
you like that place, the second that you don't want things in your way.

**Corrections.** "That's not why I moved it" on the Why page relabels those events; Keep turns a learned preference
into a stated one; Change, Reset and "turn off this kind of adapting" are always there; the history of changes
records whether you or Swift made each one.

**The path, v1 to v3.** Each version still outputs "a number inside a range, with a reason"; the fixed rules and the
Why page don't change between versions.

- **v1 (step 7):** counts with thresholds (the bar of §2.2 on plain counts, occasions de-duplicated).
- **v2:** the probability model, with shared evidence, fading and "making room" labels.
- **v3 (step 8):** a learned interruption predictor for timing (design §4.2), such as logistic regression, fitted
  from the hand-set weights after a few hundred deliveries. Research reports learned predictors beat hand-written
  rules there (Fogarty and Hudson; published, not checked on this PC).

Where else learning may help, still never deciding what anyone may do: the D8 comparisons (try the arms that work
more often, among arms that are all safe), and grouping similar kinds of item ("CI failed" with "deploy failed"),
which only names categories.

## 3. Where the code enforces it, and its tests

| Part | Code | Test (each fails with its guard removed) |
|---|---|---|
| Kept apart from action memory | `memory.Store` gains a second `Kind`, `"presentation"` (today `Kind = Literal["memory"]`, `memory.py:32`), whose one extra source is `"learned"`, written only by `presentation` from adaptation-log counts | `Store.write` takes `"learned"` only for `"presentation"`; `"memory"` still refuses `"inferred"` and anything not `said`/`typed` in the owner's words or `approved` with a card (`memory.py:106-111`, unchanged) |
| Only past the bar | `presentation.learn(events)`: per kind and context | 2 occasions learn nothing; 3 drags in one minute count once; 3 separate occasions at ≥ 80% do; a move back or a contrary override lowers it below the bar |
| "Making room" isn't a place | `learn` labels a move whose card covered the cursor, focus or next click | 3 moves away from the cursor to different places learn avoidance, not a destination |
| Announced once with Undo | `presentation` emits one notice the first time a preference applies | a second application emits none; Undo deletes the preference |
| Never touches module A | `decide` applies preferences *before* `limits`; `intake.approves` never reads preferences | a learned preference that would put an approval in the digest or speak a level-3 card is overruled by `limits` |
| Listed and resettable | "What Swift knows" lists `presentation` records with their source; "reset" deletes them | the list shows each; reset leaves action memory untouched |

## 4. Consequences

- The interaction layer's decision 6 is replaced by this ADR.
- Nothing is learned before the adaptation log has data (vision §9 steps 7-8); step 5 builds only the log.

## 5. Review

A second reviewer who didn't write it, before it's built (it sits next to the memory invariant); then
`action-authority.md` §3.1 gains a line saying presentation preferences are the one exception to "memory from
words or a card", and why it can't act.
