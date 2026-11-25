# ADR-022: Kept answers (a new kept-data category)

**Status:** specified 2026-11-25 on the owner's decision; built on `claude/answer-retention-cca1ef`, **not merged and
not verified on the real PC**. **A product-rule change: review by someone other than its author before merge.**

## Context

By design no answer was kept on disk: run records are content-free, the interaction log keeps the owner's words and
not Swift's answers. So a restart lost the pins (Halo A4), "what did you find about …" (A1) and "Open the answer"
(B12). The owner decided (2026-11-25) that pins and answers must survive a restart.

## Decision

Swift keeps **answers the owner can see again**, in one file, with a retention limit per kind. Nothing else.

| Kind | What is kept | How long | Cap |
|---|---|---|---|
| Pinned answer | the answer as shown (summary, details, caveat), the owner's words as the title, when | until the owner unpins it or clears them | 20 pins |
| Recent answer | the same, for a request that ended `done` | `answers.keep_days` (default 7; 0 keeps nothing, pins included) | 50 answers |

- **Where:** `%LOCALAPPDATA%\Swift\answers.json`, beside `parked.json` (the data folder, never the config folder).
- **Size:** a summary at most 4,000 characters; details dropped (the summary kept) if they are over 16,000 characters
  as JSON; the file at most 1 MB (the oldest unpinned answers go first).
- **Not kept:** failed, stopped and rejected answers; confirm cards, drafts, artifacts and files; steps; audio;
  what the worker read; the stack's waiting items (`parked.json` holds those). "Other important context" is **not**
  kept: the previous exchange and the context pack are rebuilt per request, and what the owner wants remembered is
  what memory ("remember that …") is for.
- **Not encrypted.** A plain file, like `interactions.jsonl` (the owner's words in full) and `memory/`. Encrypting it
  (Windows DPAPI) would guard only against another account or a copied disk, never against code running as the
  owner, and would make one file unlike its neighbours. Owner to confirm (below).
- **Seen and cleared by the owner:** History and the pin shelf list them. **Tray: Clear kept answers** (a gesture)
  deletes the file and empties History and the pins. Unpin removes a pin; the answer then ages out like any recent
  one. `answers.keep_days: 0` deletes the file at start. **A spoken "forget my history" is not built:** it can't be
  undone, so under the levels it needs its own approval design (open decision).
- **Marked as from before.** An answer loaded after a restart carries the card's note line "From before Swift
  restarted · <when>", so it can't be taken for today's work. The answer text is unchanged, and it is still the
  worker's text, shown as before.

## Rules this keeps (CLAUDE.md)

- **A kept answer never acts.** It is displayed, and that is all: no code reads it to choose a recipient, address,
  path to delete, memory or trust, and nothing about it approves anything or becomes a learned example.
  `recent.found` only shows it again, as it did within a session.
- **A reopened answer is not a new run.** Nothing runs; a reply to it is a new request in the owner's words.
- **`swift.log` holds no content.** The module logs counts and reasons only (no title, summary or detail). Tested.
- **Audio never leaves the PC**, and nothing sends this file anywhere. The kept answer text is not added to what is
  sent to the model for a later request.
- **A worker can't read it:** the data folder is on the never-read list (`_swift_s_own`).
- **A corrupt, wrong-version or oversized file is ignored** (set aside as `answers.json.bad`); Swift starts with
  none. A read failure never blocks start-up.

## Specified, implemented, verified

- Specified: all of the above.
- Implemented: `src/swift/kept_answers.py`, `src/swift/recent.py`, tests in `tests/unit/test_kept_answers.py`.
- Verified: nothing on the real PC yet; the owner checks are in the ledger.

## For the owner

1. Are 7 days for recent answers, no age limit for pins, and 50 and 20 the right limits?
2. Plain file or encrypted? (Recommended: plain.)
3. A spoken "forget my history": wanted, and at which level? (It can't be undone, so recommended: its own card.)
4. The native right-click tray menu (`lib.rs`) does not have **Clear kept answers**; only the overlay's tray pane does.
