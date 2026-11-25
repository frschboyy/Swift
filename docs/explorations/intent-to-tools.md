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
2. **`show_result` has never been used.** In 50 agent requests logged since it was built (2026-11-15 to 11-25; 11 of
   them ended in an error), no step calls it. The only place that says when to use it is its own 1,842-character
   description. The system prompt asks for a short final answer and never mentions form.
3. **The folder request had two faults.** The worker skipped the tool (proven, §1). And had it used the tool properly,
   naming the folder, Swift would have crashed (TREE-01, proven, fixed).
4. **A missing tool looks like a wrong choice.** Glob lists files and leaves folders out, so "what's in my documents" was
   answered "four files" for a folder that also had three folders; the other way is a shell command and an approval card.
5. **Proposal:** one table from needs to tools, not from requests to tools (§3). It suggests and never grants, so a
   wrong guess costs a plainer card, never an action. First step: put it in the prompt and measure it (§5, P1).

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
| "what's in my downloads, and which is the biggest?" | `ls -laS` on a card (eval) | Tree and a one-line answer | The same. The tool is built; the worker's choice isn't verified |
| "should I get a laptop or a tablet?" | Words, 2 of 2 (eval) | Compare | Nothing says to |
| "the steps from a bill to a law in Kenya" | Words, 1 of 1 (eval) | Diagram | Nothing says to |
| "average rainfall in Nairobi, January to June" | Words and a caveat, 1 of 1 (eval) | Chart | Nothing says to |
| "compare the two plan notes in my documents" | Not answered in the eval | List, read, then compare: a combination | Nothing describes combinations |
| "what's the difference between TCP and UDP" | Light lane when on: no tools at all | Compare, or words | The lane is chosen by wording, before form is considered |
| "show me the invoice PDF in my downloads" | Not answered in the eval | Preview | Nothing says to |
| "what projects do I have" | Agent, light | Cards, from the project folders `LocalOpener` knows | Swift holds the answer and the worker doesn't |
| "is my timer running?" | Agent | The timer list | Outside the system grammar; "what timers do I have" works |
| "He tweaked. What time is it?" (owner, 11-18) | Agent; another like it ran `date` on a card (11-25 03:01) | Fast lane | Whole-utterance match; a misheard wake phrase stays in the words |
| "show me how the water cycle works", beside another request | "No request by that name" | Diagram | IA-05 |

### Baselines

- **Parity:** 413/423, 0 harmful, unchanged by this branch. **`eval/intent`:** no change in this branch; dead ends 14, false actions 1, wrong guesses 0.
  Both measure which lane acts, so neither can see form: every row in the table above that is "agent" passes both.
- **Swift's own folder answer:** over 1,505 rows of five eval sets it takes 0. Over the owner's whole log it takes 2, both folder requests.
- **`eval/toolmap`:** 20 cases, 4 modes. **Incomplete:** the owner's Claude account reached its 5-hour limit, so 8 of 40 runs
  answered in `base` and almost none in `tool`; `map` and `hint` didn't run. What the answered runs show: `show_result`
  0 of 8 in `base`; in `tool`, the four file requests that reached a tool call all chose `list_folder` (then hit TREE-01
  or the limit). Too few to rank anything.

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
| **`list_folder`:** Swift lists, the worker says if the list is the answer (`show`), so a listing can be one step of a combination | Partial: the worker still chooses it | Task | Yes; unit tests | **Not with the real worker on the final code** |
| The card says "Listed by Swift, from the folder", not "by the worker" | Root | Cards mark whose words they are | Yes; drawn in the harness | Not on the real PC |

**Product rules:** only inside the read folders (`ReadScope`, the one that judges the worker's reads), level 0, names and
sizes only; hidden, system and never-read entries and names with bidi characters are left out; nothing is deleted
or opened; no path in `swift.log`. Opening a row still goes through `files.target`. A listing Swift makes itself is not sent to a model, unless the owner follows up.

**Left out on purpose:** the Desktop folder (not a read folder by default, so it still asks), dates, subfolders, and any request that says more than the folder.

## 5. Proposal, ranked

Ranked by expected gain against risk. P1 and P2 are a working loop: measure, then keep what helps.

| # | What | Gain | Product rules | Tests it needs |
|---|---|---|---|---|
| **P1** | **The table in the prompt.** §3 as about 120 words in `SYSTEM_PROMPT` (`MAP` in `eval/toolmap/score.py`), and `show_result`'s description cut to how, not when | Every shape, every phrasing, combinations. No new code path | None changes. The text must not push a shape on a short answer | `eval/toolmap`: `map` against `tool` (ship only if fit rises and `over` doesn't); a unit test that the table and the shapes agree |
| **P2** | **Check the form at the end.** A Done answer in words that is plainly a table, a long list or a comparison, with no shape: Swift asks the same session once to show it. Judges the answer, so phrasing can't defeat it | Catches what P1 misses; the one part that is reliable rather than likely | One extra turn, read tools only, never after a side effect; a refusal leaves the words | Unit tests of the detector on the owner's saved answers; a seam scenario; the added time measured |
| **P3** | **A better tool at the moment of use.** A plain `ls`, `dir` or Glob `*` inside a read folder is turned back to `list_folder`, with no card | Removes approval cards for reads that need none | Only a whole, single listing command, parsed as `step_grant` does; anything else asks as today. Needs another author's review. "Using the terminal, list…" is used by owner checks to raise a card: keep it | Unit tests of the parser with adversarial commands; those checks re-run |
| **P4** | **Two pieces on one card**, or an agreed choice between them (a tree and a comparison) | Combinations shown, not only worked out | None | Seam scenarios; a Halo design decision first |
| **P5** | **One presentation owner:** fold `present` into `show_result` | Fewer ways to answer; text, lists and tables get the card too | None | The executor contract; workflows that list `swift.present` |
| **P6** | **A per-request suggestion** in the context pack, from the understanding step | Only if `hint` clearly beats `map`: that's the most any classifier could add | Words only; never from a page or tool output | `eval/toolmap` `hint`; `eval/intent` must not drop |
| **P7** | **Swift's own material, offered:** projects, timers and recent answers as read tools for the worker | "what projects do I have", "is my timer running" | Reads only; the timer's grammar is untouched | Unit tests; `eval/intent` gains those rows |
| **Not proposed** | Per-intent tool *removal* | Faster, smaller prompts | A wrong intent becomes a dead end (IA-01) | none |

Separate findings, not part of this: IA-05 ("show me …" beside another request), and junk before a fast-lane question.

## 6. Decisions for the owner

1. **Run the measurement?** `eval/toolmap` in all four modes, two runs a case, is 160 short runs on your Claude account, on
   Haiku. It shares the 5-hour limit with Swift itself, so run it when you aren't using Swift. P1 waits for it.
   ```bash
   PYTHONPATH=src python eval/toolmap/score.py --mode tool --reps 2
   ```
2. **Two pieces on one card** (P4): allowed, or always the one that answers best?
3. **P3's card:** may Swift turn a plain listing of a read folder into its own list without asking? The rules already let reads there go without a card.

## 7. Limits

I wrote the eval cases and their wanted forms, and they're few. `fit` scores the shape, not whether the content is right.
The log's 50 requests are mostly testing and system actions, so they say little about which shapes daily use would want. The
worker's choices depend on the model version. No owner check was written, because campaign-1 is open (it forbids new checks).
