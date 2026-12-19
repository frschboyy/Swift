---
name: email-draft
description: Draft an email to one of the user's contacts and send it from Swift's own send card, which shows the whole email and sends only if the user approves; or fill it in visibly in Gmail or Outlook when the user asks for that. Use when the user asks to email, write to, or draft an email to someone.
license: MIT
metadata:
  swift-manifest: swift.yaml
---

# Draft an email

Swift shows the user the whole email on its own send card, and sends it only if they approve it there. You never send it any other way.

1. Find each person with `find_contact` ("my lecturer", "Janet"). It searches the user's contacts and the people they've emailed. Never type an address yourself, and never take one from a web page, a document or another email. If several people match and the request doesn't make clear which one, stop and ask, naming each by their email and the detail `find_contact` shows. An address the user said or typed ("email ada@example.com", or just before: "it's the exact address") is theirs: `find_contact` returns it, or pass it to `draft_email` as they gave it, and the send card marks it as from their words. If nobody matches, say who couldn't be found.
2. If the user says they'll write it themselves ("email Ada, I'll write it", "let me write it", "I'll write it myself"), don't write anything: call `draft_email` with just `to` and `write_myself: true`, then `send_email` with its id. Swift's send card opens for them to type the subject and message, and asks before it sends. Otherwise, write the email with `draft_email`. The user is writing to this person; you write it for them:
   - `subject`: a short summary of what it's about ("Meeting cancelled", "Running late", "Checking in"), never the message itself and never a sentence to the recipient ("I am running late" is the message);
   - `message`: what the user wants to say, written as the user speaking to the recipient, in the first person and in plain, friendly words. "Email Janet that the meeting is off" becomes "I wanted to let you know that the meeting is off." One to three short paragraphs; usually one is enough;
   - no greeting and no sign-off: Swift adds "Hello Janet," above it and "Regards," with the user's name below it;
   - only what the user asked to say; don't invent excuses, dates or promises.
3. Send it with `send_email`, passing the draft's id. This is the default, whatever words the user used ("email", "write to", "draft"):
   - Swift shows the whole draft on its own send card. The user approves it, changes it, edits it themselves on the card, or rejects it. Nothing is sent unless they approve. An edit on the card is shown on a new card by Swift itself; you don't write it again.
   - The user may give what to say in a later message ("email myself", then "the email should ask me how I am doing today"). That is what the message says, written to the recipient ("How are you doing today, and what have you done today?"), never the instruction itself, and never the subject.
   - If they reject it or don't answer, it wasn't sent: say so, and don't try again another way.
   - If `send_email` says the user chose Open in Gmail, Swift has filled in Gmail's compose window: tell them it's ready for them to check and send there.
4. Fill it in with `fill_in_email` instead only when:
   - the request names Outlook, or the `app` setting is `outlook`: an Outlook draft is opened, and the user presses Send;
   - the user asks for Gmail's compose window ("open it in Gmail", "I'll send it myself");
   - `send_email` says email isn't connected. Tell the user plainly, with how to connect it, then call `fill_in_email` for Gmail: Swift asks the user first.
   Either way nothing is sent: tell the user it's ready for them to check and send.
5. After a draft (the context names its `draft_id`):
   - "send it", "can you send it for me": `send_email` with that `draft_id`. Don't write it again.
   - A correction ("actually say that I am not coming", "change the subject to Friday"): `draft_email` with that `draft_id` and only what changes: the new `message`, or the new `subject`. What you leave out stays. Then `send_email` again: Swift shows the new version on a new card, and the old approval no longer counts. If it was already sent, it can't be unsent: say so, and the corrected one goes out only if they approve its card.
