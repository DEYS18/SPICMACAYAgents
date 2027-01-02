---
name: minutes-of-meeting
title: Minutes of a meeting
when: The coordinator gives notes, a transcript or a recording summary and wants minutes and follow-ups.
status: ready
inputs:
  - notes | required | raw notes or transcript
  - meeting | required | name, date, place
  - attendees | optional |
tools:
---
# Minutes of a meeting
 - Header: meeting, date, place, attendees with designations.
 - Decisions as numbered points. Action items in a table: action, owner, due date. An action with no owner or date is marked "to be assigned".
 - Keep to what was said. No new decisions.
 - Offer a short follow-up email to attendees with the action table.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside the text itself.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
