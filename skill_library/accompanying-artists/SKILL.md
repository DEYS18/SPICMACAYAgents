---
name: accompanying-artists
title: Accompanying artists
when: A poster, message or list names artists and the coordinator needs to know who accompanies whom, or wants accompanists added to a program.
status: ready
inputs:
  - source | required | poster image, or the names as typed
  - main_artists | optional | if already in the draft
tools:
  - find_artist
  - select_artist
  - add_artist
  - set_event_artists
  - web_lookup_artist
---
# Accompanying artists
 ## Reading them from a poster or a list
 - A main artist is the name set largest or first in a block, usually with the art form (Sitar, Kathak, Hindustani Vocal).
 - Accompanists follow the main artist they belong to: after "accompanied by", "with", "on tabla", or as smaller names under the main name, usually with an instrument (Tabla, Harmonium, Pakhawaj, Sarangi, Mridangam, Violin, Tanpura).
 - Attach each accompanist to the nearest main artist above or before it in the same block. A name between two blocks, or one with no instrument, is ambiguous: ask, never guess.
 - Honorifics (Pt., Ustad, Vidushi, Dr., Shri, Smt., "ji") are not part of the name when searching.
 - One program can have several main artists, each with their own accompanists. Keep them per main artist, and per event when dates differ.
 ## Recording them
 - Search the directory for every name with role "accompanying". Show close matches as choices.
 - A name not in the directory: offer a web look-up, then add them as a new artist. Ask their city and state; never reuse another artist's.
 - Each accompanist has a bank account of their own.
 - On posters, accompanists are listed on their own line or lines under the main artist, never mixed into the main name.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside the text itself.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
