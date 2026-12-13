## What this adds

The SPIC MACAY **APR Assistant** (the Flask "APR Assistant v2.4" app), ported into the portal as an agent of the existing assistant. Coordinators describe a program (typing, speaking or uploading a poster) and the assistant collects it, files the APR **for the coordinator to confirm**, makes posters, reads cheques, and sends the Request for Payment / pre-event guidelines emails. Everything is written through the portal's own use cases and GraphQL mutations; nothing talks to the old Drupal/MySQL database.

- **Agent `apr`, 49 tools** (`sm_apr_*`) under `apps/api/lib/domains/assistant/apr-assistant/`: conversation, directory search, review, filing, emails + PDFs, posters, poster/cheque vision, batches of posters, voice, knowledge guides.
- **Confirm-first writes** (the standard proposal/confirm card; nothing is written until the coordinator confirms, permissions are checked again at commit):
  - File APR → new mutation `fileAprFromAssistantDraft` (creates EventGroup, events, artists/institutions as provisional records, contribution, APR; duplicate guard; resumable)
  - Send emails → new mutation `sendAprAssistantEmails` (recipients/amounts/attachments are re-read server side, never from the model)
  - Save an artist photo → existing `updateArtistPublicProfile`
  - Attach a poster to a filed program → new mutation `attachAprAssistantPoster`
  - Save an artist's bank account → new mutation `saveAprAssistantPayeeBank` (finance permission `contactLegalProfile:edit`; the model never sees the full account number, cards and other viewers see the last four digits, the draft copy is wiped once proposed)
- **UI**: full-screen assistant at `/admin/apr-assistant` in the original app's look (scoped CSS under `.apra-root`), plus an "Open APR Assistant" card on the admin dashboard. Admin page `/admin/apr-assistant-guides` rebuilds the knowledge guides from Google Drive. Settings screen "APR Assistant Configuration" (56 settings).
- **Models**: OpenAI for this agent (Chat Completions, or the Responses API for gpt-5/6/o-series; admin setting), OpenAI speech-to-text/text-to-speech. Gemini stays for the RC assistant and for the guide embeddings.
- **Emails/reports** on the portal's own pipelines: 10 seeded email templates (Flask look), weekly **Programs** and **Artist Directory** recaps (SCHEDULED rules, CSV), and the coordinator **"artist payment completed"** email (15-minute sweep over confirmed payment records, once per payment; ledger = `CommunicationJobLog`).
- **Poster renderer** (`packages/shared/poster`, route `/api/poster/render`) and PDF bodies (APR, Request for Payment, guidelines).

## Changes outside the new files (please look at these)

- `lib/workers/scheduled-rule-worker.ts`: several CSV attachments + a "skip when empty" flag, UTF-8 safe base64 (was `btoa`, which throws on Devanagari names). Backward compatible.
- `recipient-resolvers/registry.ts`: `EXTERNAL_GROUP` accepts several addresses and can read them from a Setting (`settingPurpose` + `settingKey`); `address` stays the fallback.
- `agent-loop.ts`, `assistant-stream.ts`, `assistant-transcribe.ts`, `memory-*`, `assistant.constants.ts`, `permissions.ts`: APR agent routing (page path, thread name, forced proposal tool on a File APR tap, OpenAI STT for `agent=apr`).
- `operation-registry.ts`: APR operations + display/handoff redaction for the bank account number.
- Seeds: `setting-schemas-apr-assistant.yaml`, `config/settings/apr-assistant.yaml`, email category + templates, 3 scheduled rules, roles/permissions (`aprAssistant:use|file|admin`).
- `schema.graphql`: **snapshot only**, +185 lines, 0 removed (4 mutations + types); other snapshot drift was deliberately not pulled in. Please regenerate (`pnpm gql:generate`) when convenient.
- `apps/web`: `sharp` and `@napi-rs/canvas` added (poster renderer) and `next.config.js` externals; `middleware.ts` allows the microphone on the assistant pages only. `pnpm-lock.yaml` churn comes from this (Next's own `sharp` family moves 0.34 → 0.35).
- `deno.json`: `@ai-sdk/openai`.

## Needs attention before/at deploy

1. **`deno.lock` is not part of this PR** (it carries local edits); please refresh it for `@ai-sdk/openai` before any build that refuses lockfile changes.
2. **Seeds must be applied** (settings schema + instance, email category, templates, rules). Without the templates the first email fails; without the settings instance the PDF's bank section is blank.
3. **Environment**: `OPENAI_API_KEY` (and optionally the model settings), `PDF_API_KEY` + `WEB_URL_INTERNAL` (server-to-server PDF calls), Google Drive service-account + folder ids for the guides (`CONVENTION_DRIVE_FOLDER_ID` / movement), Gemini key for guide embeddings (already used by the portal).
4. **Permissions**: `aprAssistant:use` (page + chat), `aprAssistant:file` (file APR / send emails), `aprAssistant:admin` (guides). The confirm-first writes also need the portal's own permission for what they change (`artist:public-profile:edit`, `eventGroup:edit`, `contactLegalProfile:edit`).
5. **Assumption to confirm with finance**: "Request for Payment" is modelled as the institution's contribution request.

## Not in this PR (decisions)

- The artist's own "payment released" email (the portal's existing rule for it has no event to fire on, because payment status is derived); easy to add to the same sweep.
- Weekly spreadsheets are CSV (the mail pipeline carries CSV, not Excel).

## How it was tested

- Unit tests: Node about 3,270 (pure TS), UI package 182, plus Deno suites for mail, directory, filing, knowledge, reports, payment confirmations, agent loop, stream, proposals. All 17 proposal documents validate against the schema snapshot. (The existing "every proposal document validates against the GraphQL schema" test reads a Docker-only path and cannot run on a Windows host; I validated the same documents against the snapshot separately.)
- **Live, on a disposable copy of the dev database** with the real API, real OpenAI models (gpt-4o and gpt-5.5) and a production web build: filing → confirmation → APR created; Request for Payment email + PDF; posters (generation and reading real posters); cheque reading; voice (English/Hindi); knowledge guide; weekly recaps through the real worker; photo / poster / bank-account saves confirmed over GraphQL; payment-completed sweep (3 mails, second run none). About 20 bugs were found only by those runs and are fixed with tests (listed in `docs/SM_INTEGRATION_STATUS.md` in the Flask repo).

## Known

- During hands-on testing the assistant occasionally showed an error message in the chat that went away on retry. I could not reproduce it from the API log (no assistant errors were logged in that run); likely candidates are an OpenAI timeout/rate limit surfacing as a stream error. Worth watching in staging.
- If a coordinator reads a cheque and never saves it, the full account number stays in that conversation's server-side draft until the draft is reset (a timed wipe would close this).
- Local dev DBs that lack some system views/functions (`pg_indexes`, `make_interval`, an `english` text-search config) cannot run parts of the portal unrelated to this change (volunteer search, some workers).
