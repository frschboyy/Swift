# ADR-024: Raw sensing stays on the PC; Swift understands it locally

- **Status:** Proposed (draft 2026-12-05, rewritten 2026-12-06 before its review). Francis accepted I8 for all
  sensing on 2026-12-03 ([`vision-v3.md`](../product/vision-v3.md) §10, 4a) and on 2026-12-06 asked that it read as
  screen *awareness*, not blindness. Not in force until a second reviewer passes this ADR. Layer 1 (an invariant).
- **Decided by:** Owner (2026-12-03, 2026-12-06 direction); ADR review pending. One part stays **open** (§2.5).
- **Design:** [`module-3-presentation-policy.md`](../design/module-3-presentation-policy.md) §4.2 (window events);
  [`v3-architecture-direction.md`](../design/v3-architecture-direction.md) §5 (screen awareness in full)
- **Amends:** I8 in [`action-authority.md`](../product/action-authority.md) §0.1 and `CLAUDE.md` ("Audio never leaves
  the PC", "No hands-free listening while locked, away or paused"), once reviewed; this PR edits neither. Handoff
  decision 26 (screenshots to a cloud model) is no longer closed as *no*: it becomes the open option (b) in §2.5.
- **Marks:** [S] specified elsewhere, [P] proposed here, [U] unknown. Performance and memory figures below are
  estimates from published work, **unmeasured** on this PC; the spike in the direction doc measures them.

## 1. Why

I8 names audio only. v3 adds the screen (C9) and maybe a camera (vision §4, §8). Without a rule for them, the first
screen or camera feature would set the rule by accident. The first draft said screen text and structure instead of
pictures, which reads as *blind*: Swift should understand what's on screen, on the PC, and send only what a request
needs.

## 2. Decision

### 2.1 The rule

> **Raw pixels, audio and camera never leave the PC automatically. Swift understands them locally. Only derived
> content needed for a request goes with that request, and it's recorded on the Why page.**
> Nothing is sensed hands-free while you're not there; logs hold no content.

- **Raw sensing** is: audio samples; screen pixels, and screen content captured without a request (OCR, UI
  Automation text gathered in the background); camera frames.
- **Derived content** is what Swift works out locally: a transcript, the labels and structure of a diagram, a short
  description of an image, "a film is playing". It's content if it holds your words, titles or names, and then it
  follows the logging rule. **It goes to a model only with a request that needs it**, only as much as that request
  needs (for example about 120 words describing a diagram), and the Why page shows what was read and what was sent
  ("Read from your screen: Chrome, 1 image, described on your PC. Sent: a text description.").
- **Unchanged:** the words of a request go to the model that answers it [S: `CLAUDE.md`]; text a worker reads from an
  app for your request through the desktop tools (ADR-012) is worker-read content under I1; window rectangles, input
  time, the notification state and which apps hold the microphone (`workspace.py`, `calls.py`) carry no content.
- **What's seen counts as "what a worker read"** [S: I1]. It informs, but never chooses a recipient, web address or
  path. An address seen on screen can be used only when it's shown on the card, marked "from your screen", and
  approved.
- **"Hands-free while you're not there":** no microphone listening, screen capture or camera sampling while the
  screen is locked, you're away, or listening is paused. One gate decides it for every sense: `intake.hears` today
  (audio only); screen and camera sampling must ask the same gate.
- **A camera** is off by default and approves nothing until a design review shows a gesture is deliberate and aimed
  (vision §7, layer 3).

### 2.2 Four perception layers, cheapest first [P]

| Layer | What Swift knows | How | Cost (unmeasured) |
|---|---|---|---|
| **1. The desktop** (always on, event-driven) | Which app is in front; windows per screen and their order; fullscreen or minimised; titles (in memory only); a dialog owned by a window; an app busy or not responding; media playing; a meeting; how you're typing; which window had focus in the last 10 min (in memory only) | Windows' window events and window lists, media controls, `calls.py` (exists) | Almost nothing: no polling, a few MB |
| **2. Structure** (on demand) | The focused element, the selection, the document name, a browser tab's address and page; in VS Code the open file, its errors and the terminal | UI Automation scoped to one element; a small VS Code extension; Swift's own browser connection where it controls the browser | 10-500 ms per query |
| **3. Pixels** (on demand, only the region needed) | Text in images; what's in a diagram, chart or photo | Windows' window capture; Windows' built-in OCR (about 100 ms); a local vision model for diagrams and charts, loaded when needed and unloaded when idle | Seconds; model memory in GB |
| **4. Combining** | One "screen context" for this request | The perception owner merges 1-3 into what the request needs | Small |

Layer 1 is no content beyond titles held in memory; it's what module 3 needs (window switches, fullscreen,
sharing) and comes in step 5. Layers 2-3 are on demand only, after a spike.

### 2.3 One owner for perception [P]

Every read of the desktop, structure or pixels goes through **one module** with a narrow interface
(`context.snapshot()` for layer 1, `perceive(target)` for layers 2-4). Exclusions, the indicator and "nothing
stored" are enforced there and nowhere else. Module 3 reads the snapshot; workers ask `perceive`; nothing else
calls Windows' capture, OCR or UI Automation for perception. (The desktop tools that *act* in an app, ADR-012, keep
their own owner; their reads stay worker-read content.)

### 2.4 Privacy and resources [P]

- **No continuous capture and nothing stored.** A capture lives in memory for one request.
- **An exclusion list:** password managers, banking, private browser windows, and apps you mark. Protected video
  can't be captured anyway.
- **A "looking" indicator** on the orb whenever layer 2 or 3 reads, like a camera light.
- **Logs hold no content**: the adaptation log records app *types*, never names or titles.

### 2.5 Open: sending a screen image yourself [owner decision, not decided]

Small local models are clearly weaker than cloud models on dense diagrams and on reading numbers off charts
(published comparisons, unmeasured here). So:

- **(a) Strict:** pixels never leave the PC.
- **(b) Attached by you:** you can send an image with a gesture ("send this picture with it"). It's shown on the card
  as an attachment, like a file; never automatic, never the agent's choice, never from an excluded app.

The orchestrator recommends (b). It's a product-rule change and Francis's call; until he decides, the rule in §2.1
holds as (a). Recorded in the handoff §5 (it replaces decision 26).

## 3. Where the code enforces it, and its tests

| Part | Code | Test |
|---|---|---|
| Audio stays local | `audio/recorder.py`, `stt/transcriber.py`; offline env (`swift/__init__.py`) | `test_offline_env.py`, `test_recordings.py` (sockets cut): exist |
| No raw sense reaches the network | Raw-sensing modules (`audio/`, `stt/`, and the perception owner's capture code) import nothing that sends: no `connectors`, `executors`, HTTP or socket modules | **New** `tests/unit/test_raw_sensing_stays.py`: an import-graph scan like `test_structure_ratchet.py`; fails if a raw-sensing module (or one it imports) can reach a sender |
| One owner for perception | the perception module (name decided when built) | **New** scan: no other module imports Windows capture, OCR or UI Automation for perception |
| Derived content only with a request, recorded | `perceive(target)` returns derived content tagged with its request id; the Why page lists it | **New**, with layer 2-3 code: a perceive result without a request id is refused; each one sent appears in the request's record |
| One gate for every sense | `intake.hears` (rename to `senses` when a second sense exists), called by every sampler | **New**, with the first screen or camera code: each sampler refuses while locked, away or paused, failing with the guard removed |
| Exclusions and the indicator | the perception owner | **New**, with layer 2-3 code: an excluded app's window is never captured; the indicator is on for every layer 2-3 read |
| Logs hold no content | `logging_setup` redaction; `runlog.SUMMARY_FIELDS`; the adaptation log's allow-list (ADR-025) | existing log tests; the adaptation log's field test |

Nothing in today's code breaks the rule (checked 2026-12-05: no screen or camera capture in `src/swift`; the
`screenshot` system action saves locally through Windows). The import test is written in step 5, slice 4, with
layer 1, so it guards C9 before C9 exists.

## 4. Consequences

- C9 keeps screen images on the PC; it may send derived content with a request. Sending an image needs option (b)
  decided.
- Handoff decision 26 becomes option (b), open.
- Privacy statement ([`privacy.md`](../security/privacy.md)) gains a row per sense, and one for derived content sent
  with a request, when their code lands.

## 5. Review

Layer 1: a second reviewer who didn't write it, before it's in force; then `CLAUDE.md` and `action-authority.md`
§0.1 are updated in the same commit, with the owner's approval.
