# SM Integration: build status (paused 2026-11-23)

Plan: `docs/SM_INTEGRATION_PLAN.md` (approved with defaults). Branch in the portal repo: `feature/apr-assistant` (`latest-portal/sm`). **Nothing is committed yet**: everything is uncommitted files in the working tree.

## Done and verified
| Area | Status | Verified how |
|---|---|---|
| Pure logic ports (text, dates, resolver, draft reducers, outputs plan) | done | 3,056 vitest tests vs golden output of the real Python (I re-ran them) |
| Filing use case + proposal op + directory lookups | done | 84 stubbed tests + Deno typecheck clean; **not run against a DB** |
| Documents (APR/RFP/guidelines PDFs) + poster renderer | done | 42 vitest tests; all 4 routes ran on `next dev`; side-by-side vs Flask output |
| Email templates (10), settings (56 keys), IAM seeds, ICS, subject builders | done | 40 tests vs Flask goldens; YAML parses; `seed:validate` NOT run |
| Web UI (Flask look & feel, avatar, voice, cards) | done | 45 tests; static screenshots vs `v24_*` (laptop); live route NOT run |
| OpenAI provider, config, prompt + playbook, speech (STT/TTS), `agent:'apr'` loop mode, stream/speak routes | done | Deno typecheck clean on these files; not run |
| Permissions registered in code (`aprAssistant:use|admin|file`), mic Permissions-Policy narrowed, speak proxy route, draft-rev reader, next.config externals | done | typecheck |

## Tool pack: where it stands
- **G (27 tools: program, events, artists, institutions, coordinators, lookups + web-enrichment + prompt/actions.ts)**: ALL 27 WRITTEN, registered in `tools/index.ts`; `tools/common.ts` has shared helpers (`aprTool`, `say`, cards, `withAwaiting`, `confirmationIdFor`). Tests: ~54 pass (program, events, artists); 1 wrong expectation in `artists.test.ts` ("Kishori Amonkar" is ambiguous in the golden directory: pick another name); tests NOT written yet for institutions, coordinators, lookups, web-enrichment, legend/index. **Not typechecked at all**: run `deno check` on `apr-assistant/tools/**`; remove unused imports in common.ts/artists.ts/events.ts; widen `aprTool` `kind` to allow `'propose'` for H1.
  Known: `add_artist`/`add_institution` write only provisional entries (`new:<slug>`) into the draft: `create_apr` must map them to filing `provisional*`. `find_coordinator` falls back to portal volunteer search because the directory loader gives users empty mail. `create_apr` must use `findPortalModule` (fuzzy) before filing.
- **H1 NOT STARTED (research only, no files written)**: `tools/apr.ts` (`sm_apr_propose_file_apr` code tool + `preview_apr_pdf`), `payments.ts`, `outbox.ts` (+ new proposal op `sm_apr_propose_send_emails`, GraphQL `sendAprAssistantEmails`, `preparedEmails` sidecar), `posters.ts`, page-registry tool names.
  Notes: use `aprTool()`/`say()`/`infoCard()` from `tools/common.ts`; propose pattern = `catalogue/tools/artist-propose.ts`; op + constants already in `proposals/operations/apr-operations.ts`.
- **H2 NOT STARTED (research only)**: `vision/poster-reader.ts`, `cheque-reader.ts`, `tools/{vision,bank,batch,knowledge}.ts`, `knowledge/drive-ingest.ts`, thread-state key for batch.
  Notes: tools must take injectable deps (`xToolDefs(kit, deps = realDeps)`) because the test harness `kit.ctx` throws on access; Flask batch has `merge_duplicates`, `group` (virasat 10-day / circuit 7-day windows) and `find_existing` to replace with an SM query; bank is draft-only.

## To resume
1. Start Docker Desktop (needed for live API + DB runs; Deno 2.9.6 is installed globally via npm).
2. Re-run tests: `cd latest-portal/sm/src/packages/shared/validation && ./node_modules/.bin/vitest run search/ state/ tools/ --root ../../../apps/api/lib/domains/assistant/apr-assistant`
3. Deno check (never let Deno write `src/apps/api/node_modules`): from `src/apps/api`, `deno check --no-lock --node-modules-dir=none --sloppy-imports <files>`; the repo has ~2,900 pre-existing unrelated errors, filter to our files.
4. Finish: tools/index.ts wiring, page registry tool names, `pnpm gql:generate`, live smoke test, commit.

## Known gaps / decisions to carry
- Bank details are validated but NOT written at filing (needs `upsertArtistPayee` proposal).
- Filing is not a single DB transaction (retry-safe key per thread+draftRev).
- "Request for Payment" = `InstitutionContributionRequest` is still unconfirmed with finance.
- `pnpm-lock.yaml` churn (~540 lines) from the dependency install: inspect before committing.
- Do NOT commit the user's own local edits: `docker-compose.yml`, `deno.json` (only my `@ai-sdk/openai` line is mine), `deno.lock`, `main.ts`, `image-styles-loader.ts`, `next-env.d.ts`.
- Never copy any `.env` content; OpenAI key goes in deployment env only.
- `src/apps/api/node_modules` was partly filled by an early Deno run (gitignored, safe to delete).

## Resumed 2026-11-23 (sequential): progress log
- Docker still NOT running (only Deno typecheck + Node vitest available). Deno 2.9.6 OK.
- 3,130+ tests pass (`vitest run search/ state/ tools/ filing/__tests__/from-draft vision/`); Deno typecheck of the tool pack clean except one unused import (fixed).
- DONE this session: `filing/from-draft.ts` (draft -> filing input, 8 tests), `tools/apr.ts` (`sm_apr_propose_file_apr`, the human-confirmed filing proposal; 9 tests), signed-in-user-as-filer in `tools/kit.ts`, `vision/*` (verbatim poster/cheque prompts, JSON reader, poster->draft apply, safe image loader, IFSC lookup), `tools/vision.ts` (`read_poster`, `read_cheque`), `tools/bank.ts` (`validate_ifsc`, `save_bank_details` masked-only, `request_cheque_upload`).
- Tool count: 34 registered (27 + create_apr + 2 vision + 3 bank + list_pending_payments). 3,150 tests pass; Deno typecheck: 0 errors in our files. STILL TO BUILD: preview_apr_pdf, payment_request_pdf, prepare_payment_requests, prepare_guidelines, send_prepared_emails (+ proposal op `sm_apr_propose_send_emails`), generate_poster, batch_summary/update/file/payment_requests, ask_spicmacay_guide.
- Decision: bank details are NOT stored in full anywhere (masked in draft); proper payee wiring (`upsertArtistPayee` via the artist's legal profile) is a follow-up.
- Decision: "File APR" button -> model -> `create_apr` -> standard proposal card -> coordinator confirms there (two taps; the second is the portal's safety confirmation).
- To check on a live run: the Deno test asserting the constants in `apr-assistant/constants.ts` equal those in `proposals/operations/apr-operations.ts` was NOT written yet.

### Progress (later the same day)
- **Real Deno test runs now work** (`deno test --no-lock --node-modules-dir=none --allow-all --sloppy-imports --no-check <paths>` from `src/apps/api`, never let Deno write `src/apps/api/node_modules`). Verified for real: 84 filing tests, directory tests, proposal registry/operation tests, 54 mail tests (incl. the earlier ICS/subject goldens) = 135 pass; the only failure is `every proposal document validates against the GraphQL schema` which reads the schema from the Docker path `/packages/ui/graphql/schema.graphql` and needs `pnpm gql:generate` to include the two new mutations.
- Node suite (`vitest run search/ state/ tools/ vision/ filing/__tests__/from-draft`): 3,150 pass. Deno typecheck: 0 errors in our files.
- **Built this round:** Request for Payment + pre-event guidelines emails end to end: `mail/{groups,context,render,prepare,send,send-real,send-schema}.ts`, `state/outbox.ts`, tools `prepare_payment_requests`, `prepare_guidelines`, `send_prepared_emails` (= proposal `sm_apr_propose_send_emails`, op `sendAprEmails`, mutation `sendAprAssistantEmails`, SDL `mail/apr-send.graphql`, doc `__data/mcp/proposals/send-apr-emails.graphql`). Recipients/amounts/attachments are re-read from the draft's outbox at commit (the model cannot alter them); a stale preview is refused; PDFs come from the web routes; delivery via `communication:email.send` (audit, routing, non-prod guard).
- Originals done: 35 of 43 (+ read_poster, read_cheque). STILL TO BUILD (8): preview_apr_pdf, payment_request_pdf, generate_poster, batch_summary/update/file/payment_requests, ask_spicmacay_guide.
- Not done / follow-ups: RFP and guidelines for programs ALREADY FILED in the portal (event_ids path returns `not_supported_yet`); page-registry `assistantTools` names; `pnpm gql:generate`; header-less email component (templates sit inside SM's header/footer until added); the sent flag is saved with the committer's rights (fails if a non-owner confirms: re-send risk only on a retried commit).

### Progress (third round)
- DECISION CONFIRMED by the user: APRs are written into the portal's Postgres graph (through the portal's own use cases), not into Drupal MySQL.
- **Built:** emails for programs ALREADY FILED in the portal (`directory/email-source.ts`: one email per institution, the venue's contribution counted once, primary contact as the salutation, APR numbers as the reference; same pipeline as the draft); `preview_apr_pdf` and `payment_request_pdf` (document links rendered on demand: `GET /api/assistant/apr-doc?thread=&kind=apr|rfp|guidelines&item=` on the API + web GET proxy `app/api/assistant/apr-doc/route.ts` + `proxyGetToAssistantApi`), pure PDF body builders `mail/pdf-bodies.ts` shared by preview and send.
- **Tests:** Node 3,153 pass (`vitest run search/ state/ tools/ vision/ filing/__tests__/from-draft`); Deno 76+ pass for `mail/__tests__/` (run: `deno test --no-lock --node-modules-dir=none --allow-all --sloppy-imports --no-check lib/domains/assistant/apr-assistant/mail/__tests__/` from `src/apps/api`). Earlier: filing/directory/proposal tests 135 pass under Deno. Typecheck: 0 errors in our files. One pre-existing type error in untouched `memory/memory-resolvers.ts:396`.
- **Originals done: 37 of 43.** STILL TO BUILD (6): generate_poster, batch_summary/update/file/payment_requests, ask_spicmacay_guide.
- **Follow-ups:** page-registry `assistantTools`; `pnpm gql:generate` (adds the 2 new mutations; unblocks the schema test); header-less email component; poster attachment for already-filed programs; payee bank wiring; the live run (needs Docker).

## Progress (fourth round) — posters

Done (39 of 43 original tools + `save_artist_photo`, which is new):
- `generate_poster` (`tools/posters.ts`, pure logic in `poster/spec.ts`, portal reads in `directory/poster-source.ts`, side effects in `poster/web-render.ts`).
  Photo order: photo uploaded in this conversation -> the artist's portal profile photo (read as the viewer) -> ask for one (honours `posterRequireMainArtistPhoto`; `proceed_without_photo` only when the admin allows it).
  Drawn by the web route `/api/poster/render`, stored as a private viewer-owned file, shown at `/api/assistant/apr-doc?kind=poster&file=<id>`. For the draft's own program it becomes `draft.poster` (so filing sends `posterFileId` and Requests for Payment attach it). For an already-filed program (`event_id` = program id, `event_index` = nth event) it is only listed in `outputs.posters`.
- `save_artist_photo` (NEW, 44th tool): binds an uploaded file id to the artist asked for; stored in `draft.artist_photos[artistKey]`.
- Route `GET /api/assistant/apr-doc` now also serves `kind=poster`.
- Tests: Node 3,171 pass; Deno posters 18 + documents 9 pass; no type errors in our files.

Known gaps in this slice (be honest with the user):
- The uploaded artist photo is kept for the conversation only. It is NOT written to the artist's portal profile (that is a portal write and needs a confirm-first proposal). Decide whether to add one.
- A poster made AFTER the APR is filed is shown for download only. Flask also prepared an email sending it with the APR to coordinators and finance, and linked it to the program; not ported.
- Poster style options (`posterTagline`, `posterFooterTagline`, `posterInfoLine`, `posterPresenterTemplate`, `posterShowCoordinator`, `posterShowAccompanying`) are read from the settings but are not in the seed YAML / setting schema yet.
- Not yet run against a live API/web (Docker off). The poster renderer needs `@napi-rs/canvas` and `sharp` installed in the web app.

STILL TO BUILD (3): batch_summary / batch_update / batch_file / batch_payment_requests (4 tools), ask_spicmacay_guide.

## Progress (fifth round) — batch (4 tools)

Done (43 of 44 tools; only `ask_spicmacay_guide` is left):
- `batch/planner.ts` (pure port of `BatchPlanner`: poster -> events, directory matching, merge duplicates, Virasat 10-day / circuit 7-day grouping, program -> normal Draft, status refresh, pick fixes), `batch/plan-state.ts` (plan kept on `draft.batch`; card; confirmation id `batch-<planId>-<rev>`; proposal sync; payment rows), `batch/file-program.ts`, `tools/batch.ts`.
- `batch_summary {file_ids?}` reads the posters (vision, 3 at a time, max 20) and builds the plan; `batch_update` (include / type / title / `pick_artist` / `pick_institution`); `batch_file` validates the confirmation and lists the ready programs; `batch_payment_requests` prepares the usual Request for Payment emails for chosen institutions of FILED programs.
- Filing design: the chat only shows a proposal card for `sm_apr_propose_file_apr` calls, so `batch_file` files nothing. The model calls `create_apr` once PER PROGRAM (new `program_id` arg, `confirmation_id` from batch_file), each its own proposal and confirm card. `create_apr` was refactored into a shared `proposeFiling`; calls for one thread are serialised (parallel calls in one step). The plan is kept in step with the proposals: a committed one reads its `eventGroupId`/`aprNumber` from the proposal `resultJson` (= filed, usable for payment requests); a declined/expired one can be filed again.
- Contract: `AprBatchItem.status` gained `'skipped'` (UI label "Left out"; `queued` = "Waiting for confirmation").
- Tests: Node 3,188 pass; Deno batch-payments 3 pass; no type errors in our files. Remaining Deno failures (4) are the known ones that need the GraphQL schema file / a database (Docker).

Known gaps / differences from Flask (tell the user):
- No "already in the portal?" pre-check while building the plan (Flask `find_existing`); the filing proposal itself refuses a same date + artist + institution duplicate when confirmed. `PlannerDeps.findExisting` is the seam if one is wanted.
- One confirm card per APR (Flask filed all in one tap). No combined "all APRs in one email": the portal sends its own APR notification when each is filed.
- Amount in `batch_payment_requests` belongs to a program (one contribution per venue in the portal); two different amounts for institutions of ONE program are refused with a message.
- The batch plan is not yet in the system prompt text (`{batch}` placeholder is empty); the model reads it from `batch_summary`.

STILL TO BUILD (1): `ask_spicmacay_guide` (ContentIndex RAG, per-user history, admin-only Drive ingest).
Then: page registry tool names + `aprAssistant:file` listing, `pnpm gql:generate` (needs Docker), live smoke test, inspect `pnpm-lock.yaml` churn, commit only our own files.

## Progress (sixth round) — knowledge guide: ALL 43 ORIGINAL TOOLS ARE NOW BUILT

CORRECTION to earlier counts: the pack is 43 original tools + 3 the port adds (`read_poster`, `read_cheque`, `save_artist_photo`) = 46 tools, registered once each (test `tools/__tests__/index.test.ts`).

Done:
- `ask_spicmacay_guide {question, guide?}` (`tools/knowledge.ts`). It only RETRIEVES: returns passages + sources + the original persona/grounding rules (+ the document "template-first" rules for a make-a-document request, 20 passages instead of 5); the assistant writes the answer in the coordinator's own thread. So: no second model call, no history shared between users (the Flask bug), and it works (Flask's was async-from-sync broken). With nothing indexed it returns `no_documents` and tells the model not to answer from memory.
- Index = the portal's `content_indexes` (pgvector, Gemini 3072-d; no OpenAI embeddings, nothing re-embedded): `entityType` `AprKnowledgeChunk`, visibility `NATIONAL` (public chat only reads PUBLIC), `metadata.guide|source|url`. Retrieval = vector + full text, filtered per guide (`knowledge/search.ts`).
- Admin ingest: `POST /api/assistant/apr-knowledge/ingest {guide?: convention|movement|all}`, `aprAssistant:admin` or superadmin only (`routes/assistant-apr-knowledge.ts`, `knowledge/ingest.ts`). Service-account Google Drive read over fetch + jose (`knowledge/drive-client.ts`): recursive folders, shortcuts (loop-safe), Google Docs/Slides -> text, Sheets -> CSV, .docx/.pptx (jszip), .xlsx (vendored xlsx), .txt/.md/.csv/.html, PDF read by Gemini. 1200/200 chunks. Replace-in-place (new rows first, stale ones removed after; nothing removed if nothing embedded). Reports skipped / unreadable files.
- Tests: Node 3,204 pass; Deno knowledge 10 + mail 80 pass; no type errors in our files.

To use it (needs setting up, nothing is configured yet):
- Env on the API: `GOOGLE_SERVICE_ACCOUNT_JSON` (or `_FILE`), `CONVENTION_DRIVE_FOLDER_ID`, `MOVEMENT_DRIVE_FOLDER_ID`, `GOOGLE_API_KEY` (Gemini embeddings; already used by the portal). Share the two Drive folders with the service account's e-mail. Then call the ingest route once.

Gaps: no admin-UI button for the ingest (route only); legacy binary .doc/.xls/.ppt and Google Forms are not read (reported as skipped); the guides' greeting/starter-prompt screens of the original are not ported (the assistant answers inside the APR chat; the public ChatPanel is untouched); reading happens in the request, so a very large folder can take minutes.

REMAINING (no more tools to build):
1. Page registry: add the new tool names to `ASSISTANT_CHAT.assistantTools`/listActions (permission `aprAssistant:file`, `aprAssistant:use`).
2. `pnpm gql:generate` (needs Docker) so the 2 new mutations are in the schema; fixes the failing "every proposal document validates against the GraphQL schema" tests.
3. Live smoke test end to end (Docker + DB + web app), incl. poster renderer deps (`@napi-rs/canvas`, `sharp`).
4. Seed poster style settings; weekly reports provider (reports/SPEC.md); header-less email component; poster email after filing; artist photo -> portal profile (confirm-first).
5. Inspect `pnpm-lock.yaml` churn; commit only our own files (never the user's local edits); nothing committed yet.

## Progress (seventh round: Docker, schema, registry)

Done:
- **Docker**: Docker Desktop started; only the `postgres` container of `latest-portal/sm/docker-compose.yml` was started (the rest of the stack stays down to spare memory). Your dev DB (`spicmacay`, volume `sm_db`) was only used for my own test rows, which were deleted afterwards (`AprKnowledgeChunk` rows: 0 left).
- **GraphQL schema**: `packages/ui/graphql/schema.graphql` now contains `fileAprFromAssistantDraft` and `sendAprAssistantEmails` and their 15 input/result types (174 lines added, 0 removed). It was built offline from the API's SDL files, and only OUR definitions were added: other differences between the committed snapshot and the SDL (32 types changed by other people's work, e.g. `GenerateEventGroupIntentsInput.recompute`) were deliberately NOT pulled in. A normal `pnpm gql:generate` against a running API will refresh the rest. The generated TypeScript types (`src/generated/types.ts`) were not regenerated.
- **Proposal schema tests**: the 3 "every proposal document validates against the GraphQL schema" tests (artist, volunteer, operation registry) plus the APR operations now pass (121 pass, 0 fail). They read `/packages/ui/graphql/schema.graphql`, an absolute Docker path: on Windows run them with a junction from `C:\packages` to `src\packages` (I created and removed it).
- **Page registry**: `ASSISTANT`-style tool list added to `packages/shared/utils/src/page-registry/apr-assistant.ts` (46 tools; the two proposal tools are `sm_apr_propose_file_apr` and `sm_apr_propose_send_emails`, gated by `aprAssistant:file`). New test `tools/__tests__/registry.test.ts` keeps it in step with the real tool pack (Deno).
- **Knowledge store on real Postgres + pgvector**: upsert (idempotent), 3072-d vector storage, `NATIONAL` visibility, vector search, guide filter, text-only search and replace-by-guide delete all verified against the real database (9 checks).

Findings about the local database (not our code):
- Your local `spicmacay` database has no system views (`pg_indexes`, `pg_settings`, `pg_stat_activity` do not exist) and only the `simple` text-search configuration (no `english`). Consequences: `pg_dump` fails, the `schema.test.ts` test (which reads `pg_indexes`) fails (the index it looks for does exist, checked directly in `pg_index`), and the portal's own `searchContentIndex` (which uses `to_tsvector('english', ...)`) cannot work on it, so the knowledge guide's text-search half would be empty here. The vector half works. A freshly initialised database does not have this problem; it looks like the dump was restored into a stripped cluster.

Not done (needs the API running):
- Live end-to-end smoke test (API + web app + login). The full stack needs far more memory than the ~700 MB free, so it has not been started.
- `pnpm gql:generate` of the TypeScript types.

REMAINING:
1. Live smoke test end to end (needs memory headroom: close other apps, or run the API container alone).
2. Seed poster style settings; weekly reports provider (reports/SPEC.md); header-less email component; poster email after filing; artist photo -> portal profile.
3. Inspect `pnpm-lock.yaml` churn; commit only our own files (never the user's local edits); nothing committed yet.

## Progress (eighth round: real filing and poster tests)

Test environment (nothing of yours was written to):
- Your `spicmacay` Postgres volume (`sm_db`) was copied (2.8 GB) to a disposable volume `aprscratch_db`, served by the container `apr-scratch-pg` on port **5433** (cron/net extensions off, so none of your scheduled jobs run). All writes below went there. The original Postgres container was only stopped briefly for a consistent copy and is stopped again. Redis keys used the prefix `aprsmoke:`. Mail host pointed at `localhost` so nothing can be sent.
- To remove the copy: `docker rm -f apr-scratch-pg; docker volume rm aprscratch_db`.

Verified against the real database, real Redis and the portal's own use cases (superadmin context, as the filing runs in production):
- Single program, existing artist + institution: EventGroup, Event, EventArtist (main), host venue with the 25,000 contribution (`pending`), APR with number and financial year; reason stored as `default` with "Concert / note" in the reason note (by design, matches existing data).
- Retry of the same thread + draft revision: returns the same group (`reused: true`), no second record.
- Same date + artist + institution from another thread: refused as a duplicate.
- Circuit of 2 stops with a brand-new artist and a brand-new institution: one APR, the new institution and the new artist created once (artist shared by both stops, status `inReview`, artist code assigned), each stop with its own venue and contribution (12,000 / 15,000), correct dates, and the Artist Care warning.
- Poster renderer with the real native `@napi-rs/canvas` and `sharp`: 12 tests pass; the rendered poster looks right (header, logos, frame, artist card, footer).

Findings:
- An artist's id in the portal is the Person id (`persons.id`), not `artist_profiles.id`; filing validates thread ids as UUIDs. (Correctly enforced; my first test attempts used the wrong ids.)
- The workflow and gate registries must be initialised (the server does it at startup); the filing reports a clear error if they are not.
- The communication guard refuses to start without a mail host in development: a good safety net.

Still not done: a click-through of the real web app (login, chat, cards) and the API over HTTP: that needs the API and Next dev servers, which the machine's free memory (about 400 MB) does not allow yet.

## Progress (ninth round: live API + real model + real web app)

How it was run (all on the disposable copy `apr-scratch-pg`, port 5433; Mailpit catches every email; your own Postgres untouched):
- The API was started on the host with Deno (`DENO_TLS_CA_STORE=system`: your network's TLS inspection makes Deno reject OpenAI's certificate otherwise; the compose file works around it with `--unsafely-ignore-certificate-errors`). The OpenAI key and model come from the Flask project's `.env` (only passed as an environment variable, never printed or copied).
- Chat turns were also driven in-process (the real `/api/assistant/stream` handler, no HTTP server): 26 s per run instead of a 10-minute API restart.
- The web app ran as `next dev`, then as a production build (see below).

Bugs found only by running it live, all fixed (with tests):
1. **Artist and institution search failed** ("Input validation failed"): optional filters were sent as explicit `null` (`artistType`, `cityHint`); the portal's validation only accepts "absent". Fixed in `directory/search.ts` (+ regression test).
2. **Lost updates when the model calls several tools at once**: the saved draft kept the institution but lost date, times, contribution, audience, program type and module. Every tool that changes the draft now runs one at a time per conversation (`tools/thread-lock.ts`, used by `aprTool`), as the Flask app did (+ 3 tests).
3. **Event times 5h30 too late in emails and posters** (10:00 showed as 3:30 PM): the portal stores times as wall-clock on the epoch day; my formatter converted UTC to IST. `hm()` now reads HH:MM as stored (+ test; two fixtures corrected).
4. **"Send it" on a typed confirmation was refused** (the model offered an item id as the confirmation id): an unrecognisable id now means the current preview; an outdated `rev-N` is still refused (+ test).
5. **Full-screen layout**: the assistant was pinned `position: fixed` inside the admin shell's isolated stacking context, so the portal header and navigation covered its top. It now renders through a portal into `document.body` (`app/admin/apr-assistant/FullScreenPortal.tsx`, used by the route layout).

Verified live (real data, real model gpt-4o): conversation -> tools -> review -> `propose_file_apr` card -> `commitProposal` -> EventGroup + Event + main artist + host venue (20,000 pending) + APR #8, audience 150, all matching what was said; Request for Payment email prepared (10:00 AM - 11:30 AM, Rupees Twenty Thousand Only), proposal, confirm, delivered to Mailpit with the PDF (bank particulars, signature, registered office all filled once the settings instance is loaded).

Setup facts learned (apply to any fresh environment):
- Seeds are not applied automatically: the APR setting schema + instance (`apr-assistant-config`), the email category and the 10 email templates must be loaded (`deno task seed:config:apply` / `seed` run on Linux/Docker; on Windows both `config-apply.ts` and `seed.ts` fail on path handling, so I loaded the YAML with a small script). Without them the first email fails with `template_missing`, and the PDF's bank section is blank.
- Your local database lacks system views, the `english` text-search config and some columns/functions the portal itself needs (`volunteer_profiles.person_id`, `make_interval`): volunteer search, text search and some workers fail there independent of this work.
- bcrypt has no native build for Windows Deno here, so password login does not work on the host API (sessions were minted with the portal's own `createSession`).
- Next dev reloads the page in a loop in my headless browser (Fast Refresh "rebuilding" over and over); not caused by our code (other admin pages do it too). The model's default is `gpt-4o` (seed); your Flask app uses `gpt-5.5`: it is a setting (`apr-assistant-config`).

## Progress (tenth round: the real UI, the real OpenAI models, the other screens)

Tested live on the disposable database with the OpenAI key from this project's `.env` (models `gpt-4o`, then `gpt-5.5`):

| Screen / feature | Result |
|---|---|
| Main APR Assistant screen (production build) | Renders in the Flask look inside the portal: red top rule, logo, the face (speaks the reply), "You can say", Namaskar welcome, composer with read-aloud and mic, chips, "This program" panel with progress ring, review card. |
| Conversation -> tools -> review -> File APR -> confirm -> filed | Works through the UI. Result matched what was said (date, times, main artist, contribution, audience); APR numbers 8 and 9. |
| Request for Payment email + PDF | Prepared, confirmed, delivered to Mailpit with the PDF (bank particulars, signature). |
| Poster maker | Real poster from the draft and an uploaded photo; Open / Download card. |
| Poster reading (OpenAI vision) | Real SPIC MACAY poster read correctly (artist, date, time, venue) on `gpt-4o` and `gpt-5.5`. |
| Several posters at once | 3 real posters read; one matched fully against the directory, two flagged with what is missing. |
| Cancelled cheque reading | Holder, bank, branch, IFSC (validated) read; account number masked on screen. (Synthetic cheque: the project has no cheque images.) |
| Voice: text-to-speech and speech-to-text | Real OpenAI audio round trip, English and Hindi. |
| Knowledge guide | Real Gemini embeddings stored; the OpenAI model answered only from the document. |
| Admin: APR Assistant Configuration (Settings) | 56 settings render in the portal's admin design. |

Bugs found by running it for real, all fixed with tests (Node 3,207, UI 178, Deno chat/stream/mail/directory suites green):
1. Artist / institution search failed (explicit `null` filters). 2. Lost updates when the model called tools in parallel (now one at a time per conversation). 3. Event times shown 5h30 late in emails and posters. 4. A typed "send it" was refused (guessed confirmation id). 5. Assistant hidden behind the admin header (now rendered through a portal). 6. The `/apr-assistant` path (admin subdomain) was not recognised, so the main assistant on Gemini answered. 7. A File APR tap could be answered "successfully filed" with no tool call and nothing written (the first model step is now forced to the proposal tool). 8. **No confirmation card existed in the APR screen**, so a proposal could not be confirmed; added a themed card (also Send emails). 9. Tap labels read "File apr" after a reload. 10. Uploaded photos could not be read back (public link 403; now read through the portal file service). 11. Poster/cheque reading sent `reasoning_effort` to `gpt-4o`, which rejects it. 12. `gpt-5.5` refuses tools + reasoning effort on Chat Completions: reasoning models now use the Responses API; the admin setting "OpenAI API" now works. 13. The mic did not ask for OpenAI transcription (it sent no `agent=apr` and the wrong language field). 14. Replies to taps/uploads came in Hindi for English speakers (prompt rule). 15. APR conversations were labelled and listed as RC conversations (they are now named "APR Assistant"; the APR page lists them, the main assistant leaves them out).

Environment notes (not in the code):
- Deno on this network cannot reach Gemini (a block page); Node can. In production this does not apply. The guide's vector search therefore ran text-only here (ingest used real embeddings through Node).
- Local database gaps (system views, text-search config, a volunteer column) are described above; the copy used for testing needed `default_text_search_config` pointed at an existing config.
- Seeds must be applied (APR setting schema + instance, email category and templates). Loading them by hand needs the portal's typed field shape (`__typename`), which the real seed pipeline adds.
- `next dev` reloads in a loop in a headless browser here; testing used `next build` + `next start`. Twice the Next CLI stopped with a "security upgrade" notice and instructions addressed to the assistant; they were ignored (you may still want to look at a Next.js upgrade).

Still open: weekly reports provider; header-less email component for the exact Flask email look; poster email after filing; artist photo -> portal profile; seed the poster style settings; cheques from real images; `pnpm-lock.yaml` review; commit only our own files (nothing committed).

## Progress (eleventh round: the remaining features, tested live)

Built (all with tests; 3 of them also run live on the disposable database with the real worker, real model and real GraphQL):

| Feature | What it is | Live result |
|---|---|---|
| Weekly Programs Recap + Weekly Artist Directory Recap | Two SCHEDULED notification rules (Monday 08:00 India) on the portal's own provider / formatter / content-builder pipeline (`apr-assistant/reports/`, `lib/email/content-builders/apr-report-builders.ts`). Recipients are the admin-editable settings `weeklyEventsReportEmails` / `weeklyArtistReportEmails` (an empty list sends nothing; the rule's `address` is only the fallback). Week = last 7 days on the India calendar; academic year Apr–Mar. | Real worker queued both mails: 6 programs this week + 796 in AY 2026-2027; 1 new artist + full directory (3,380 rows). City/state resolved from the calendar read model. |
| Weekly spreadsheets | The portal mail pipeline carries CSV, not Excel: same columns as the Flask workbooks, as `.csv`. The worker now accepts several attachments and a "skip when empty" flag (small, backward compatible), and is Unicode safe. | Attachments verified. |
| `sendReportsOnAprCreate` (testing switch) | Runs the same two rules right after an APR is filed; never affects the filing. | Unit-tested. |
| Artist photo → portal profile | `sm_apr_propose_save_artist_photo`: confirm-first card, then the portal's own `updateArtistPublicProfile` (permission `artist:public-profile:edit`). | Real model offered it; confirmed over GraphQL; `profileImage` row exists on the artist. |
| Poster → an already filed program | `sm_apr_propose_attach_poster` + new mutation `attachAprAssistantPoster` (program's own edit permission, same repository path as the admin form); the portal's APR email already attaches the program poster. | Real model offered it; confirmed; `poster` media row exists on the program. |
| Early "already in the portal" check for batches | The batch plan now uses the filing's own duplicate guard, so a filed program shows as "already in the portal" and is left out instead of failing on its confirm card. | Unit-tested (look-up failure never blocks the plan). |
| Admin button for the knowledge guides | Page `/admin/apr-assistant-guides` (permission `aprAssistant:admin`): rebuild movement / Convention / both, runs in the background (`POST {background:true}` → 202; `GET` status). | Status endpoint answers live; page unit-tested. |
| Poster style settings | Tagline, footer, info line, presenter line, show-coordinator, show-accompanying added to the settings schema and instance (the renderer's own defaults). | Seed YAML. |
| Request-for-Payment / guidelines look | Not needed: the emails are sent pre-rendered, so the Flask banner in the template body is the whole email (the portal header/footer is not added). | — |

Bugs the live runs found in this round's own code (fixed): wrong import paths in the report wiring (unit tests never loaded that file), two TypeScript errors (`EntityInUseError` is not an exported class; data types must be `type` not `interface` to fit the provider contract), and the first recap counted the dozens of automatically created chapter-meeting sessions (meeting series are now left out).

Decisions kept / not done (say if you want them changed):
- **Bank details** are still only validated and kept masked in the draft; finance records the account through the portal's payee flow (`contactLegalProfile:edit`). Wiring the full account number into a payee proposal would keep it in the conversation and needs finance permission: a privacy decision for you / finance, not taken here.
- **Payment confirmations** (artist "payment released" / coordinator "payment completed"): the portal already emails the artist when a payment is marked paid (`rule-eg-artist-payment-completed`). The coordinator mail (it names the amount) is not added until finance agrees; the two templates are seeded and ready.
- **"Request for Payment" = `InstitutionContributionRequest`** is still an assumption to confirm with finance.
- The poster-after-filing Flask email (poster sent to coordinators and finance) is covered by the portal's own APR notification once the poster is linked to the program.

Tests: Node 3,246 (24 files); UI package 182; web admin panel 4; Deno: mail 86, directory 17, filing 61, knowledge 13, reports 20, agent loop 29, stream 42, APR operations 16 + media operations 4, proposal registry (62 + the schema-file test which needs the Docker path; all 16 proposal documents were validated against the schema snapshot separately).

Housekeeping: `schema.graphql` now carries the 3 APR mutations (+185 lines, 0 removed; other snapshot drift not pulled in); `pnpm-lock.yaml` churn is explained: adding `sharp` and `@napi-rs/canvas` to the web app moved Next's own `sharp` family from 0.34 to 0.35. `deno.lock` is NOT committed (it holds your local edits); run `deno install` / refresh the lock for `@ai-sdk/openai` before a frozen-lock build.

## Progress (twelfth round: bank details saved to the portal, and a hosted preview)

Decision taken by the user: "Yes, go ahead" with saving the artist's bank account to the portal (round 11 had kept it masked).

- **`sm_apr_propose_save_bank`** (new, the 49th tool): confirm-first, finance permission (`contactLegalProfile:edit`) checked when proposing and when committing. It adds the account to the artist's legal profile through the portal's own create/update use cases (new mutation `saveAprAssistantPayeeBank`; creates the legal profile when there is none, keeps every stored account as it is, an existing number is updated rather than duplicated, the first account is the default).
- **The model never handles the full number.** The cheque reader and `save_bank_details` keep it server-side (`draft.bank.account_number_full`); what the model, the card and the "This program" panel see is the last four digits. The tool takes no number: the server fills it into the proposal. The confirm card shows it masked, other viewers, handoff tickets and the audit trail get it masked (operation-registry redaction), and it is wiped from the draft as soon as the proposal is made. The proposal row itself holds the real number, exactly like the portal's own payee proposals.
- Live (scratch DB, real model): cheque photo read -> masked card -> "save to his profile" -> proposal (no number in the tool result) -> confirmed over GraphQL -> legal profile created with the account (default, "Primary"); the saved conversation messages and the proposed thread hold no copy of the number.
- Known limit: if a coordinator reads a cheque and never saves it, the full number stays in that conversation's server-side draft until the draft is reset. A timed wipe would be the next step if finance wants one.
- Payment-completed email to the coordinator: still held (finance).
- Tests: Node 3,258; UI 182; Deno media/bank operations 7; schema snapshot now carries 4 APR mutations (all 17 proposal documents validate).

## Progress (thirteenth round: payment-completed mail, dashboard entry)

- **Coordinator "artist payment completed" email is built and automatic.** The portal's payment status is derived (nothing emits a "payment intent paid" event any more, so its existing artist rule has nothing to fire on), so a SCHEDULED rule (`scheduled-apr-assistant-payment-confirmations`, every 15 minutes) runs a sweep (`apr-assistant/payment-confirmations/`) over confirmed payment records of APR payments and mails the program's coordinators (the portal's own coordinator resolver) and the finance addresses (`financeCc`) with the seeded Flask template, once per payment (ledger: `CommunicationJobLog`). Payments confirmed in the last `paymentConfirmationWindowDays` days are announced on the first run. Live on the test copy: a confirmed payment record produced 3 mails (2 coordinators + finance), the second run none; the rendered mail was checked (it caught a doubled ₹, fixed). Not sent: the artist's own "payment released" mail (say if wanted; it is one more line in the sweep).
- **Dashboard entry:** the admin home (dashboard) stays the landing page and has an "Open APR Assistant" card under the greeting banner (superadmins and holders of `aprAssistant:use`); the sidebar entry is unchanged.
- **Hosted preview notes:** `admin.localhost:3001/login` (local helper) signs in as the test admin and opens the dashboard; real accounts in the copied database redirect to onboarding on the main site until onboarding is complete (marked complete in the test copy only), and password login does not work on the host-run API.

## Progress (fourteenth round: the coordinators' enhancement list)

SM repo commit `714e12e45` on `feature/apr-assistant-integration`. Tests: Node 3,323 · UI 196 · Deno filing 75, directory 25, mail 98 (all green; the schema-file and database tests still need Docker).

| # | Request | What changed |
|---|---------|--------------|
| 1 | Ignore "ji", prefixes, suffixes | Extra titles/endings stripped; glued endings ("Hariprasadji", "Jayeshbhai") tried as another reading; the loader also asks the portal with the cleaned name. |
| 2 | Signature = coordinator | The signed-in coordinator's real name is read from their person record (it was guessed from the e-mail address); the Request for Payment email and its PDF are signed by them. |
| 3 | Better search, city/state | Partial names offered as suggestions (more candidates for short names); new tool `lookup_city_state` (built-in list, then Google Places / OpenStreetMap); a state is filled from an unambiguous city. |
| 4 | Several posters | Not yet tested live (paused). Code path unchanged; the batch APR mails now come from what was filed. |
| 5 | Screen recorder | Left out, as agreed. |
| 6 | Accompanying artists' accounts | Bank accounts are kept per artist; `propose_save_bank` and the cheque tools take the artist. |
| 7 | Cinema Classics | Film chosen from the portal's film list (`set_film`), filed as `cinemaClassicId`; a new film needs its length and is added when the filer may add films. |
| 8 | Abbreviations | Short forms compared with full names both ways; filing reuses an existing institution instead of creating a second one. |
| 9 | Provisional artists | City/state stored on the record; marked "provisional, not confirmed" in the details view and the APR PDF. |
| 10 | Mails to the coordinator | The APR confirmation (PDF, poster, calendar) is mailed to the coordinators at filing, finance copied; the Artist Care Group is told about each new artist. |
| 11 | New name | "Supatra - Assistant" everywhere visible (old thread name still recognised). |

Live testing was paused after the API and web build were started: the first live chat turn failed with a generic error that is now logged (`Assistant model call failed`); the cause is still to be read from the log. Still to check live: several posters, a Cinema Classics poster, the coordinator mails in Mailpit, and the renamed screens in the browser.
