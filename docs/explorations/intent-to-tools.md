# From what the owner wants to the tools that serve it (2026-11-25)

- **Status:** study and proposal, not decided. No ADR. Built beside it: folder listings only (§4). The rest waits for the owner.
- **Asked by the owner:** good harnesses map a request to the right tools, and that improves the answer. The mapping
  should be robust: several kinds of request may be served by one tool, one tool may be better than another, or a
  combination may be best. So understand the intent, then choose the tool or tools most likely to improve the output.
- **Builds on:** [`intent-architecture.md`](intent-architecture.md) (IA-01: what the owner *asked for*; this is what
  *serves* it), [`ownership.md`](../architecture/ownership.md), `docs/handoff/halo-b8/PROGRESS.md` (B4, B13).
- **Measured with:** the owner's log, `eval/intent`, `eval/parity`, and the new `eval/toolmap` (the real worker on made-up files).

## In short

1. **Nothing connects intent to presentation today.** IA-01's understanding step records the speech act and the family,
   and nothing downstream reads them for tools or presentation. The demand estimate picks a model. Every agent request gets the same tools.
2. **`show_result` has never been used in the owner's log.** In 50 agent requests logged since it was built (2026-11-15 to 11-25; 11 of
   them ended in an error), no step calls it. The only place that says when to use it is its own 1,842-character
   description. The system prompt asks for a short final answer and never mentions form.
3. **The folder request had two faults.** The worker skipped the tool (proven, §1). And had it used the tool properly,
   naming the folder, Swift would have crashed (TREE-01, proven, fixed).
4. **A missing tool looks like a wrong choice.** Glob lists files and leaves folders out, so "what's in my documents" was
   answered "four files" for a folder that also had three folders; the other way is a shell command and an approval card.
5. **Measured (2026-11-25, 160 runs):** `list_folder` took folder requests from 1 of 12 to 10 of 12 and approval cards
   from 2 to 0. A perfect suggestion per request fits 36 of 40, against 27 for the same table in the prompt and 24
   without either. My first ranking put the prompt first; the measurement doesn't support that (§5).
6. **`show_result` refused good calls before Swift saw them** (SHAPE-01, **fixed**): one flat schema for seven shapes, whose
   fields collided. It didn't explain the repeated comparison calls; those are malformed by the model (SHAPE-02, **fixed**:
   the schema's fields now say which shape uses them and what they hold).
7. **P2 built and kept (2026-11-26, 152 runs):** a note per request from Swift's own reading of the words (`suggest.py`)
   took fit from 26 to 38 of 40 and, on phrasings written before its cues, from 14 to 21 of 26. `over` stayed 0. A
   note that is wrong on purpose did no harm beyond one odd card in 20 (§2, §5).
8. **Proposal:** one table from needs to tools, not from requests to tools (§3). It suggests and never grants, so a
   wrong guess costs a plainer card, never an action.

## 1. The folder request, traced

| What | Evidence | Claim |
|---|---|---|
| 2026-11-25 13:29, "What in my documents folder?": agent, light, Haiku. `propose_step`, then `ls -la` on an approval card; 15 s; names in words | Interaction log; no `show_result` step | **Proven:** the worker skipped the tool |
| A tree with a verified root raises in `show_result` and again when the run ends | Reproduced on `main` at 2ab947d, no model | **Proven:** Swift would have refused it. Not what happened at 13:29 |
| The same words in the eval, before this change | 2 of 2 answered runs: Glob, then words, the three folders missed | **Proven** (small) |
| "show me files in downloads" | Not in the log under those words | **Unproven** for that request |
| Beside another live request, "show me files in downloads" got "no request by that name" | Seam replay | **Proven** (IA-05); fixed for folders only |

Earlier logs couldn't settle this: a Claude session sees a stale private copy of `%LOCALAPPDATA%\Swift` (2ab947d).

## 2. How it works today

| Stage | Where | What it decides about tools or form |
|---|---|---|
| Fast, system and other local answers | `routing/rules.py`, `fast.py`, `system/` | Its own answer in a fixed form. Whole-utterance matches only |
| Open | `routing/local.py` | Opens a known app, folder or project |
| Understanding (IA-01) | `system/understand.py` | Speech act and system family. Recorded only, apart from Swift's guess |
| Demand | `demand.py`, `classifier.py` | Haiku or Sonnet |
| Workflow | `workflows/library` (3 packages) | The only per-intent tool set: a playbook and a grant. `show_result` isn't a capability, so a package can't ask for a shape |
| Worker tools | `claude_code._options` | The same for every request: Read, Glob, Grep, Edit, Write, Bash, web, Swift's tools, `show_result`, and now `list_folder` |
| Reads | `executors/read_scope.py` | Where, not which tool |
| Form | `show_result` (7 shapes) and `present` (text, list, table) | The worker's choice. **Two tools for one job:** `present` publishes an artifact, `show_result` sets the Done card; neither mentions the other |

**One shape per answer.** `run.shape` holds one and the last wins. "What's in X, and compare the two newest" can't show both.

### Gaps, with example requests

The fit column is my judgment, not a measurement.

| Request | Today | What fits | Cause |
|---|---|---|---|
| "what's in my documents folder" | Words, after a card | Tree | No listing tool. **Built** (§4) |
| "what's in my downloads, and which is the biggest?" | `ls -laS` on a card (eval) | Tree and a one-line answer | The same. With the tool, words 2 of 2: it lists, but doesn't show |
| "should I get a laptop or a tablet?" | Words, 2 of 2 (eval) | Compare | Nothing says to |
| "the steps from a bill to a law in Kenya" | Words, 2 of 2 (eval) | Diagram | Nothing says to |
| "average rainfall in Nairobi, January to June" | Words and a caveat, 2 of 2 (eval) | Chart | Nothing says to |
| "compare the two plan notes in my documents" | Words, 2 of 2 (eval) | List, read, then compare: a combination | Nothing describes combinations |
| "what's the difference between TCP and UDP" | Light lane when on: no tools at all | Compare, or words | The lane is chosen by wording, before form is considered |
| "show me the invoice PDF in my downloads" | The worker tried preview; my test PDF was broken | Preview | Not measured |
| "what projects do I have" | Agent, light | Cards, from the project folders `LocalOpener` knows | Swift holds the answer and the worker doesn't |
| "is my timer running?" | Agent | The timer list | Outside the system grammar; "what timers do I have" works |
| "He tweaked. What time is it?" (owner, 11-18) | Agent; another like it ran `date` on a card (11-25 03:01) | Fast lane | Whole-utterance match; a misheard wake phrase stays in the words |
| "show me how the water cycle works", beside another request | "No request by that name" | Diagram | IA-05 |

### Baselines

- **Parity:** 413/423, 0 harmful, unchanged by this branch. **`eval/intent`:** no change in this branch; dead ends 14, false actions 1, wrong guesses 0.
  Both measure which lane acts, so neither can see form: every row in the table above that is "agent" passes both.
- **Swift's own folder answer:** over 1,505 rows of five eval sets it takes 0. Over the owner's whole log it takes 2, both folder requests.
- **`eval/toolmap`:** 20 cases, twice, in 4 modes on Haiku, with the owner's OK. 160 of 160 answered, $0.28 by the CLI's count.

| Mode | Fit | Folder | Combo | Compare | Diagram | Chart | Mindmap | Preview* | Words | Shape where words fit | Cards | Mean time | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `base` (no `list_folder`) | 13/40 | 1/12 | 0/4 | 0/4 | 2/4 | 0/2 | 0/2 | 0/2 | 10/10 | 0 | 2 | 8.4 s | $0.032 |
| `tool` (this branch) | 24/40 | 10/12 | 0/4 | 2/4 | 2/4 | 0/2 | 0/2 | 0/2 | 10/10 | 0 | 0 | 4.5 s | $0.031 |
| `map` (and the table in the prompt) | 27/40 | 10/12 | 0/4 | 2/4 | 3/4 | 2/2 | 0/2 | 0/2 | 10/10 | 0 | 0 | 5.5 s | $0.093 |
| `hint` (and a perfect suggestion) | 36/40 | 10/12 | 4/4 | 4/4 | 4/4 | 2/2 | 2/2 | 0/2 | 10/10 | 0 | 0 | 6.5 s | $0.124 |

\* Preview measures nothing: my made-up PDF is broken, so it couldn't fit in any mode.

  - **Wrong, not only plain:** in `base`, all 8 answers about Documents left out its three folders; some said there are none.
  - **The two folder misses** are "which folders do I have", answered correctly in words in every mode. My label is arguable.
  - **`list_folder` was called in 20 of 40 runs.** The only words case that used it needed a listing ("is there a file
    called budget"), and it didn't show one. For "what's in
    my downloads, and which is the biggest?" the worker listed but chose not to show, so the tool's `show` wording is too narrow.
  - **`map` gained 3 runs in 2 cases**, which two repeats can't tell from chance. **`hint` gained 12.**
  - **`hint` is a ceiling, not a design:** it was told my own label, never a wrong one. What a wrong suggestion does wasn't measured.
  - **Failing calls:** 8 of the 16 `hint` runs that used `show_result` needed two or more calls, and 5 moved to Sonnet for
    "tool calls kept failing". SHAPE-01 is **not** why, at least for comparisons: 9 later runs, kept in view, show the model
    nesting values inside `items` (SHAPE-02). The table was measured before SHAPE-01's and SHAPE-02's fixes and not rerun.
  - **SHAPE-02 measured** (2026-11-25, with SHAPE-01's fix, on Haiku; every call's outcome is now counted by `score.py`).
    35 runs before and 35 after, plus one smoke run and 6 unmatched before-runs of compare-1 in `hint`, which had no refusal (77 in all):

    | Case (mode) | Runs each | Refused calls, before: schema / Swift | After | Runs with more than one call | Fit | Mean time |
    |---|---|---|---|---|---|---|
    | compare-1 (`tool`) | 5 | 3 / 0 | 0 / 0 | 3 to 0 | 5 to 5 | 7.9 to 5.9 s |
    | compare-2 (`hint`) | 10 | 4 / 0 | 1 / 0 | 4 to 1 | 10 to 10 | 8.0 to 5.6 s |
    | combo-2 (`hint`) | 6 | 0 / 0 | 0 / 0 | 0 to 0 | 6 to 6 | 8.5 to 6.7 s |
    | mindmap-1 (`hint`) | 4 | 0 / 4 | 0 / 0 | 0 to 0 | **0 to 4** | 5.7 to 4.7 s |
    | diagram-1, diagram-2, chart-1 (`hint`) | 2 each | 0 / 0 | 0 / 0 | 0 to 0 | 6 to 6 | 7.9 to 7.7 s |
    | words-1, words-3 (`hint`, no note for words) | 2 each | 0 / 0 | 0 / 0 | 0 to 0 | 4 to 4, no shape shown | 2.3 to 3.2 s |
    | **All** | **35** | **7 / 4** | **1 / 0** | **7 to 1** | **31 to 35** | **7.1 to 5.8 s** |

    Cost is unchanged ($0.0012 a run). No run moved to Sonnet, before or after, so fewer moves isn't shown. compare-1's 3 in 5
    and the mind map's 4 in 4 are small samples; the pooled comparisons, 7 of 15 nested before and 0 of 15 after, are unlikely to
    be chance. The one refusal left is broken JSON text in `rows`. All runs before came first, so times are rough.
  - **Times are rough:** the modes ran one after another, `base` first, while other sessions were working.
  - **P2 measured** (2026-11-26, Haiku, after SHAPE-01 and SHAPE-02, 152 runs, $0.13 by the CLI's count). `suggest` is the code as it is plus
    `swift.suggest`'s note, read from the request's words by the real reader, not from my labels. `wrong` is a note in the same words naming a
    form that doesn't fit, on purpose (words get "diagram", a folder "compare", a comparison "diagram" and so on). **Held-out** is
    `eval/toolmap/heldout.jsonl`, 13 phrasings committed (19550fe) before the cues were written.

    | Cases (mode) | Runs | Fit | Folder | Combo | Compare | Diagram | Chart | Mindmap | Preview* | Words | `over` | Cards | Mean time | Cost |
    |---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
    | 20 cases (`tool`) | 40 | 26/40 | 10/12 | 2/4 | 2/4 | 2/4 | 0/2 | 0/2 | 0/2 | 10/10 | 0 | 0 | 6.7 s | $0.029 |
    | 20 cases (`suggest`) | 40 | **38/40** | 12/12 | 4/4 | 4/4 | 4/4 | 2/2 | 2/2 | 0/2 | 10/10 | 0 | 0 | 7.1 s | $0.041 |
    | held-out (`tool`) | 26 | 14/26 | 4/4 | 2/2 | 0/4 | 0/4 | 0/2 | 0/2 | - | 8/8 | 0 | 0 | 7.3 s | $0.016 |
    | held-out (`suggest`) | 26 | **21/26** | 4/4 | 1/2 | 4/4 | 2/4 | 0/2 | 2/2 | - | 8/8 | 0 | 0 | 7.4 s | $0.021 |
    | 20 cases (`wrong`, one repeat) | 20 | 16/20 | 6/6 | 1/2 | 1/2 | 2/2 | 1/1 | 0/1 | 0/1 | 5/5 | 0 | 0 | 6.0 s | $0.020 |

    \* Still the broken PDF: it measures nothing.

    - **The reader** names the labelled need in 17 of the 20 cases (preview is right but unmeasurable) and 10 of the 13
      held-out ones. Its three held-out misses gave no note, so they ran as `tool`: "walk me through how a vaccine…"
      (no step cue), "population … each decade" (decades aren't a cue) and "line up plan a against plan b" (no compare
      cue). I didn't add those cues after seeing them; they are the honest miss rate of a first set of cues.
    - **Where it gained:** every shape the reader named fitted, 2 of 2 or 4 of 4, except one held-out combination run
      (no note: the same in both modes). The combination with a listing ("what's in my downloads, and which is the
      biggest?") went from 0 of 2 to 2 of 2: the note says `show true`, which is P4's gap.
    - **Wrong notes:** the worker mostly ignored them. Words stayed words in 5 of 5 (no diagram for "how many arms"),
      folders stayed trees in 6 of 6. The harm: one choice ("laptop or tablet") drawn as a diagram (`other`), one
      combination and one mind map left in words. That is no worse than `tool`, which left those in words anyway, and
      it raised no card. One repeat only: the rate of odd cards (1 in 20) is rough.
    - **Not shown:** the real PC, Sonnet, longer or spoken phrasings, follow-ups in a thread (the note reads only the
      current words), workflow requests (no note when a workflow matched), and whether the content is right.

## 3. The design: needs, not requests

A request-to-tool table breaks as soon as it's phrased another way, and can't express a combination. Two questions do both:

| **What does it need?** (material) | Tool |  | **What form helps most?** | Tool |
|---|---|---|---|---|
| What's in a folder | `list_folder` |  | Where things are | tree |
| What a file says | Read |  | Choosing between options | compare |
| Where something is said | Grep, Glob |  | Steps, parts, order | diagram |
| What's new in the world | web search, fetch |  | Amounts across categories or time | chart |
| The owner's calendar, contacts, mail | Swift's tools |  | Ideas under a theme | mindmap |
| Now, sums, the PC's state | Swift's own lanes |  | The document itself | preview |
| What the model knows | nothing |  | A fact, a yes or no, chat | words |

- **Several needs give a combination:** "compare the two plan notes" needs files and their text, and the form is compare.
- **Several requests share a tool:** "what's in", "pull up everything I downloaded" and "which folders do I have" are one need.
- **The better tool wins by the table, not by habit:** `list_folder` before Glob or the shell for a folder.
- **Words are a form too.** Over-presenting is a fault; the eval scores it (`over`).

**Who understands, in order:** Swift's own narrow reading, where it's certain (free, instant, offline); the worker,
which is the best reader of intent Swift has; the embedding vote, as a hint only, since it detects topic and not
intent (IA-01 §4.3). It also isn't on the owner's PC today (its model file is missing), so nothing may depend on it.

**What keeps it safe:** the table only ever suggests. It adds no permission, changes no level, chooses no recipient,
address or path, and a tool it names still goes through `_ask`, `ReadScope` and the gateway. A wrong suggestion gives a
plainer or odder card. IA-01's lesson applies: never *remove* tools on a guess, or a misread becomes a dead end.

## 4. Built on this branch

| What | Label | Specified | Implemented | Verified |
|---|---|---|---|---|
| **TREE-01:** a worker's tree with a verified root reaches the card | Root | B13 | Yes; test fails without it | Not by the owner (check 436 hasn't passed) |
| **Swift answers the plain folder request itself** (`folders.py`): the tree, with no worker, card or cost | Root for those phrasings, partial for the request | Task | Yes; seam scenario, fails without it, also beside another request | Not on the real PC |
| **`list_folder`:** Swift lists, the worker says if the list is the answer (`show`), so a listing can be one step of a combination | Partial: the worker still chooses it | Task | Yes; unit tests | With the real worker on made-up files: 10 of 12. Not on the real PC |
| **SHAPE-02:** each field of the tool's schema says which shapes use it and what it holds | Root, for the cause found | B4 | Yes; a test holds the descriptions | 35 runs before and after on made-up files (§2). Not on the real PC |
| **SHAPE-01:** the tool's schema takes whatever Swift's check takes; a refusal before Swift is logged by tool name | Root for the schema; the repeated comparison calls are SHAPE-02 | B4 | Yes; tests fail without it | API accepts it; 4 of 4 real comparisons on made-up files. Not on the real PC |
| **P2:** a suggestion per request (`suggest.py`), added by the session as a context note when no workflow matched | Partial: cues miss some phrasings, and then nothing changes | §5 P2 | Yes; `test_suggest.py` (reader, fixed wording, session wiring, the owner's words never get the note); each guard's test fails with it undone | 152 runs on made-up files (§2). Not reviewed by another author, not on the real PC |
| The card says "Listed by Swift, from the folder", not "by the worker" | Root | Cards mark whose words they are | Yes; drawn in the harness | Not on the real PC |

**Product rules:** only inside the read folders (`ReadScope`, the one that judges the worker's reads), level 0, names and
sizes only; hidden, system and never-read entries and names with bidi characters are left out; nothing is deleted
or opened; no path in `swift.log`. Opening a row still goes through `files.target`. A listing Swift makes itself is not sent to a model, unless the owner follows up.

**Left out on purpose:** the Desktop folder (not a read folder by default, so it still asks), dates, subfolders, and any request that says more than the folder.

## 5. Proposal, ranked

Re-ranked after the measurement. What moved: the suggestion per request went from sixth to second, because it fitted 9
more runs than the prompt table; the prompt table went from first to fifth, because its gain is within chance at three times the cost.

| # | What | Gain (measured, or expected) | Product rules | Tests it needs |
|---|---|---|---|---|
| **P1** | ~~Fix `show_result`'s schema (SHAPE-01)~~ **built.** ~~A description on each schema field (SHAPE-02)~~ **built**: which shape uses it and what it holds | Measured (§2): refused calls 11 to 1 in 35 runs each, fit 31 to 35. Fewer moves to Sonnet not shown (none happened) | None changes; Swift's own check stays the one that counts | Done; the table in §2 |
| **P2** | ~~**A suggestion per request**~~ **built and kept** (`suggest.py`, its note in the context pack): one tool or several in order, from deterministic cues. The embedding vote isn't used (its model isn't on the owner's PC) | Measured (§2): 26 to 38 of 40, held-out 14 to 21 of 26, `over` 0, wrong notes no worse than none | Words only, made only from the owner's words, never from a page or a tool. It can't name a recipient, address or path | `eval/toolmap` with the real reader, **held-out phrasings**, and **wrong suggestions on purpose**; ship if fit rises well and `over` stays 0; `eval/intent` must not drop |
| **P3** | **Check the form at the end.** A Done answer in words that is plainly a table, a long list or a comparison: Swift asks the same session once to show it. Judges the answer, so phrasing can't defeat it | Expected: catches what P2 misses | One extra turn, read tools only, never after a side effect; a refusal leaves the words | Unit tests of the detector on saved answers; a seam scenario; the added time measured |
| **P4** | **`list_folder`'s `show`**: true when the list is any part of what was asked | Measured gap: combinations with a listing, 0 of 2 | None | `eval/toolmap` combo cases, more of them |
| **P5** | **The table in the prompt** (`MAP`) | Measured: 24 to 27, three times the cost. Not alone | None changes | Only with P1 done, and 5 or more repeats |
| **P6** | **A better tool at the moment of use.** A plain `ls`, `dir` or Glob `*` inside a read folder is turned back to `list_folder`, with no card | Less needed now: no mode with `list_folder` raised a card | Only a whole, single listing command, parsed as `step_grant` does. Needs another author's review. "Using the terminal, list…" is used by owner checks to raise a card: keep it | Parser tests with adversarial commands; those checks re-run |
| **P7** | **Two pieces on one card**, or an agreed choice between them | Combinations shown, not only worked out | None | Seam scenarios; a Halo design decision first |
| **P8** | **One presentation owner:** fold `present` into `show_result` | `base` used `present` for 2 folder listings, which kept the names in words | None | The executor contract; workflows that list `swift.present` |
| **P9** | **Swift's own material** (projects, timers) as read tools for the worker | "what projects do I have", "is my timer running" | Reads only | Unit tests; `eval/intent` gains those rows |
| **Not proposed** | Per-intent tool *removal* | Smaller prompts | A wrong intent becomes a dead end (IA-01) | none |

Separate findings, not part of this: IA-05 ("show me …" beside another request), and junk before a fast-lane question.

## 6. Decisions for the owner

1. ~~**SHAPE-02 (P1):** try the field descriptions next, with about 80 short runs to measure them?~~ Done (agreed by the owner): they helped, and are built.
2. ~~**P2:** build the suggestion as a branch, kept only if it passes the held-out and wrong-suggestion tests?~~ Built
   (agreed by the owner) and **kept**: it passed both (§2). Still to do before `main`: another author's review (it shapes
   what the worker does), and a look on the real PC.
3. **Two pieces on one card** (P7): allowed, or always the one that answers best?

## 7. Limits

I wrote the eval cases and their wanted forms, and they're few (20, two repeats, one model). One, preview, has a broken file and measures nothing. `fit` scores the shape, not whether the content is right.
The log's 50 requests are mostly testing and system actions, so they say little about which shapes daily use would want. The
worker's choices depend on the model version. No owner check was written, because campaign-1 is open (it forbids new checks).
