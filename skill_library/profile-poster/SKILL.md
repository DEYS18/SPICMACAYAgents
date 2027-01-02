---
name: profile-poster
title: Artist profile poster
when: The coordinator wants a profile poster of an artist or art form in the SPIC MACAY profile-poster format.
status: ready
inputs:
  - artist_name | required | as it should be printed
  - art_form | required | e.g. Manipuri, Kabir Gayan, Dhrupad
  - material | required | bio-data, CV, article or notes to write from
  - photos | required | one to three photos
  - language | optional | English only for now: the poster fonts have no Indian scripts
tools:
  - read_artist_material | portal
  - make_profile_poster
  - request_profile_photos
  - find_artist
  - propose_save_artist_files | portal
---
# Artist profile poster
 ## Format (fixed)
 - Portrait, 12 x 18 inches. Yellow panel and yellow outer area, red rounded frame, dark text.
 - Top band: "SOCIETY FOR THE PROMOTION OF INDIAN CLASSICAL MUSIC AND CULTURE AMONGST YOUTH".
 - Bottom band: "HAVE EVERY CHILD EXPERIENCE THE INSPIRATION AND MYSTICISM EMBODIED IN INDIAN AND WORLD HERITAGE".
 - Logo, then the artist's name, then a rounded strip of photos with the heads level.
 - Two sections with red headings: the artist, then the art form.
 - Footer rule with www.spicmacay.org and info@spicmacay.com.
 ## Writing
 - Each section is short points, not sentences or a list, each on one fact, separated by " ● ", with "&" for "and": lineage and gurus, training, style, notable performances, awards with years, teaching and institutions.
 - The artist's section uses only facts from the material. An award, year or guru's name that the material does not state is left out.
 - Spell names as the artist's own material spells them. A relation that explains a name (a brother in a duo) is mentioned.
 - The art-form section describes the form itself: origin, region, music, costume or instruments, what a performance is like. Use the material first. When it says little, write well-established general knowledge of the form and put each such point in to_check.
 - The two texts are printed exactly as written. Nothing about the material, what is missing, or who should check it may appear in them: doubts go in to_check only.
 - Text must fit above the footer rule: cut a point before shrinking the type.
 ## Photos
 - Choose the sharpest. Replace a hazy one. Never name a person from a face.
 ## Steps
1. Get the bio-data (an upload or pasted text) and one to three photos. Ask for what is missing.
2. Write both texts yourself. Aim for 550 to 900 characters in each.
3. Call make_profile_poster with to_check. If it says a text is too long, too short or not fit to print, correct that and call it again.
4. Show the poster, list what needs checking, and change it on request by calling the tool again with the full texts.
5. When the poster is approved and propose_save_artist_files is available, offer once to keep the poster, the bio-data and the photos with the artist (find_artist gives the artist_id), and say where they can be seen later.
- If make_profile_poster is not available here, write both sections in full in the format above, each followed by nothing else, then list the points to check under "To check", and say that the poster file cannot be made here yet.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside text that will be printed.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
