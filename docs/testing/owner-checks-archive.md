# Owner checks: the archive

Checks that passed in a test campaign, or were retired as obsolete, moved here from
[`owner-checks.md`](owner-checks.md) by `spikes/owner_checks/campaign.py`. Every result, its time window and the
owner's notes are in `owner-checks-ledger.yaml`. A retired check doesn't come back when its code changes; new
behaviour gets a new check.

### Gmail filled in without your click (2026-11-13)

About 3 minutes. From your run of 2026-11-13, 10:43 and 10:44: nothing was written unless the cursor was already in
the email's body. Nothing is sent: close each email.

<a id="check-252"></a>**Check 252. Gmail is filled in wherever your cursor is**
1. Click in another app (Notepad or Word), so it's in front. Say "Hey Swift, email Test Me that the Gmail test
   worked". Don't touch the mouse or keyboard until Swift says it's ready.
2. You should see: Gmail's compose window comes to the front with To, the subject and the body all filled in, without
   a click from you. The pointer may jump into the body for a moment and come back. Close it without sending.
3. Do it again with your browser in front, on a tab that isn't Gmail.
4. If it stops, it says why on the card ("couldn't put the cursor in Gmail's body", or "opened behind another
   window: click it"). Tell us which.

The report checks: every fill-in finished, and which step put the cursor in each field (the cause of the old failure).

### Sign-ins that never stop Swift by surprise

About 10 minutes. Swift checks its Google and Claude sign-ins about 20 seconds after it starts, once a day, and when a
request is refused, and offers one card per sign-in. Approving opens the provider's own page; **you** sign in there.

<a id="check-120"></a>**Check 120**
1. Right-click the tray icon → **Restart Swift**. Wait 30 seconds and do nothing.

You should see: if both sign-ins work, **no card**. Otherwise one "Sign in again" item with a card for each that needs you.

The report checks: sign-ins checked.

### Conversations, corrections and stepping away

<a id="check-1"></a>**Check 1**
1. Say "Hey Swift, what time is it".

You should see: an answer, then a ring draining round the orb and a pill "Reply without “Hey Swift” · 8 s" beside it.

The report checks: a wake request; how many wake phrases the model was unsure of but still took (`unsure_wake`).

<a id="check-16b"></a>**Check 16b**
1. Press **the typing hotkey**. Type "what time is it" and press Enter.
2. Within a few seconds press the typing hotkey again. Type "and the date?" and press Enter.
3. Hold the hotkey, say "set up a meeting with Test Me on Sunday at ten", and let go.
4. On its approval card, click **Change**, type "approve", and press Enter.
5. Type "reject" and press Enter.

You should see: a text box with a blue edge where the cards appear, the cursor in it (Esc closes it and keeps what you typed).
The second time it says "Follows “…”". The time, then the date **on the same card**, with a keyboard icon by your words.
With the meeting card open, the box has an amber line "**Typing can't approve.** Click Approve, or say "approve"."
The card stays after "approve"; "reject" rejects it.

The report checks: a typed request; a typed follow-up in the same conversation; typing didn't approve.

<a id="check-4"></a>**Check 4**
1. Say "Hey Swift, set up a meeting with Test Me on Thursday at three".

You should see: **no** "I have a workflow for that"; it goes straight to an approval card for Thursday 15:00.
While it works the card says "Working on it" or "Thinking", never "Claude Code is…". Leave the card on screen for check 5.

The report checks: the calendar workflow ran directly.

<a id="check-12"></a>**Check 12**
1. Lock the screen (Win + L) and wait 10 seconds.
2. Unlock, and at once point at Swift's tray icon without clicking.

You should see: while locked, Windows' microphone indicator goes off. After unlocking, the tray icon's tooltip says
it is listening for "Hey Swift" within a few seconds.

The report checks: away while locked, then back; the microphone paused, then reopened.

<a id="check-13"></a>**Check 13**
1. Right after unlocking, without the hotkey, say "Hey Swift, what time is it".

You should see: an answer within about a second, with no long first-time wait.

The report checks: listening again within 2 seconds of unlocking; the first request after unlocking transcribed in under 3 seconds.

### Hearing you

About 10 minutes. Speak at your **normal** volume from where you usually sit. For checks 45 and 46, have a TV, video
or music playing at a normal level.

<a id="check-44"></a>**Check 44**
1. Hold the hotkey, say "what time is it", and let go.

You should see: the chime and "Listening" as soon as the key goes down.

### The Capsule redesign (ADR-017)

About 20 minutes. Compare with the design frames in `docs/design/swift-overlay/design_handoff_swift_overlay/`
(open `Swift Overlay Redesign.dc.html`). Every element should do what it says.

<a id="check-71"></a>**Check 71**
1. Say "Hey Swift, set a timer for 10 seconds", and wait.
2. Click **Done**.

You should see: one chime and a solid card with a blue ring: a timer icon, "Timer", "Your timer is up.", **Done**. It
does **not** fade: it waits for Done.

The report checks: a timer came due.

### Talking it through: Swift asks, you answer (ADR-016 Phase C)

About 10 minutes, with "Hey Swift" on. Swift asks for what's missing instead of guessing, listens for your answer for
25 seconds (only after it asked), carries a short conversation on ("make it twenty"), and waits a little longer when you
stop mid-sentence. Nothing here sends anything.

<a id="check-100"></a>**Check 100**
1. Say "Hey Swift, set a timer".
2. When it asks "For how long?", say just "ten minutes" (no "Hey Swift").

You should see: the question shows and is said, then "Waiting for your answer" with a countdown. The timer is set for
10 minutes. (A bare "ten" also works, and the reply says "10 minutes".)

The report checks: a question asked for what was missing.

### Other requests behind the card, cards that wait their turn (ADR-015, ADR-018)

Other requests are labelled edges behind the card, a long answer opens in place on its card (Show all / Show less),
and you can drag the card anywhere, with its edges. A card only counts down while it's on screen and you're there.

<a id="check-19"></a>**Check 19**
1. Say "Hey Swift, what's the capital of Peru".
2. While the answer shows, drag the card by its top to the middle of the screen and let go.
3. Start a research request ("Hey Swift, research the history of tea"), then say "Hey Swift, what time is it" so the
   research is an edge. Drag the card again.
4. Tray icon → **Position**, and click a corner to put Swift back.

You should see: the card **stays where you dropped it**, its edges with it, and doesn't fade at once.
The next card appears there too. Choosing a corner puts it back.

<a id="check-17"></a>**Check 17**
1. Hold the hotkey, say "research the history of tea and summarise it in detail", and let go.
2. While it works, say "Hey Swift, what time is it".

You should see: the time on the main card. The research is **an edge behind the card** (its title, what it's doing,
the time so far), and no window opens elsewhere. **No edge is left behind for "what time is it"** once its answer shows.

The report checks: two requests running at the same time.

### Your calendar: look, change, cancel, Meet links, undo

About 10 minutes, on your real Google Calendar: every change waits for a card.
**Before check 29**, add one event yourself in Google Calendar: "Swift check", tomorrow 11:00–11:30.

<a id="check-29"></a>**Check 29**
1. Say "Hey Swift, what's on my calendar tomorrow?".

You should see: **no approval card**. A table "Your calendar: <tomorrow>" with "Swift check" at 11:00, and a one-sentence answer.

The report checks: the calendar workflow ran on a question.

<a id="check-34"></a>**Check 34**
1. Right after check 33, say "Hey Swift, undo that".
2. Click **Approve**.

You should see: a card "Undo: remove from your calendar: …" for the Thursday meeting. Afterwards it's gone from Google
Calendar, and Test Me gets a cancellation.

The report checks: an undo, approved.

<a id="check-36"></a>**Check 36**
1. Hold the hotkey, say "cancel Swift check", and let go. Click **Reject**.
2. Do it again, and this time click **Approve**.

You should see: within about 15 seconds, a card "Remove from your calendar: Swift check". After Reject it's still there;
after Approve it's gone. (A plain "cancel" while something is working still stops that.)

The report checks: a rejected and an approved removal.

### The October 2026 audit's fixes

About 15 minutes. Nothing here sends anything to anyone without a card.

<a id="check-61"></a>**Check 61**
1. Say "Hey Swift, set a timer for 10 seconds" and **at once** press Win + L.
2. Wait 20 seconds, then unlock.
3. Start saying "Hey Swift, turn the volume up" and press Win + L **while you're still saying it**. Unlock.

You should see: the timer card waiting for you ("while you were away"). The volume did **not** change.

The report checks: the volume didn't change while locked.

### Motion and toggles feel natural (claude/zen-tharp-d37ea0, 2026-11-26)

About 4 minutes, on the real PC. Motion feel can only be judged here; the numbers came from the dev harness.

<a id="check-484"></a>**Check 484. After Clear kept answers, a cleared request is never named, and the card names a file it couldn't read (REV-KEPT-1, REV-KEPT-2)**
1. Ask "Hey Swift, research the history of tea" and let it finish. Ask "Hey Swift, what time is it?" so the tea card
   leaves the screen.
2. Open the tray pane, click **Clear kept answers**, and click **Approve** on its card.
3. Say "Hey Swift, stop the tea one."
4. Quit Swift. In Notepad, save a file holding just `x` as `%LOCALAPPDATA%\Swift\answers.json` (replace it if it's
   there). Start Swift: it sets that file aside as `answers.json.bad`. Ask one research question, then **Clear kept
   answers** again. Read the card, then click **Approve**. Look in the folder.

You should see: step 3, nothing says the tea request finished or names it (Swift takes the words as a request of their
own); step 4, the card says "It also deletes a file of earlier answers that couldn't be read", and after Approve
`answers.json.bad` is gone.

### Email from Swift's own send card (claude/send-card-default-e406b7, 2026-12-04)

About 6 minutes. Each email goes to **Test Me** (your own address in your contacts), and you send at most two. Check
first that Swift is signed in to Google (it finds your contacts); if not, sign in yourself:
`uv run --group spikes python -m swift.connectors.gmail signin`.

<a id="check-486"></a>**Check 486. "Email …" shows the send card, and Send sends it**
1. Say "Hey Swift, email Test Me that the meeting is off".
2. Read the card, then click **Send**.

You should see: no browser and no Gmail compose window open. The card says "Needs your OK" and shows **To** (Test
Me and the address), **Subject** and the whole email, with the greeting and your name. It offers **Reject**,
**Change**, **Open in Gmail** and **Send**. After **Send**, the email arrives in Test Me's inbox (check Gmail's Sent
folder).

<a id="check-488"></a>**Check 488. A change makes a new card; typing never sends**
1. Say "Hey Swift, email Test Me that lunch is at one".
2. On the card, click **Change**, type "change the subject to Lunch moved" and press Enter.
3. On the new card, type "approve" in the text box and press Enter.
4. Click **Reject**.

You should see: after step 2, a new card with the subject "Lunch moved" and the same email. After step 3, the card
stays and says typing doesn't approve; nothing is sent. After step 4, nothing is sent.
