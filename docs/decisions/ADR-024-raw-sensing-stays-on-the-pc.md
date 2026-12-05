# ADR-024: Raw sensing stays on the PC (I8 for audio, screen and camera)

- **Status:** Proposed (draft, 2026-12-05). Francis accepted the decision on 2026-12-03 ([`vision-v3.md`](../product/vision-v3.md)
  §10, 4a); not in force until a second reviewer passes this ADR. Layer 1 (an invariant).
- **Decided by:** Owner (2026-12-03); ADR review pending
- **Design:** [`module-3-presentation-policy.md`](../design/module-3-presentation-policy.md)
- **Amends:** I8 in [`action-authority.md`](../product/action-authority.md) §0.1 and `CLAUDE.md` ("Audio never leaves
  the PC", "No hands-free listening while locked, away or paused"). Closes handoff decision 26 (screenshots to a
  cloud model) as *no*.

## 1. Why

I8 names audio only. v3 adds the screen (C9, after step 6) and maybe a camera (vision §4, §8). Without a rule for
them, the first screen or camera feature would set the rule by accident.

## 2. Decision

**I8, generalised:** *Raw sensing (audio, screen, camera) never leaves the PC; nothing is sensed hands-free while
you're not there; logs hold no content.*

- **Raw sensing** is: audio samples; screen pixels, and screen content captured without a request (OCR, UI
  Automation text gathered in the background); camera frames. What Swift *derives* and keeps locally (a transcript,
  "a film is playing", "a call is on") is not raw, but it is content if it holds your words, titles or names, and
  then it follows the logging rule.
- **Not raw sensing**, so unchanged: the words of a request, which go to the model that answers it (`CLAUDE.md`,
  "Audio never leaves the PC"); text a worker reads from an app *for your request* through the desktop tools
  (ADR-012), which is worker-read content under I1; window rectangles, input time, the notification state and which
  apps hold the microphone (`workspace.py`, `calls.py`), which carry no content.
- **"Hands-free while you're not there":** no microphone listening, screen capture or camera sampling while the
  screen is locked, you're away, or listening is paused. One gate decides it for every sense: `intake.hears` today
  (audio only); screen and camera sampling must ask the same gate.
- **A camera** is off by default and approves nothing until a design review shows a gesture is deliberate and aimed
  (vision §7, layer 3).

## 3. Where the code enforces it, and its tests

| Part | Code | Test |
|---|---|---|
| Audio stays local | `audio/recorder.py`, `stt/transcriber.py`; offline env (`swift/__init__.py`) | `test_offline_env.py`, `test_recordings.py` (sockets cut): exist |
| No raw sense reaches the network | Raw-sensing modules (`audio/`, `stt/`, and any future `sensing/screen*`, `sensing/camera*`) import nothing that sends: no `connectors`, `executors`, HTTP or socket modules | **New** `tests/unit/test_raw_sensing_stays.py`: an import-graph scan like `test_structure_ratchet.py`; fails if a raw-sensing module (or one it imports) can reach a sender |
| One gate for every sense | `intake.hears` (rename to `senses` when a second sense exists), called by every sampler | **New**, with the first screen or camera code: each sampler refuses while locked, away or paused, failing with the guard removed |
| Logs hold no content | `logging_setup` redaction; `runlog.SUMMARY_FIELDS`; the adaptation log's allow-list (ADR-025) | existing log tests; the adaptation log's field test |

Nothing in today's code breaks the generalised rule (checked 2026-12-05: no screen or camera capture in `src/swift`;
the `screenshot` system action saves locally through Windows). The new import test is written in step 5, slice 4,
so it guards C9 before C9 exists.

## 4. Consequences

- C9 must keep screen images and background-captured text on the PC; a screen feature that needs a cloud model to
  read an image needs a new owner decision changing I8.
- Handoff decision 26 ("screenshots to a cloud model as a fallback", deferred) is answered *no* by this ADR.
- Privacy statement ([`privacy.md`](../security/privacy.md)) gains a row per sense when its code lands.

## 5. Review

Layer 1: a second reviewer who didn't write it, before it's in force; then `CLAUDE.md` and `action-authority.md`
§0.1 are updated in the same commit.
