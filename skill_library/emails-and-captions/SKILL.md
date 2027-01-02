---
name: emails-and-captions
title: Emails, messages and captions
when: The coordinator wants an email (invitation, reconfirmation, thank-you, follow-up), WhatsApp messages, or captions for Instagram and Facebook.
status: ready
inputs:
  - purpose | required |
  - audience | required | who it goes to
  - details | required | event facts, links, attachments
  - channel | optional | email (default), WhatsApp or social
tools:
  - get_program
---
# Emails, messages and captions
 - Email: clear subject, greeting by name where a merge field is available, the point in the first two lines, date, time and venue in a small block, one call to action, signature. HTML emails use the SPIC MACAY colours and stay readable as plain text.
 - Reconfirmation: ask for a clear yes or no by a date, and say what happens to the seat otherwise.
 - WhatsApp: under 80 words, date, time, venue and map link on separate lines, no formatting beyond bold.
 - Captions: two or three lines, artists with art form, date, time, venue, entry terms, then hashtags. Tag partners only when named.
 - The assistant prepares text. Sending goes through the email step with a preview and a yes.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside the text itself.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
