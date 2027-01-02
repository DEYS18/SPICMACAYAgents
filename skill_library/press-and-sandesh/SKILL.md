---
name: press-and-sandesh
title: Press release and Sandesh article
when: The coordinator wants a press release, a news note, or an article for Sandesh, the SPIC MACAY magazine.
status: ready
inputs:
  - event | required | what happened or will happen, where and when
  - people | required | artists, chief guests and hosts with designations
  - quotes | optional | real quotes with the speaker named
  - length | optional | 250 words for press, 500 for Sandesh
tools:
  - get_program
  - ask_spicmacay_guide
---
# Press release and Sandesh article
 - Press release: headline, dateline (city, date), the news in the first paragraph, then detail, a quote, and a standard "About SPIC MACAY" paragraph with a contact.
 - Sandesh article: warmer and first-hand, what the students experienced, the artist's interaction, a closing thought. British spelling.
 - Designations and spellings of dignitaries are confirmed from a source before use.
 - No quote is written for anyone. If none was given, leave a marked gap.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside the text itself.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
