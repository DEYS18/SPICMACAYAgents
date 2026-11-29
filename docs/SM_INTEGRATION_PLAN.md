# SPICMACAYAgents → SM Portal Integration: Analysis & Plan

Status: **DRAFT FOR APPROVAL. No code in either repo has been changed.**
Source scans (full detail, file-level): `scan_sm_api.md`, `scan_sm_web.md`, `scan_sm_python.md`, `scan_agents_core.md`, `scan_agents_services.md` in the session scratchpad.

Paths: `SM` = `latest-portal/sm`; `API` = `SM/src/apps/api`; `WEB` = `SM/src/apps/web`; `PKG` = `SM/src/packages`.

---

## 1. Findings that change the approach

| # | Finding | Consequence |
|---|---|---|
| 1 | SM's API is **Deno + GraphQL (Yoga, schema-first SDL) + Prisma + Postgres**, not Node. (CLAUDE.md still says Pothos/`defineUseCase`; the real patterns are `createUseCase`/`createCreateMutation` in `API/lib/shared/utils/`.) | Port to TypeScript on Deno. Avoid native Node addons in the API. |
| 2 | SM **already has an agent**: the "RC Assistant" (`API/lib/domains/assistant/`, `chat/agent-loop.ts`, Vercel AI SDK v5, SSE at `POST /api/assistant/stream`, tool catalogue, human-confirmed `AssistantProposal`s, memory, tracing, MCP at `/mcp`). Web UI is `@sm/ui-assistant` + `WEB/components/admin/assistant/`. | Do **not** bolt a second chatbot on. Extend the RC Assistant with an "APR Assistant" tool pack. |
| 3 | SM uses **Gemini** (LLM, embeddings `gemini-embedding-001`, vision) and **Sarvam** (speech-to-text). **No OpenAI anywhere.** No TTS. | Add OpenAI as a provider (`@ai-sdk/openai`) so your existing OpenAI models/key drive the APR agent. Voice (STT/TTS) comes from the Flask code. |
| 4 | SM has **no poster generation**, no pre-event-guidelines email, no ICS, no TTS, no avatar, no hands-free voice. | These are net-new files. |
| 5 | SM's data model is a **UUID graph** (EventGroup → Events → EventArtist, APR, ArtistPaymentList, SequenceCounter per financial year). Flask writes **flat Drupal MySQL rows** (`custom_apr`, `event_list`, `apr_payment_request`). | Writes must go through SM use cases / GraphQL, not SQL. Drupal ids need an id-map. |
| 6 | SM's only Python (`python/api_app`, FastAPI) is Gemini-based poster/event-data OCR, 10BE parsing, CLIP classifier. PDFs are Node (`WEB/app/api/pdf/*`, react-pdf). Fuzzy artist/institution search is already in Deno. | **No Python needs to be kept for the agent.** Python stays only for SM's own existing OCR/CLIP. |
| 7 | Terminology: SM "EG" = EventGroup; "Chapter" = GeoChapter; coordinators = VolunteerTeam*/EntityCollaborator. | Mapping layer needed in prompts and tools. |

**Answer to "can Python be converted to the SM stack?" Yes, all of it.** Every Python library has a TS equivalent (§5) and the only genuinely risky items (poster canvas rendering, Devanagari PDF shaping) have a safe place to run (the Next.js Node runtime, see §4).

---

## 2. Feature-by-feature comparison (Flask → SM)

Verdicts: **REUSE** (use SM as-is), **EXTEND** (SM has the base, add to it), **NEW** (build), **DROP** (don't port).

### 2.1 AI brain
| Flask feature | SM equivalent | Verdict |
|---|---|---|
| Orchestrator loop, up to 8 tool rounds, history window 40 (`agents/orchestrator.py`) | `agent-loop.ts` `runTurn`, 8 steps, SSE, per-thread Redis lock, rate limit | **REUSE** loop |
| 43 v2 tools in 15 skills | `catalogue/` `defineTool` (`sm_<domain>_<verb>`) | **NEW** tool pack `apr-assistant` (§3.3) |
| Playbook system prompt (`agent.py` L220-707) + live block | RC prompt in `chat/` | **NEW** prompt module; port playbook verbatim, add live-context builder |
| Confirmation tokens (create_apr, send_emails, bank_details, file_batch; 30 min TTL, rev check) | `AssistantProposal`/`Group` + commit/reject (`assistantProposal:commit|reject`) | **EXTEND**: proposals replace tokens, keep the `rev` staleness check |
| Draft state (JSON per conversation; `get_draft`, `update_program`, …) | `ConversationThread` + draft-flow (`initDraftThread`, `confirmEventGroupDraft`) | **EXTEND** (new `AprDraft` store, see §6) |
| Outputs planner (`outputs_plan.py`: poster/RFP/guidelines before APR) | none | **NEW** (pure function, easy port) |
| OpenAI retry-without-param, per-model memory, `describe_ai_error`, usage per day/model | `model-provider.ts`, `AssistantTurnUsage` | **EXTEND**: OpenAI provider adapter with the same param-fallback behaviour |
| Multilingual (Hindi/English/Hinglish/Marathi) | next-intl en/hi in web; prompt-level in RC | **NEW** prompt/language block |
| Classic assistant (13 tools, `/assistant/classic`) | `/admin/assistant` classic RC | **DROP** (v2 supersedes; keep route redirect only if you want) |
| Knowledge guides (Convention/Movement; Drive RAG, 1200/200 chunks, cosine) | `ContentIndex` (pgvector, 3072-dim Gemini) + public `ChatPanel` | **EXTEND** (ingest Drive docs into `ContentIndex`; fix the broken `ask_spicmacay_guide`, per-user history) |

### 2.2 Domain actions
| Flask tool group | SM equivalent | Verdict |
|---|---|---|
| `find_artist/select_artist/add_artist/web_lookup_artist/request_artist_photo` | `search-artists.ts`, ArtistProfile, artist-creation use cases; web enrichment exists in Python only | **REUSE** search; **NEW** thin web-lookup (Wikipedia/Wikidata/KG) in TS; add-artist via SM use case (+ approval flow) |
| `find_institution/select_institution/add_institution/web_lookup_institution` | `search-institutions.ts`, Organization+InstitutionProfile, Google Places autocomplete in `python/.../ai.py` | **REUSE** + **NEW** Places/OSM lookup in TS |
| `find_coordinator/add_coordinator/remove_coordinator` | VolunteerTeam*, EntityCollaborator (`eg-coordinator`) | **EXTEND** (adapter) |
| `create_apr`, review/summary | `createAprUseCase` (`event/apr/use-cases/create-apr.ts`), draft flow, `getNextAprNumber` | **REUSE** use cases; **NEW** adapter from Flask draft to EventGroup/Events/EventArtist/APR graph |
| `add_events/set_event_artists/apply_to_all_events/update_event/remove_event/list_modules` | Event, EventModule, EventArtistInEvents | **REUSE** models, **NEW** draft-level tools |
| `preview_apr_pdf` | `WEB/app/api/pdf/apr` (react-pdf) | **EXTEND** (layout parity with Flask landscape APR; editable layouts) |
| `payment_request_pdf`, `prepare_payment_requests`, `list_pending_payments` | `InstitutionContributionRequest` + `send-contribution-request-email.ts` (**mapping unconfirmed**, see Q2) | **EXTEND** or **NEW** |
| `prepare_guidelines` (pre-event guidelines email + PDF) | only `content-builders/guide-builders.ts` hook | **NEW** |
| `send_prepared_emails`, email previews, outbox | Communication module (`CommunicationTemplate`, `CommunicationSend`, review/approval, PGMQ worker, non-prod mail guard) | **REUSE**: send via Communication module; **NEW** templates seeded from Flask defaults |
| ICS calendar invite | none | **NEW** (RFC 5545, IST) |
| `generate_poster` + batch (up to 20 posters) | none (SM only *reads* posters) | **NEW** |
| Poster/cheque/document reading (OpenAI vision JSON) | `python /ai/analyze-poster-v2`, `/ai/extract-event-data` (Gemini) | **REUSE** for poster→draft (call via `ai-client.ts`) **or** **NEW** OpenAI-vision port; cheque OCR **NEW** |
| `validate_ifsc` (Razorpay), `save_bank_details`, `request_cheque_upload` | `ContactBankAccount`, `ContactLegalProfile` | **EXTEND** + **NEW** IFSC lookup |
| `list_programs/get_program`, `batch_*` | EventGroup queries, GraphQL | **REUSE** |

### 2.3 Platform / governance
| Flask | SM | Verdict |
|---|---|---|
| Admin templates (versioned, widget editor, preview, reset, protected placeholders) | `CommunicationTemplate` + layers, `EntityVersionPanel`, `EmailPreviewFrame`, `TestSendDialog`, Config Bundle | **REUSE** UI; **NEW** seeds for ~20 templates; APR/RFP PDF layouts need a place (see §6) |
| Settings (~55 keys) | `SettingSchema`/`Setting` seeds + schema-driven settings pages | **REUSE**: add an "APR Assistant" setting group (YAML seeds only) |
| Approvals (provisional artists/institutions, coordinator requests) | `StandardWorkflowDialog`, `AssistantProposal`, access-requests | **REUSE** |
| Activity log | `DomainAuditLog`, `AssistantRun/Step` | **REUSE** |
| Directory flags (deceased / do-not-book artists, 31 preloaded) | none | **NEW** (flag on ArtistProfile or a setting list) |
| Auth: open / email-OTP / admin password | Portal JWT + L1/L2/L3 permissions | **DROP** Flask auth; add permissions `aprAssistant:use`, `aprAssistant:admin` (IAM seeds) |
| Weekly reports (APScheduler, Excel recaps, payment confirmation emails, ledger de-dupe) | `NotificationRule` SCHEDULED + pg_cron → `/api/workers/*` | **EXTEND** (data providers + exceljs) |
| Dashboard (events) | `admin/dashboard/*` | **REUSE** |
| Conversations persistence | `ConversationThread/Message` | **REUSE** |

### 2.4 UI
| Flask UI | SM | Verdict |
|---|---|---|
| Chat shell, markdown, threads | `@sm/ui-assistant` (`useAssistantChat`, `MessageParts`, `partRegistry`) | **REUSE** |
| Review/summary/candidate/outbox/batch/RFP cards, inline-editable draft | `ProposalCard` + `widgetRegistry`, `DraftReviewCard` | **EXTEND**: new part types/widgets |
| Email preview with tick boxes | `EmailPreviewFrame`, `EmailPreviewSheet` | **EXTEND** into a chat part |
| Poster upload in chat, "several posters at once" | hook supports `fileIds`; no attach button; TUS `FileUploader` | **EXTEND** |
| Voice mic (tap/hold/Alt+V, silence detect, auto-send) | `VoiceButton` (record → transcribe → composer) | **EXTEND** (hands-free loop, Hindi vocabulary prompt) |
| TTS read-aloud | none | **NEW** (`/api/assistant/speak`) |
| Avatar with lip-sync (SVG, folded-hands greeting) | none | **NEW** component |
| Admin console (6 tabs) | settings/template/approval/audit pages | **REUSE** (no new console, just registrations) |
| Page registry/permission gating | `PKG/shared/utils/src/page-registry/*` | **Required**: register every new page/CTA |

---

## 3. Target architecture

```
Browser (WEB, Next 15)
  AssistantChatPane (@sm/ui-assistant)  ──►  /api/assistant/stream  (proxy, JWT cookie)
   + new parts: AprReviewCard, EmailPreviewCard, PosterBatchCard,     │
     CandidateCard, RfpCard   + Avatar + TTS player + hands-free mic  │
                                                                      ▼
Deno API (API)
  agent-loop.ts runTurn ── model-provider.ts ──► OpenAI (new) | Gemini (existing)
        │                         selected per assistant by Setting `assistant-config`
        ├─ catalogue/apr-assistant/*   (43 tools, ported)
        │      └─ call SM use cases:  createApr, search-artists/institutions, Communication send,
        │         file/media, contribution-request, geo; never raw SQL
        ├─ proposals/  (human confirm before create/send)
        ├─ apr-assistant/draft store, outputs-plan, text-utils, dates, resolver (pure TS)
        ├─ speech/  transcribe (OpenAI STT w/ Sarvam fallback) + speak (OpenAI TTS)
        └─ HTTP → WEB /api/pdf/{apr,rfp,guidelines} and /api/poster/render  (Node runtime)
```

### 3.1 Why extend the RC Assistant
It already provides auth, rate limits, locks, kill-switch, tracing, memory, proposals, MCP and a reviewed UI. Re-porting Flask's orchestrator would duplicate all of it and lose maintainability.

### 3.2 OpenAI integration
- Add `npm:@ai-sdk/openai@^2` in `API/deno.json`; extend `chat/model-provider.ts` to resolve provider+model from the `assistant-config` Setting (`provider: openai`, `model`, `visionModel`, `reasoningEffort`, `sttModel`, `ttsModel`, `embeddingModel`).
- Keep Flask behaviour: Chat Completions by default, Responses API for `gpt-6*`; drop-unsupported-param retry, `max_tokens`→`max_completion_tokens`, `safety_identifier` (sha256 of user id), reasoning-model temperature rule.
- `OPENAI_API_KEY` via env/secret manager only. **The key in `SPICMACAYAgents/.env` must not be copied into any committed file**; deploy env gets it.
- Existing RC tools keep Gemini unless you choose otherwise (Q4).

### 3.3 New files: API (`API/lib/domains/assistant/apr-assistant/`)
```
index.ts                      register tool pack
prompt/playbook.ts            verbatim port of agent.py L220-707
prompt/live-block.ts          language/today/user/draft(≤7000)/still-needed/house-rules
prompt/merged-notes.ts        MERGED + FACE + behind-the-scenes blocks
state/draft.schema.ts         zod draft schema (+rev)       state/draft-repository.ts
state/outputs-plan.ts         port outputs_plan.py
tools/program.ts (9)  events.ts (3)  artists.ts (6)  institutions.ts (4)  coordinators.ts (3)
tools/apr.ts          documents.ts   payment-requests.ts  guidelines.ts  outbox.ts
tools/posters.ts      bank.ts (IFSC, cheque)  lookups.ts  batch.ts (4)  knowledge.ts
adapters/draft-to-eventgroup.ts   Flask draft → EventGroup/Events/EventArtist/APR via use cases
adapters/drupal-id-map.ts         legacy artist/institution ids → UUID (one-off + lookup)
search/text-utils.ts dates.ts resolver.ts   deterministic ports (thresholds 0.6 floor, 0.86 best, ambiguity <0.04)
search/web-enrichment.ts          Wikipedia/Wikidata/KG/Places/OSM
vision/poster-reader.ts cheque-reader.ts   OpenAI vision, json_object, detail high, temp 0
speech/transcribe.ts speak.ts     gpt-4o-mini-transcribe→whisper-1; gpt-4o-mini-tts(coral)→tts-1
mail/ics.ts                       RFC 5545 IST
mail/seeds → __data/seeds/communication/*.yaml   ~20 templates (APR filed, RFP, guidelines, thank-you, Artist Care, OTP n/a …)
reports/weekly-events.ts weekly-artist.ts   NotificationRule providers + exceljs
knowledge/drive-ingest.ts         Drive → ContentIndex
routes: handle-request.ts additions   /api/assistant/speak, /api/assistant/poster-batch
tests/*  (golden: Flask sample APRs/posters, docs/real_poster_test APRs 208-213)
```
Also: Prisma additions (§6), permission seeds `__data/seeds/iam/`, setting seeds `__data/seeds/config/settings/apr-assistant.yaml`, deploy manifest for schema.

### 3.4 New files: Web
```
WEB/app/api/pdf/rfp/route.ts      WEB/app/api/pdf/guidelines/route.ts   (extend apr/route.ts for layout parity)
WEB/app/api/poster/render/route.ts   Node runtime, @napi-rs/canvas + sharp
WEB/app/api/assistant/speak/route.ts (proxy)
PKG/shared/pdf/src/apr-layout.tsx rfp-layout.tsx guidelines.tsx  fonts: Noto Sans Devanagari/DejaVu
PKG/shared/poster/src/server-render.ts   shared PosterTemplate → server canvas (the Flask look)
PKG/ui/assistant/src/parts/{AprReviewCard,CandidateCard,EmailPreviewCard,RfpCard,PosterBatchCard}.tsx
PKG/ui/assistant/src/{Avatar,SpeakerToggle,useHandsFreeVoice,useTts}.tsx
PKG/ui/assistant/src/partRegistry.ts   register new parts
WEB/components/admin/assistant/AssistantChatPane.tsx   attach button, avatar panel, start-cards
PKG/shared/utils/src/page-registry/apr-assistant.ts   PageDefinitions + permission gates
PKG/ui/graphql/src/operations/apr-assistant/*.graphql  (then pnpm gql:generate)
i18n keys en/hi in PKG/shared/i18n
```
Admin tabs (Templates, Settings, Approvals, Activity, Directory flags) need **no new screens**, only registry entries and seeds.

---

## 4. Python → TypeScript conversion

| Python | TS (runtime) | Notes |
|---|---|---|
| Flask routes | Deno handlers in `handle-request.ts` + GraphQL | |
| openai SDK | `@ai-sdk/openai` + `openai` npm (Deno ok) | |
| mysql-connector / sqlite3 | Prisma/use-cases / Postgres | no MySQL, no SQLite |
| Jinja2 | **LiquidJS** or React Email (SM `DynamicTemplate`) | Prefer SM's existing renderer; nunjucks is unsandboxed |
| reportlab / fpdf2 | `@react-pdf/renderer` in WEB (Node) | **Spike**: Devanagari shaping in react-pdf; fallback pdfmake/Chromium |
| Pillow + numpy poster (1200×1600) | `@napi-rs/canvas` + `sharp` in WEB Node route | Not Deno: native addon risk |
| smtplib / `.eml` dry-run | Communication module (+ non-prod guard) | |
| APScheduler | pg_cron → `/api/workers/*` | |
| openpyxl / python-docx / pypdf | exceljs / `docx`+mammoth / unpdf | Legacy `.doc/.xls`: keep SM python `document_normalizer` |
| numpy cosine / `.npz` index | pgvector `ContentIndex` | Embeddings: Gemini 3072-d vs OpenAI 1536-d, see Q5 |
| googleapis (Drive) | `googleapis` | |
| difflib/SOUNDEX fuzzy | SM `search-artists.ts` + ported resolver | MariaDB SOUNDEX → pg `fuzzystrmatch`/trigram |

**What remains Python:** only SM's pre-existing `python-api` (poster OCR via Gemini, CLIP, 10BE). Flask app is retired. Option: reuse `/ai/analyze-poster-v2` for poster→draft in phase 1, then optionally swap to OpenAI vision (Q4).

---

## 5. Data & identity mapping

- **Flask `custom_apr`/`event_list`/`event_series`/`apr_payment_request` → SM** `APR`, `EventGroup`, `Event`, `EventArtist`, `EventArtistInEvents`, `ArtistPaymentList`, `ProgrammeSeries`. APR number from `getNextAprNumber` (per FY).
- Program type ids 288/289/291 (Circuit/Single/Virasat) → SM EventGroup type enum.
- `artists_list`/`institution_list` → `ArtistProfile`/`Organization+InstitutionProfile`; need a one-off id map (Drupal id → UUID via `artistCode`/`institutionCode`). Provisional adds go through SM approval.
- EventGroup workflow state gates APR creation: the adapter must start the group in a valid state, otherwise `createAprUseCase` rejects.
- Finance permissions: `eg-coordinator` cannot see amounts; the agent must run with the viewer's permissions (never a system token).
- **New tables** (raw SQL + deploy manifest, since no Prisma migrations): `AprAssistantDraft(threadId, json, rev)`, `ArtistDirectoryFlag` (or Setting list), `DocumentLayout` (versioned APR/RFP/guidelines layouts, or reuse `EntityVersion`), `PosterBatch` (optional). Keep it ≤3.

---

## 6. Phases (rough sizing, one engineer who knows the repo)

| Phase | Scope | Est. |
|---|---|---|
| 0 Decisions + spikes | Q1-Q8; Devanagari PDF spike; poster canvas spike; confirm RFP mapping | 3-5 d |
| 1 Foundation | OpenAI provider, settings/IAM seeds, draft store, port resolver/text-utils/dates/outputs-plan with unit tests, STT | 1-1.5 w |
| 2 Core agent | playbook + live prompt, program/event/artist/institution/coordinator tools, draft→EventGroup adapter, proposals, `create_apr` | 2-3 w |
| 3 Documents | APR/RFP/guidelines PDFs, ICS, email templates seeds, outbox + Communication integration, bank/IFSC/cheque | 2 w |
| 4 Posters | server renderer, single + batch (≤20), poster-from-upload reading | 1.5-2 w |
| 5 UI | new parts, attach, hands-free voice, TTS, avatar, start cards, hi/en | 2 w |
| 6 Governance & reports | admin registry entries, template seeds, directory flags, weekly reports, knowledge ingest | 1.5 w |
| 7 Hardening | golden tests vs Flask outputs, e2e, perf, security review, feature flag rollout, docs/runbook | 1.5 w |

Total ≈ 12-15 weeks single-threaded; ~7-9 with two engineers (phases 3/4/5 parallelise). These are estimates, not measurements; the spikes in phase 0 are what could move them.

---

## 7. Defects in the Flask app we will **not** carry over
`ask_spicmacay_guide` broken (async/sync); knowledge history shared across users; unauthenticated classic/dashboard/knowledge/voice endpoints and public `static/pdfs`; `admin.js` merge-conflict markers (admin UI can't load on this branch); `DB_PORT` ignored; `apr.write_portal_records` default mismatch; router substring matching ("apr"→"april"); non-thread-safe poster generator; unused `show_coordinator/show_accompanying`; MAX(id)+1 id generation; `SUPERSEDED_DEFAULTS` literal bug; dead `config.py` files, `* - Copy*` files, `backup_app/`, committed `.ica/.rdp`.

## 8. Risks
1. **Data model mismatch** (largest): flat → graph; mitigated by routing through use cases and golden tests.
2. Deno + native canvas → mitigated by rendering in WEB Node.
3. Devanagari in PDFs/posters.
4. Provider switch changes behaviour (Gemini→OpenAI prompts, tool-call format); keep RC on Gemini; eval set from real posters.
5. Re-embedding if OpenAI embeddings chosen.
6. Writes to prod finance data: proposals + human confirm mandatory; feature flag + kill switch.
7. Non-prod mail guard may block expected test emails.
8. SM CLAUDE.md is stale on API patterns, so follow code, not docs.
9. Secrets: Flask `.env`, SM `python/api_app/.env`, `sm/.env` hold real keys. Never commit or copy.

## 9. Decisions needed from you
1. **Data target:** write APRs into SM's Postgres graph (recommended), or keep Flask on the Drupal MySQL during a transition?
2. **"Request for Payment" = SM `InstitutionContributionRequest`?** Need a product owner to confirm.
3. **Extend the RC Assistant** (recommended) vs. a separate APR Assistant route/thread type inside the same shell?
4. **OpenAI scope:** only the APR Assistant (recommended) or replace Gemini everywhere? Poster→draft: reuse SM's Gemini python endpoint first, or go OpenAI vision from day one?
5. **Embeddings/RAG:** keep Gemini 3072-d `ContentIndex` for guides (recommended; no re-embed) or OpenAI?
6. **Voice:** OpenAI STT/TTS (Flask parity) with Sarvam as Indian-language fallback: OK?
7. **Avatar + hands-free voice:** in scope for v1, or follow-up?
8. **Deployment/ownership:** is the SM maintainer expecting a PR into `feature/...` in the SM repo, and is a schema change deploy manifest acceptable?

## 10. Approval gate
On approval (and answers to §9) I will start with Phase 0 spikes and Phase 1 on a new branch in the SM repo, feature-flagged, with golden tests before any tool is wired to production writes. Nothing will be built before that.
