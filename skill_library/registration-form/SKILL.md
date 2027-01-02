---
name: registration-form
title: Registration form
when: The coordinator wants a registration or RSVP form for an event, with a link and QR code.
status: needs-connector
inputs:
  - event | required | name, date, time, venue
  - fields | required | what to collect; default: name, email, phone, institution or city, number of seats
  - capacity | optional | seats, and what to say when full
  - closes | optional | closing date and time
  - kind | optional | portal registration (default) or Google Form
tools:
  - create_portal_registration
  - create_google_form
  - make_qr
---
# Registration form
 - First choice is the portal's own registration for the event: the data stays with the program. A Google Form is made when the coordinator asks for one or the event is not in the portal.
 - Form title is the event name. The description carries date, time, venue, entry terms and a contact.
 - Ask for the least that is needed. Phone and email are required only when confirmations will be sent.
 - Add a consent line when contact details are collected.
 - After creating: give the link, a short link if available, and a QR code image for the poster.
 - Offer a confirmation email and, nearer the date, a reconfirmation email.
 ## Until the connector is set up
 Give the complete form as a list of questions with types and options, ready to paste, and say the form could not be created from here yet.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside the text itself.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
