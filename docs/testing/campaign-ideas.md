# Ideas from test campaigns

- 2026-11-28 12:42, check 252 (campaign-1): In addition to opening Gmail's compose window, a separate, more integrated email composition experience within Swift's UI: Swift displays its own compose window to draft, review, edit and send emails without leaving Swift. Maybe clicking edit focuses Swift's compose window to edit the email (taking keyboard focus is okay if it is intentional), amongst other features a Swift compose window should have to support users.
- 2026-11-28 12:42, check 252 (campaign-1): Swift doesn't actually send the email. Once it has prepared it, it should ask whether to send it as is, make edits, or cancel; sending only after the owner explicitly approves. It would feel more integrated and conversational than handing the user off to Gmail.
- 2026-11-28 12:44, check 252 (campaign-1): Background talk shouldn't be picked up by Swift: after the email request, a follow-up at 12:41 heard "Yeah, I'm gonna see you. Where are you?" (it was cancelled).
- 2026-12-03 07:45, check 310 (campaign-1): Idea (unrelated to this check): phone entrance to Swift, including remote approvals (like Claude's Remote Control).

      Use case: I'm away from the laptop and both devices are online; I want to send requests to Swift from my phone and approve its cards there.

      Shape discussed (2026-12-03):
      - Connection: a private network app such as Tailscale, so Swift is reachable only from my own devices and no port is open to the internet. Pair the phone with a code; a lost phone can be revoked.
      - Requests from the phone count as typed words, so on their own they never approve anything.
      - Approvals: a passkey on the phone, created at pairing. Each approval is signed after Face ID, fingerprint or PIN, and bound to the action's digest (the gateway's existing exact-and-once binding), so it covers exactly what the card showed.
      - Open questions for an ADR:
        - Which levels the phone can approve. Suggestion: allow sends; keep paying and permanent deletes at the laptop at first.
        - Redefining "present" (invariant I4) as "phone unlocked and biometric passed on this card". This is a layer-1 change and needs a second reviewer.
      - The unattended laptop: while I'm away the PC stays locked, and Swift does only background work (email, calendar, files, Office automation without the window). Work that needs the screen waits for me.
      - Option: a "privacy curtain" (cover the screen or turn the display off) so Swift can do screen work while I'm away. It blocks glances, not intruders, because the PC underneath is unlocked; Swift must say that plainly. Heavier option for later: an invisible desktop or sandboxed session.
      - Smallest first step if wanted: the phone as a remote keyboard only. It sends requests and sees status, everything waits for the laptop, and nothing comes back but "queued / waiting / done".

      Where it fits: it's on the out list (phone companion, decision 21). In v3 the phone is another surface, and module 3 decides "you're away, show it on the phone". Natural time: v3 step 7, or sooner if my use shows I often want Swift away from the desk. Estimated size: 1-2 weeks plus the ADR.
- 2026-12-03 16:05, check 201 (campaign-1): Bug seen (not about this check): "there this weird thing happening in swift lately, its saying the like x waiting - x need your okay when there are no task happening. Its happening right now too"
- 2026-12-03 16:38, check 1 (campaign-1): "I keep seeing this suggestion button that says \"put it in word\" - next step. what is that. Its weird because that doesn't make sense naturally as a suggestion if i ask what time is it and it does it for a lot of requests - this is just a note"
- 2026-12-03 17:02, check 100 (campaign-1): "sometimes when press hotkey for type, the typing bar doesn't shows, i need to repress it"
- 2026-12-03 22:57, check 37 (campaign-1): "i said just send it and it opened the approval card, idk if that makes sense - i feel like if that is a feature then I should be able to so the composed email with an approve button on swift"
- 2026-12-03 23:29, check 484 (campaign-1): "for some reason when i leftclickswift in the tray nothin happens, it just freezes sometimes"
- 2026-12-04 03:01, check 487 (campaign-2): "I dont see a function to directly edit the draft. Like it gave me a draft and I want to edit it."
- 2026-12-04 03:01, check 487 (campaign-2): "Or I ask swift to set up an compose/email to test me and it brings up that same interface and I write the email myself (write mode)"
- 2026-12-04 03:27, check 490 (campaign-2): "sometimes i click the orb or use the type hotkey and the type does not show, i have to try again."
