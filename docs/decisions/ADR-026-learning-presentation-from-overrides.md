# ADR-026: Learning presentation from overrides, without a card

- **Status:** Proposed (draft, 2026-12-05). Francis accepted the decision on 2026-12-03 ([`vision-v3.md`](../product/vision-v3.md)
  §10, 4c); not in force until a second reviewer passes this ADR. Built in roadmap step 7, not step 5. Touches the
  memory rule (layer 1 for actions; this ADR keeps it there and adds a presentation-only rule).
- **Decided by:** Owner (2026-12-03); ADR review pending
- **Design:** [`module-3-presentation-policy.md`](../design/module-3-presentation-policy.md) §4.4, §7, §8 (decision 6)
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
2. **Only after repeats:** the same override for the same kind of item in the same context at least 3 times
   [proposed number], and not contradicted since.
3. **Listed in "What Swift knows"** with where it came from ("You moved timer cards to the top 3 times"), and
   **resettable** one by one or all at once ("reset how you show things"), by voice or click.
4. **Never touches module A:** a learned preference can't change an approval level, a hold, what counts as
   shown or present, or any limit of ADR-025. It is an adaptation decision and passes `presentation.limits`.
5. **A pin beats it**, and "stop adapting" switches all learned preferences off without deleting them.
6. Action memory is unchanged: contacts, trusts, learned examples and anything else that can act are still written
   only from your words or an approved card.

## 3. Where the code enforces it, and its tests

| Part | Code | Test (each fails with its guard removed) |
|---|---|---|
| Kept apart from action memory | `memory.Store` gains a second `Kind`, `"presentation"` (today `Kind = Literal["memory"]`, `memory.py:32`), whose one extra source is `"learned"`, written only by `presentation` from adaptation-log counts | `Store.write` takes `"learned"` only for `"presentation"`; `"memory"` still refuses `"inferred"` and anything not `said`/`typed` in the owner's words or `approved` with a card (`memory.py:106-111`, unchanged) |
| Only after repeats | `presentation.learn(counts)`: threshold per kind and context | 2 overrides learn nothing; 3 do; a contrary override resets the count |
| Never touches module A | `decide` applies preferences *before* `limits`; `intake.approves` never reads preferences | a learned preference that would put an approval in the digest or speak a level-3 card is overruled by `limits` |
| Listed and resettable | "What Swift knows" lists `presentation` records with their source; "reset" deletes them | the list shows each; reset leaves action memory untouched |

## 4. Consequences

- The interaction layer's decision 6 is replaced by this ADR.
- Nothing is learned before the adaptation log has data (vision §9 steps 7-8); step 5 builds only the log.

## 5. Review

A second reviewer who didn't write it, before it's built (it sits next to the memory invariant); then
`action-authority.md` §3.1 gains a line saying presentation preferences are the one exception to "memory from
words or a card", and why it can't act.
