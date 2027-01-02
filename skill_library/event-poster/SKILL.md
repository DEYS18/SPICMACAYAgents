---
name: event-poster
title: Event poster
when: The coordinator wants a poster for a concert, workshop, series or convention.
status: ready
inputs:
  - title | required | event or series name
  - date_time | required | date, start time
  - venue | required | institution and city
  - artists | required | main artist(s) with art form, and a photo of each
  - accompanists | optional | per main artist
  - partners | optional | partner or sponsor logos and the 'in association with' line
  - registration_link | optional | becomes a QR code
  - format | optional | portrait poster (default) or 9:16 for stories and reels
tools:
  - update_program
  - add_events
  - update_event
  - remove_event
  - find_artist
  - find_institution
  - set_event_artists
  - request_artist_photo
  - save_artist_photo | portal
  - generate_poster
  - propose_attach_poster | portal
---
# Event poster
 ## House rules
 - SPIC MACAY identity: logo, the red and yellow palette, the full name of the Society where the layout has a top band.
 - Several artists: portraits cropped as busts with the heads at the same level and the same size. A poor or hazy photo is replaced, not stretched.
 - An overall poster or reel for several artists never shows the order of performance. The time of each performance goes only on that artist's own poster.
 - Accompanists sit under their main artist on their own line or two, smaller than the main name.
 - Dates are written in full with the weekday ("Sunday, 17 January 2027"), times with AM or PM.
 - Free entry, registration and the QR code are stated only when the coordinator said so.
 - Website is www.spicmacay.org and email info@spicmacay.com unless the chapter gave its own contact.
 ## Steps
 1. Take what the draft already holds. Ask only for what is missing.
 2. A main artist's photo is needed: the one on their profile, or an upload.
 3. Make the poster, show it, and change it on request.
 4. For a filed program, offer to attach it to the program.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside the text itself.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
