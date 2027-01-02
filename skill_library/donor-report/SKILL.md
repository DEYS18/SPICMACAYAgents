---
name: donor-report
title: Donor and CSR report
when: The coordinator wants a report for a donor, CSR partner or sponsor on the programs their support made possible.
status: ready
inputs:
  - donor | required | name of the donor or project
  - period | required | dates or financial year
  - chapters | required | which chapters or regions
  - photos | optional |
  - format | optional | document (default) or slides
tools:
  - list_programs
  - get_program
  - ask_spicmacay_guide
---
# Donor and CSR report
 ## Structure
 1. Cover: donor, project, period.
 2. Summary in numbers: programs, institutions, students reached, artists, cities.
 3. About SPIC MACAY, in four or five lines.
 4. What was done: by month or by chapter, with a table of date, institution, artist, art form, audience.
 5. Highlights and a few voices, only real quotes with the speaker named.
 6. Photos with captions.
 7. Thanks, and what continued support would make possible.
 ## Rules
 - Every number comes from the portal's program records or a sheet the coordinator gave. Totals are added by a tool, not in the head, and must match the table.
 - A program with no audience figure is listed as "not recorded", not estimated.
 - Say which programs were funded by this donor and how that was decided.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside the text itself.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
