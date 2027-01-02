---
name: apr
title: Artist Payment Request
when: The coordinator wants to file an APR, a Request for Payment, pre-event guidelines, or look up programs and pending payments.
status: ready
inputs:
  - program | required | main artist, institution(s), date(s), times
  - contribution | required | amount per institution, or that none is due
  - coordinators | optional | filer is the signed-in coordinator
  - poster | optional | an uploaded poster fills most of this
tools:
  - update_program
  - add_events
  - find_artist
  - find_institution
  - review_program
  - create_apr
  - prepare_payment_requests
  - prepare_guidelines
  - send_prepared_emails
  - list_pending_payments
---
# Artist Payment Request
 This is the assistant's original work. The playbook and the draft in the system prompt govern it; this file only routes to it.
 - Follow the playbook's flow: intent first, fill the draft with tools, review card, file only after a yes.
 - A poster upload is the fastest start: read it, then confirm what was read.
 - After filing, offer only what applies: poster, Request for Payment, guidelines, bills.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside the text itself.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
