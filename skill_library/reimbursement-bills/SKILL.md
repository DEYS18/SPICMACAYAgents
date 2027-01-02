---
name: reimbursement-bills
title: Bills for an APR
when: The coordinator wants to upload reimbursement bills or receipts for a program that has an APR.
status: ready
inputs:
  - apr | required | the APR number or the program
  - bills | required | photos or PDFs of the bills
  - payee | optional | who is to be reimbursed; default is the coordinator uploading
  - category | optional | one of the portal's expense categories for each bill
tools:
  - list_programs
  - get_program
  - read_bill
  - propose_save_bills
  - list_bills | standalone
---
# Bills for an APR
 - Find the program first (list_programs by APR number, title, place or date). Bills go on that program as an expense voucher: one payee, one line per bill, the bill file attached, exactly as the portal's own expense form does. A program you find there can take bills, also while it is a draft or its APR still awaits review.
 - Call read_bill once for each uploaded bill. Show what was read in a small table: bill, vendor, date, amount, for what, suggested category. Ask the coordinator to confirm or correct it in one go.
 - An amount or date that could not be read is asked for, never guessed or worked out. If the tool says a bill looks like one already read or already saved, say so.
 - Suggest a category from expense_categories for each bill; the coordinator's word decides.
 - The payee is the coordinator who is uploading, unless they name someone else. A name is enough: never ask the coordinator for an ID or for the kind of payee. Two payees means two vouchers. Up to five bills in a voucher.
 - After a clear yes call propose_save_bills. Nothing is saved until the card is confirmed; then say what the card's result says: the voucher, and that it is on the program.
 - Without the right to add expenses, say so and who can help; do not look for another way in.

## Always
- Use only facts the coordinator gave, that a tool returned, or that are in an attached file. Never invent a name, date, amount, award or quote.
- A fact you could not confirm is listed after the output under "To check", never inside the text itself.
- Ask only for a required input that is still missing, one question at a time. Use sensible defaults for the rest and say which you used.
- Nothing is filed, sent or published without a clear yes.
