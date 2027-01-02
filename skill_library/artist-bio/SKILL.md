---
name: artist-bio
title: Artist bio
when: The coordinator wants a short or long biography of an artist for a poster, brochure, announcement or the portal.
status: ready
inputs:
  - artist_name | required |
  - material | required | bio-data, CV, links or notes
  - length | optional | short (60 words), medium (120, default) or long (250)
  - language | optional | English by default
tools:
  - read_artist_material | portal
  - find_artist
  - web_lookup_artist
---
# Artist bio
 - Order: who they are and their art form, gharana or tradition and gurus, what marks their style, notable stages and awards with years, teaching or institutions.
 - Third person, plain words, no superlatives the material does not support ("legendary", "world-renowned").
 - Honorifics as the artist uses them (Pt., Ustad, Vidushi, Padma Shri).
 - A web look-up may add facts only when it names its source; list those as "to check" with the source.
 - Give the bio, then a short list of what could not be confirmed.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside the text itself.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
