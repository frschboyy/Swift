# A2: a follow-up is part of the same run (design note, 2026-11-25)

Status: design, then built on `claude/a2-followup-run-284469`. **Needs review by someone other than its author**
(approval-adjacent: it touches what a run id means for Stop, approvals' scope and the journal).

## Today (read from the code, reproduced in `tests/unit/test_followup_same_run.py::test_today_*` before the fix)

A follow-up on a finished card (`source` `followup`, or `typed`/`click` with `continues`) is a **new `Run`** in
`session.py`: a new interaction record id, a new run record (`runs/<id>.jsonl`), a new provider run id (the id
every frame carries as `run_id`), a new `RunScope` (gateway digests, resolved recipients, `sent`), a new executor
`_Run` (step and plan grants). It shares only the **thread id** and the exchange context text. The overlay keeps
the same card for the thread (52dca0c) but Stop, the live view, the row, History and the journal name a different
run each time.

## What "same run" means, item by item

| Thing | Same run means | Unchanged |
|---|---|---|
| Run id the overlay sees (`run_id` on every frame, the row, Stop, watch, History key) | the thread's **first** run's id, for every frame of every follow-up | the provider's own run id stays inside (`_active`, `executor.cancel`): it is never shown |
| Run record | each request keeps its own file (content-free, written by `RunRecords`); the follow-up's `started` names `root` (the first run's record id), and the root's file gets `followup` / `followup_ended` events. `status(root)` is `running` while a follow-up runs | one file per request; no content added; the interaction log is still one line per request with the owner's own words |
| Journal | entries written during a follow-up name the **root** record id (`runs.current`), so one run's side effects read as one list | the gateway's own `run` field still wins; digests and `PENDING/ALLOWED` lines are per action |
| Stop | a Stop on the shared run id cancels the one **alive** Run of it (the follow-up). A Stop with none alive is ignored, as today | Stop of one run never stops another run; "stop" at rest, F6/F7 |
| Approvals | **none carry over.** The follow-up has its own `RunScope`, executor `_Run`, card request ids and gateway binding. An approval covers exactly the card it was given on (digest of one action) | `intake.approves`, the table in `CLAUDE.md`; `Exchange.approved` stays context for the worker, never authority |
| Plan / step grants, "ask me about everything" | grants live in the executor's per-request `_Run`: a follow-up starts with none (as today, so the same or stricter). "Ask me about everything" is global and unchanged | a Change or a redirect ends the grants (`_decide`) as before |
| Action gateway digests | per `RunScope`, per action, recomputed before running; the follow-up has its own scope, so `scope.sent` of the first run is not shared (nor is it needed: a digest is never reused) | `ActionGateway` untouched |
| Stack | one row per run id: History (`recent:<id>`) keeps the newest request of a thread only; the first run's finished row leaves `_runs` when the follow-up starts (no edge and card of one thread) | what waits and what counts as waiting |
| Badge count | unchanged: it counts waiting cards, and a follow-up adds none by itself (its own card, if any, is counted once as any card is) | |
| Logs | only ids (opaque hex) and event names; no words | `swift.log` holds no content |

## What must NOT change

- A new thread, a hotkey request on a card, "retry", a correction and an answer to a lane question get their own
  run id as today: only `followup`, `typed` and `click` continuing a thread join it.
- A worker's text never chooses what joins: the thread comes from the overlay's `thread_id` / Swift's own window.
- No approval, grant or digest is shared between the first run and a follow-up.

## Smallest design

New module `swift/threadrun.py` (`Roots`): `thread → first Run`, the provider-id → shared-id alias, the
`RunRecords` link. `session.py` gets about five lines: `_raw_send` goes through `Roots.sending` (so every frame,
including direct `outbound(..., run_id=self._run_id())` ones, carries the shared id), `_interaction` calls
`join`, `_run_once` calls `alias`, `_run_by_ui` prefers the alive run, `History` dedupes by run id.

## Not done / risks

- A follow-up's earlier answers in the overlay's thread history are as in 52dca0c; the overlay's own live-view
  state (`live.ts`) for a re-used run id is checked only by the seam scenario and the harness, not the real window.
- Answer retention (parallel session) edits `runs.py`/`recent.py`: my edits there are additive and small (`begin`
  gets `root`, `status` reads `followup_ended`, `_ended` dedupes).
