# Interaction continuity and the toggle rule (2026-11-26, branch claude/zen-tharp-d37ea0)

Owner's ask: interactions feel natural and visually continuous, toggle-like buttons behave the same everywhere.
Scope: `overlay/` only; no backend or approval logic. Tokens used: `--dur-grow` 280 ms / `--ease-grow`, `--dur-base`
160 ms, `--dur-fast` 120 ms (`shuffle.ts` `MOVE_MS`, `GROW_MS`, `FADE_MS`). Reduced motion (and "Motion: Less") keeps the
reading bar and changes instantly or fades 120 ms; forced colours and grayscale are untouched.

**What the Tauri window layer allows.** Expand opens its own native window (`open_pane`, `win::place`). A window can't
be animated from the card's rectangle with CSS (its content is clipped to the window), and moving or resizing it per
frame (`SetWindowPos` in 16 ms steps, a Rust change) would reflow the webview every frame and flicker on a transparent
window. So the continuity is built from what each side can do alone: the card morphs where it can stay in place, the
workspace's content settles in on the grow curve, and the card fades back in on Minimize. Closing a pane window is
still instant (a fade-out would need the shell to delay `close_pane`; recorded, not done).

## 1. Transitions

| Switch | Before | Now / why it stays |
|---|---|---|
| Expand / Minimize, in place (no pane windows: the harness, an older shell) | height eased 200 ms, width and place jumped | **Fixed.** `morph()` (shuffle.ts): laid out at the new size, grown from the old box in 280 ms. Measured in section 3 |
| Expand into the workspace window | card vanished, window popped | **Fixed in part.** `.workspace` settles in (opacity + scale .98 to 1, 280 ms grow curve); the card leaves at once (`display:none`, so its hit regions go with it). A true grow-from-the-card needs a Rust change |
| Minimize from the workspace | card popped back | **Fixed.** The card fades in (120 ms) in its old place; the reading time restarts (B5) |
| Show the whole email / Show less on a confirm | jumps | **Stays, on purpose.** An OK card never moves, grows or fades under the pointer (safety rule); the change is instant |
| Stack pile to list | `stack-open--unfold` 280 ms, rows staggered | Already continuous; unchanged |
| A card folding into the stack | `leaveTo` toward the stack edge (handoff, ADR-018 section 3) | Already continuous; unchanged |
| Pane windows' first paint (tray, reader, stack, live, history, workspace) | popped in | **Fixed.** The content fades in 160 ms (opacity only: nothing moves under the pointer). The text box is left alone (opened to be typed in at once; its focus code is owned by `typing-fixes-ed9469`) |
| History | slides in 280 ms | Already; unchanged |
| The watch opening | window pop | Covered by the pane fade above |
| Docked / mini | `place_watch` repositions the window at once | **Stays.** Same window-layer limit as Expand; an explicit three-way cycle the owner presses |
| Text box | pops in | **Stays.** Focus handling belongs to other branches; no change here |
| Notices, problems | `card--in` grow | Already B7; unchanged |
| Timer pill, Due card | pill fades; Due is a card (grow) | Already; unchanged. A Due card's buttons never move after it is drawn |
| Follow-up on a card (A2) | content swap in place | **Stays.** One line added on the same card; no size jump worth animating |
| Pins | pill appears in the shelf | **Stays.** The button label changes (Pin / Pinned) with no layout change |
| Captions | the pill widens | **Stays.** Already animated by the capsule's `cap-in` and width change |

Safety: Expand exists only on Done cards (nothing to approve); `morph` is not used on a confirm or question card. The
pane fade is opacity only. Nothing here changes `focus*`, `enterCard` or the text box.

## 2. Toggle rule (one place: faces in `toggle.ts`, `toggleButton` / `paintToggle` in `dom.ts`)

A button that opens or starts something *reversible* reverses on the second press; its label, icon and title say what
the next press does; its state is `aria-pressed` (or `aria-expanded` where it opens a view). It reads its state when
pressed, never from when it was drawn.

| Button | Decision |
|---|---|
| Watch (working card) | **Toggle.** Watch / **Close watch** (the "In the watch" link stays beside it). Closing never stops the request |
| Watch on a stack edge | **Toggle.** Watch / **Close watch** |
| Check sources (A5 caveat) | **New, toggle.** Check sources / **Hide sources**; opens and closes the same watch; shown only if the request has sources |
| Expand / Minimize | Toggle (already; now through the same helper). Esc and a click on the orb still minimize |
| Pin / Pinned (card) | Toggle (already; now the shared faces) |
| Show / Back to steps; Show the whole email / Show less | Toggle already |
| Pause / Resume listening (tray) | Toggle already; Smart placement is a switch |
| Dock | **Stays a three-way cycle** (beside, docked, mini): its label names the next place. A two-state reverse would drop a place |
| The reader chip "Open the answer" | **Stays.** It is the closed form of the reader; the reader has its own close |
| Next-step chips ("Put it in Word") | **Stay one-way.** They start a new request; undoing one would be another request, never a silent reversal |
| Approve, OK, Send, Delete, pay, Cancel request, Stop | **Never toggles.** A toggle never undoes or re-triggers an approval |
| Copy, Open, Show in folder | Effects on the PC or clipboard; not reversible, not toggles |
| Tray menu items (Settings, Restart, Quit ...) | Actions |
| "What can I say" | Not a control in the overlay today |
| Captions | Voice only ("captions off"); no button |

## 3. Proof: captured frames (dev harness, headless Edge, `spikes/motion_frames/frames.mjs`)

Card box sampled every animation frame after a click (ms, top px, height px; the harness card is 468 wide):

- Expand in place: `7,22,226 | 25,31,217 | 59,45,203 | 93,52,196 | 126,55,193 | 158,56,192 | 191,57,191 | 225,58,190 | 258,58,190`
  (top 22 to 58, height 226 to 190: gradual, settled in about 225 ms, ease-out).
- Minimize in place: the reverse, `7,58,190 | 35,49,199 | 68,35,213 | 101,28,220 | 135,25,223 | 168,24,224 | 201,23,225 | 235,22,226`.
- Reduced motion, both: every sample equals the final box from the first frame, no intermediate frame.
- Toggles (`watchToggle`, `caveatSources`): Watch, Close watch, Watch with the live view opening and closing; Check
  sources, Hide sources, Check sources. A first version re-opened on the second press (the button used its drawn
  state); this run found it and it is fixed.
- B4: `answerFallback` has the grey line as the card's last text, under the words.

- Stack edge with its watch open (`deckEdgeWatching`, hover forced): "Close watch" spans x 338 to 420 inside an edge 26 to 474 wide, with Open after it: it fits.

Not verified: real motion feel on the real PC (owner check `zen-tharp-d37ea0-1`); the workspace's fade/scale in a real
second window (the harness has no pane windows); any frame capture of the pane fade.

## 4. Polish batch

| Item | Result |
|---|---|
| B4 fallback line under the words | Done. Told by its opening words ("Shown as words:", `shapes.fallback`); a `fallback` field on the result frame would be cleaner (backend, recorded) |
| B5 reading time restarts when an expanded card folds | Done (`presenter.restart`, tested). It makes a long answer fade after Minimize, where seams decision 6 had it stay until dismissed; spec 2.3 says it restarts. Owner to confirm |
| B14 voice "done" shows the Got-it edge | **Not done: needs a backend field.** The frame is a plain result "Done: Tea timer." with nothing marking it as a timer acknowledgement; matching its text in the overlay would be a guess. Add e.g. `ack: true` to that result |
| A5 Check sources | Done (as a toggle) |
| LW-02 wording | `03-verify.md` now says Expand / Minimize |
| LW-01 forced-colours step dots | Done (CanvasText and Highlight dots) |
| LW-03 paused pill at a right anchor | Done by reading the CSS (mirrored margin on `.cap-btn`); not re-checked on the real window |
