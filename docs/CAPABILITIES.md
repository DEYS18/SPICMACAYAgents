# Capabilities (skill library)

`skill_library/<name>/SKILL.md` holds the house rules for one kind of work. The assistant sees the index, calls `use_capability`, and the chosen file's rules then travel in the system prompt for that conversation.

- Edit a rule: change the `.md` file. It is live on the next message; no restart.
- Add a capability: new folder, `SKILL.md` with the same header (`name` must equal the folder).
- Switch one off: Admin setting `capabilities.<name>.enabled = false`.
- `status: needs-renderer` or `needs-connector` means the assistant writes the text and says the file or connection is not available yet.
- A tool line ending `| portal` or `| standalone` exists in only one app.
- The same files ship in the portal at `src/apps/api/__data/assistant/skills/`. Keep both copies identical.

## Working here now
- **Profile poster**: `app/skills/profile_poster.py`, `app/services/profile_poster.py`. Remarks ("should be checked") and half-empty sections are refused before drawing.
- **Bills on an APR**: `app/skills/bills.py`, `app/services/expense_vouchers.py`. Saved only after a tap on "Save bills". Three tables are created in the portal database the first time: `expense_vouchers`, `expense_rows`, `expense_voucher_files`, named and shaped like the official portal's. Files go to the private folder `expense-voucher-receipts`; only signed-in coordinators and administrators can open them, in the Library under Finance. Categories are the official portal's list.
- **Library** (`/assistant/library`, in the menu): artists (photos, bio-data, profile posters), program posters (from `event_list.image`, so older ones too) and Finance (bills and cancelled cheques). `app/services/media_library.py`, `app/routes/library.py`; table `library_items` next to the conversations. Photos, posters and bio-data are open to everyone who can use the assistant. Bills and cheques need a signed-in coordinator or an administrator; with open access (`AUTH_MODE=open`) a guest sees only what the same browser added.
- **A stated date and time** is kept until the program has an event, and **asking for an APR ends the last capability**: `app/agents/turn.py`.

Code: `app/skills/library.py`. Tests: `tests/test_capabilities.py`, `test_bills.py`, `test_turn.py`, `test_profile_poster.py`, `test_library.py`; `pip install -r requirements-dev.txt`, then `python -m pytest tests`.
Sessions: `GET /api/assistant/conversations?q=`, `POST /api/assistant/conversations/<id>/rename`, `GET /api/assistant/capabilities`.
