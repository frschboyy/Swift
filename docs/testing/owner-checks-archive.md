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
