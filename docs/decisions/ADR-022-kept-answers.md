# ADR-022: Kept answers (a new kept-data category)

**Status:** specified 2026-11-25 on the owner's decision; implemented on `claude/answer-retention-cca1ef`, **not merged
and not verified on the real PC**. **A product-rule change: review by someone other than its author before merge.**
The first version of the code (`a98de31`) was reviewed and refused (20 findings, ANS-01); the second was reviewed
independently (`cf37b27`, 22 faults, three must-fix) and fixed; this text describes the code after that.

## Context

By design no answer was kept on disk: run records are content-free, the interaction log keeps the owner's words and
not Swift's answers. So a restart lost the pins (Halo A4) and "what did you find about …" (A1). The owner decided
(2026-11-25) that pins and answers must survive a restart, and, the same day, that **only the answers a worker (the
agent) produced are kept, never Swift's own** (memory, the time, system, `found`).

## Decision

Swift keeps **the worker's answers the owner can see again**, in one file, with a retention limit per kind.

| Kind | What is kept | How long | Cap |
|---|---|---|---|
| Pinned answer | the answer as shown (summary, details, caveat), the owner's words as the title, when | until the owner unpins it or clears them | 20 pins |
| Recent answer | the same | `answers.keep_days` (default 7; 0 keeps nothing, pins included) | 50 answers |

- **Which answers.** One that ended `done`, whose request was handed to a worker (`Run.sent`) and whose answer carries
  the worker Swift put on it from the run that produced it. Decided from the run, never from the words
  (`recent._by_worker`). The light lane's quick answers, "what did you find about …", "say that again", demos and
  Swift's own runs aren't kept. Pinning one of those says "Pinned until Swift restarts".
- **What a worker's answer holds is kept whole.** If the owner asked the worker about their calendar, email or a
  contact, the names, addresses and times in that answer are in the file. A worker's answer to a request with a
  password in it would be too, with the request's words as its title.
- **Where:** `answers.json` beside the interaction log (`%LOCALAPPDATA%\Swift` by default, like `parked.json`).
- **Size:** a summary at most 4,000 characters; details over 16,000 bytes as JSON are dropped and the card says "only
  the summary was kept"; the file at most 1 MB, in bytes (the oldest unpinned go first; 20 pins always fit).
- **Not kept:** failed, stopped and rejected answers; confirm cards, drafts, artifacts, files and file previews; a
  file tree's folder and Open buttons (its names are); steps; audio; what the worker read and didn't answer with; the
  stack's waiting items (`parked.json` holds those).
- **Limits hold while Swift runs.** An answer too old leaves History, `found` and the file within a minute, at start
  too, even one still an unread edge. One unpinned has its days from then. A pin past the 20th says it goes back to History at the next start. Pins keep
  their order. An answer is saved as it ends, the one in front too, and again if it changes; a failed write is tried
  at the next change or within a minute.
- **Not encrypted.** A plain file, like `interactions.jsonl` (the owner's words in full) and `memory/`. Encrypting it
  (Windows DPAPI) would guard only against another account or a copied disk, never against code running as the
  owner, and would make one file unlike its neighbours. Owner to confirm (below).
- **Seen and cleared by the owner:** History and the pin shelf list them. **Tray: Clear kept answers** is a permanent
  delete, so it is level 3: the click only asks, on its own card, through the gateway (`clear_answers`), which never
  waits behind running requests; a second click brings the card back. The approval is bound to what the card showed
  as it is when approved: a pin moved meanwhile voids it. Approved, it deletes exactly what had ended when the card
  was made: the file (a set-aside one too), History, the pins, the unread edges behind the card, and what a follow-up
  would carry of them (the conversation's exchanges, Swift's own last answer); "say that again" then repeats the
  Clear. A request still running, or one that ends while the card waits, is not touched: it goes into History, `found`
  and the file as usual. A delete that fails is said, and nothing is forgotten; a file that couldn't be read isn't
  cleared blind. **The owner was told a confirm step is
  recommended and has not answered that separately: the stricter side was built.**
- **Not cleared:** the interaction log, run records, journal, memory and parked conversations (privacy.md §7), and a
  draft or artifact still open in the session ("show me" after a send).
- **Marked as from before.** An answer loaded after a restart carries the card's note line "From before Swift
  restarted · <when>", so it can't be taken for today's work. The text is unchanged and still the worker's.
- **B12 "Open the answer" after a restart is not built.** Board 5 §2.9 wants the live view's button to open the run
  record in the reader. After a restart there is no live view to press it on, run records hold no content, the
  overlay's live runs and `_focus_row` know only this session's runs, and a kept answer has no steps or sources. What
  there is instead: the kept answer opens from History or the shelf, as a card.

## Rules this keeps (CLAUDE.md)

- **A kept answer never acts.** It is displayed, and that is all: no code reads it to choose a recipient, address,
  path to delete, memory or trust, and nothing about it approves anything or becomes a learned example. A restored
  file tree is names only, so it offers nothing to open.
- **The file is data, not trusted.** Every field read back is checked by the code that wrote it, unknown fields never
  reach the card, a shape goes through the same check as when the worker proposed it (`shapes.check`), and a time in
  the future counts as now. A hostile file can show text marked as from before, and nothing else.
- **A reopened answer is not a new run.** Nothing runs. **A reply to it, typed or spoken, starts a line of its own**
  (`recent.fresh_thread`, `recent.context`): it carries no other conversation's context and none of the kept text, and
  so does every reply after it with a card of that line in front, whatever became of the one before (misheard, a tap,
  Swift's own or the light lane's answer, a failure, "Try again", another request ending meanwhile). A spoken request
  made with the kept answer in front is taken as a reply to it: Swift can't tell them apart. The same holds for a
  reply to "what did you find about …" when what it found is from before. "New topic" ends the line for what is said next; a reply on a card itself still goes on from that card, as on any card. Not covered, as
  for any conversation: a spoken request with a card of this session in front, opened after a line, carries the
  last exchange, which may be the line's (no kept text; typed on that card, it carries the card's own). "Continue" and
  "finish the …" still pick up an unfinished conversation, as they do anywhere: the owner asks for it by those words.
  "What did you find about …" shows the kept text as Swift's own answer, which isn't sent with the next request.
- **`swift.log` holds no content.** Only counts, reasons and error classes are logged.
- **Audio never leaves the PC**, and nothing sends this file anywhere.
- **A worker can't read it:** `answers.json`, its `.bad` and its `.tmp` are on the never-read list wherever the
  interaction log was moved to (`_swift_s_own`), with the limits that list has for shell commands (X-20).
- **A corrupt, wrong-version or oversized file never blocks start-up.** It is set aside as `answers.json.bad` (the last
  one only; gone `keep_days` after it was set aside, or with Clear); Swift starts with none. One another program holds
  open (it can't be read or set aside) is never written over: Swift starts without it and tries again every minute,
  and the pins come back when it can. A half-written `.tmp` is deleted at the next start; writes are flushed to disk
  before they replace the file.

## Specified, implemented, verified

- **Specified:** all of the above, except what it says isn't built.
- **Implemented:** `src/swift/kept_answers.py` (the file), `src/swift/recent.py` (which answers, what a restart shows,
  a reply's context), `src/swift/clear_answers.py` (the card). Tests on the real `Session`:
  `tests/unit/test_kept_session.py`, `test_clear_answers.py`, the two kept-answer scenarios in `test_seam_replay.py`;
  on the file alone: `test_kept_answers.py`, `test_kept_scope.py`. 77 guards were undone one at a time: each failed a
  test except two kept on purpose (previews are refused twice, by `kept_answers` and by `shapes.check`; a Clear writes
  the answers that ended meanwhile itself, though the next save would too); guards no test could tell apart were
  deleted.
- **Verified:** nothing on the real PC yet; owner checks answer-retention-cca1ef-1 and -2. Not tested at all: a real
  power loss during a write, the tray's real window, and Clear while the owner is away (its card is held by `Attention`,
  which the tests' session doesn't have).

## For the owner

1. Are 7 days for recent answers, no age limit for pins, and 50 and 20 the right limits? A worker's answer can be up to
   24,000 characters, and past 16,000 bytes only its summary is kept.
2. Plain file or encrypted? (Recommended: plain.)
3. Clear kept answers asks on its own card first: keep it? (Recommended: yes; CLAUDE.md level 3 requires it.)
4. A spoken "forget my history": wanted, and at which level? (It can't be undone, so recommended: the same card.)
5. The native right-click tray menu (`lib.rs`) does not have **Clear kept answers**; only the overlay's tray pane does.
6. **Clear saved recordings** is the same kind of delete and still happens on one click (finding ANS-03).
