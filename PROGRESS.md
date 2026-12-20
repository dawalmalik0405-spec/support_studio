# Support Studio progress

**Baseline recorded 19 December 2026 · branch main · application revision a5095be**

**Status** - Website Chat verified on separate local origins. Local migration 0009 applied. Restart FastAPI and refresh the dashboard. No public deployment or enabled customer site.

[Audit evidence](SUPPORT_STUDIO_AUDIT.md) · [Scope](PROJECT_SPEC.md) · [Design](ARCHITECTURE.md) · [Checklist](TASKS.md) · [Test cases](TEST_PLAN.md) · [Agent instructions](AGENTS.md)

## Current work and budget

| State | Items |
|---|---|
| Verified complete | T00 audit, T01 baseline, T02 API Hub, WhatsApp ownership repair, T03 tools, T04 Agent Studio, T05 supervisor and T08 website chat for public reads. |
| In progress | T09 read-only routing slice verified ahead of T06. Full channel acceptance remains open. |
| Next recommended | User verification on a local website. Public deployment requires a separate host decision. |
| Pending P0 | T06, T07, remaining T09 and T12–T15. Existing components still need their task-specific acceptance tests. |
| Conditional P1 | T10 dependency suggestions and T11 cards/tables only after P0 is stable. |
| Unscheduled P2 | T16–T20. Login and user identity remain deferred outside the checklist. |

**Planning budget** — About 13 hours remain (rough estimate including gaps) under a continuous 38-hour clock from T01 including gaps. Remaining estimates are 11 P0 and 1.75 conditional P1 hours. Confirm the actual submission clock and rest already taken before allocating conditional work. Keep the four-hour buffer.

## T08 website integration | 20 December 2026

- About 15 minutes active estimated within the 1.75-hour allocation. Authorized website reads ahead of the pending T06 sandbox task. The four-hour buffer leaves insufficient capacity for every remaining estimate on a continuous clock. Reconfirm timing before any release work.
- Added private React setup, preview, snippet, FastAPI website adapter, isolated HTML/CSS/JS widget, deployment ORM and migration 0009. Updated runtime bindings, bounded input parser, private ingress, baseline and dashboard checks, website integration and browser suites and operator docs. No added dependencies.
- Frontend lint and production build passed. Full disposable suite passed 92 with three optional model skips. Final expanded website suite passed five on disposable PostgreSQL including headless Chrome, scoped knowledge, invalid resize messages and a separate test site. Chrome saved settings and generated a snippet. The embedded frame rendered inert markup, performed two actual loopback HTTPS reads and restored history without repeating them. Planner and document retrieval were simulated. No external services or public deployment tested.
- Approved encrypted backup verified and restored in a password-protected disposable cluster. Rehearsed, applied and rechecked migration 0009. All 17 existing tables retained their rows. New table empty. No operator deployment created. Quotas are process-local and iframe storage may be restricted by the browser.
- Separate follow-up noted during review. WhatsApp single-agent save can reference an uninitialized variable when the request still carries supervisor selections. Outside T08.

## WhatsApp filename correction

- About two minutes active against the prior roughly 16-hour estimate. The shared coordinator now resolves a unique trailing-s filename variant within channel grants. Unresolved supported filenames stop before API selection. No settings or database changes.
- Read-only inspection confirmed the reported spelling resolves to the same authorized source as the exact filename. The signed webhook regression failed before the fix and passed afterward. All 14 runtime and WhatsApp tests passed with local inference enabled, fixture retrieval and mocked sends. Live answer quality remains unverified.

## Terminal diagnostics follow-up

- About four minutes active against the previous roughly 16-hour planning estimate. Added shared request logging in studio/terminal.py and app.py, supervisor, knowledge and tool events, webhook queue and acceptance diagnostics and tests. Preserved the operator edit in studio/local_dev.py.
- Backend suite passed 87 with four optional browser and model checks skipped. Two temporary loopback Uvicorn runs with lifespan disabled verified one GET and POST line per request with raw access logging on and off. Synthetic secret markers were absent. Delivery was mocked. No restart of the operator's process or live provider call.

## T05 correction | Named document priority

- About three minutes active against the previous roughly 16-hour estimate. Recent private runs chose API reads despite an exact eligible filename. Added scoped filename resolution before model planning in the shared coordinator and a failing-then-passing runtime regression. No schema change.
- All 14 runtime and WhatsApp tests passed with local inference enabled. A read-only local metadata check matched the question to one knowledge specialist. Retrieval used fixtures. Live document content and answer quality remain unverified.

## T05 correction | Document lookup arguments

- About two minutes within T05 follow-up work. Previous planning estimate remains roughly 16 hours. The shared coordinator ignores extra planner arguments on document routes. API validation remains strict.
- Updated tests/test_runtime.py with attempted query, filename and scope overrides. All 13 runtime and WhatsApp tests passed with local inference enabled and synthetic retrieval. No live Drive file or Meta delivery tested.

## T05 follow-up | Test chat knowledge routing

- About three minutes active. Previous budget estimate remains roughly 16 hours before further elapsed gaps. Updated runtime routes and coordinator, Test chat labels, runtime tests and project guides. No migration. The private supervisor now includes published agents with indexed, assigned files. WhatsApp retains its grant filter.
- Full backend run with local model cases enabled exited successfully. Both focused tests passed, including real local model selection of a knowledge agent over two APIs and simulated retrieval with scoped document IDs. A paused specialist was excluded. Frontend lint and build passed. Browser smoke and live Drive document answers were not verified. Read-only inspection found one published knowledge specialist and one API specialist in the connected workspace.

## T09 WhatsApp document routing follow-up

- About five minutes active within T09. Roughly 16 hours remain on the previous planning estimate. Updated configuration validation, channel grants, coordinator, planner instructions, WhatsApp form, styling, regression tests and documentation. No migration or local configuration change.
- Full SQLite run passed 83 with three optional skips. Extended routing tests passed all three on SQLite and disposable PostgreSQL. Frontend lint and build passed. The planner, document answers and Meta delivery used fixtures. Live document quality and delivery remain unverified. Private chat support followed in the T05 correction above.
- Read-only inspection found two API agents and no published agents with active assigned documents. Document access requires a reviewed selection after publishing.

## T09 WhatsApp supervisor selection | 20 December 2026

- The user approved this read-only slice ahead of T06. Around 15 minutes of active work estimated across interrupted sessions. Keep the four-hour buffer and reassess the deadline before optional work.
- Changed app lifecycle, webhook and configuration handlers, channel adapter, runtime coordinator, ORM, migration 0008, dashboard JSX and CSS, baseline, workspace and channel tests, operator guide and architecture. Existing connections default to single-agent mode.
- Fixed initial discovery, legacy fixture inserts and startup recovery. The restart test now enters the application lifespan so the planner has its worker context. SQLite suite passed 82 with three opt-in Chrome and Qwen cases skipped. All 22 targeted PostgreSQL cases passed across runs including the corrected restart case. Lint and production build passed. Signed fixtures exercised two temporary HTTPS services with a scripted planner and mock sends. No live provider call or application restart.
- Verified the encrypted archive and restored it on a password-protected loopback cluster after correcting subprocess output handling. Rehearsed and applied 0008, compared existing rows across 16 tables, then independently confirmed the version and one eligible agent. No configuration switched.
- T09 remains partial. Interrupted processing and ambiguous sends require review. T06, full channel acceptance and authorized live M03 remain open.

## T05 private AI Supervisor · 20 December 2026

- About 11 minutes active and 15 minutes elapsed within the two-hour allocation. Added runtime catalog, local model adapter, coordinator, routes, models, migration and handoff UI. Updated app registration, shared tool read executor, Test chat, CSS, requirements, runtime, browser and baseline tests and operator documents. HTTPX was already installed. Chose the documented typed coordinator fallback before implementation because LangGraph was unavailable.
- Fixed a model-supplied optional result limit by dropping optional values absent from the question. Stabilized route ordering. Corrected a nested test client call and a browser scenario that could select an unrelated local health tool. Final 83 tests passed on disposable PostgreSQL including Chrome and a temporary Vite build. Frontend lint passed. The existing Google SDK Python version warning remains.
- Real local Qwen made structured decisions for a synthetic search and a two-agent lookup. The first temporary TLS service returned the ID actually used by the second service. Browser model and transport were mocked. Additional ambiguous and unsupported model probes produced imperfect classifications, including a nonmatching input key. Invalid proposals fail closed. Model accuracy is not guaranteed. Answers select projected evidence instead of generating unsupported facts. Only a preceding clarification is reused. Live Tavily, WhatsApp, writes and website routing were not exercised.
- Encrypted a local PostgreSQL archive under ignored `data/backups/`, verified decryption, restored to a disposable cluster, rehearsed and applied 0007 locally with approval. Existing managed row counts were unchanged. No agent or tool configuration was changed. No application restart. T06 awaits approval.

## T04 Agent Studio · 20 December 2026

- Approximately 10 minutes active, 12 minutes elapsed within the 1.5 hour allocation. Added agent service, routes, migration 0006, React editor and styles. Updated app and dashboard integration, ORM, import tags, RAG source filtering, agent tests, dashboard smoke test, baseline check and documentation.
- Verified generated and custom drafts, permissions, immutable snapshots, current publication discovery, pause and republish, stale and foreign denials, and scoped knowledge. Existing direct WhatsApp connections keep the legacy knowledge path until edited or rebound. Saving a Studio draft stops new channel replies until published.
- Chrome initially captured a blank document before any API call. The isolated test now waits for bootstrap before advancing virtual time. All 76 tests passed on disposable PostgreSQL with Chrome and temporary Vite build. Frontend lint passed. Existing Google SDK Python support warning persists. Retrieval used synthetic documents and mocked dense search. Channel generation and provider delivery were not tested live.
- With approval, encrypted a PostgreSQL archive in ignored `data/backups/`, verified decryption, restored to a disposable cluster and rehearsed the upgrade. Applied 0006 locally with unchanged counts in pre-existing managed tables. Read-only catalog inspection found no automatic grants or publications. No application restart. T05 awaits approval.

## T03 methods · 20 December 2026

- Final disposable PostgreSQL suite passed all 70 tests including Chrome with a temporary Vite build and mocked browser transport. Local HTTPS verified request delivery independently. Frontend lint passed. Existing Google SDK Python support warning remains.
- About 10 minutes elapsed including isolated checks. Updated Tools JSX, read policy, tool service, routes, transport, dashboard and tools tests, operator and design documentation. Included the verified Tavily example. Reused the encrypted credential store. No application database changes.
- Added a reviewed Search POST with a bounded JSON body, bearer configuration and generated fields. Create, replace, patch and delete remain validation-only per operator choice. No upstream calls during previews. No live provider or agent delivery tested.
- Windows blocked disposable PostgreSQL setup in the restricted shell. Isolated runs outside it succeeded. Chrome intermittently produced a blank page during the existing library flow. Increased its time budget and disabled GPU rendering. Standalone browser checks passed on SQLite and PostgreSQL. T04 remains next pending approval.

## Response detection · 20 December 2026

- About 4 minutes active and elapsed. Updated Tools JSX, tool service and routes, added `studio/tools/detection.py` and extended dashboard and tool tests and documentation. No migration or restart.
- All 65 tests passed on disposable PostgreSQL with Chrome and local HTTP and HTTPS fixtures. Browser transport was mocked. Frontend lint passed. Existing Google SDK Python support warning remains.
- Independently ran detection and retesting against the operator’s actual local health endpoint using the downloaded specification in memory. Confirmed the status string contract only in that disposable copy. No operator settings changed. Review field names and requiredness before saving. T04 remains pending.

## Connection options · 20 December 2026

- Approximately 9 minutes active and elapsed. The approved early T16 subset covers OpenAPI 3.1 files. URL import, manual REST and Swagger 2 remain pending. Updated API Hub and Tools JSX, importer, models, policy, transport, tool service and routes, development launcher, migration, tests and docs.
- Parsed the operator's downloaded specification offline, then saved it in disposable memory. Nine tools were generated. Five GETs needed output schemas. With the reviewed status schema, only the health path qualified for default development testing. The user's backend was not contacted. No persistent import was made.
- Frontend lint passed. All 63 tests passed on disposable PostgreSQL with Chrome, temporary HTTP and HTTPS fixtures and mocked browser transport. Confirmed header restrictions, encrypted credential handling, disabled-by-default local access and output validation. The existing Google SDK Python support warning remains.
- Backed up the local database to an encrypted archive under ignored `data/backups/`, restored to a disposable cluster, rehearsed and applied 0005 with authorization. Verified existing tool data and all managed tables. No live app startup. T04 remains pending.

## Saved API deletion · 19 December 2026

- Added a confirmed, revision-specific delete action in ApiHub JSX/CSS and a transactional endpoint in `studio/api_hub/routes.py`. Updated the dashboard and tool tests and project documentation. No schema migration or changes to operator data.
- All 60 tests passed on disposable PostgreSQL with headless Chrome and a temporary Vite build. Frontend lint passed. Verified cancel, delete, workspace isolation, credential cleanup and reimport. The existing Google SDK support warning remains.
- About 3 minutes active and elapsed. Approximately 32 h 50 min remain on the assumed continuous 38-hour clock including gaps. T04 remains next pending approval.

## T03 dashboard follow-up · 19 December 2026

- Added one-time connection and disconnect in `frontend/src/features/Tools.jsx` and `ApiHub.css`, with atomic workspace-scoped binding in `studio/tools/routes.py` and `service.py`. Dashboard GET testing works while the switch remains off. No schema, local data or provider changes.
- Updated dashboard and tools tests and operator documentation. First Chrome run blocked a mock response that echoed the synthetic credential. Separated fixture values without weakening redaction. Final run passed all 59 tests using disposable PostgreSQL, Chrome and two temporary HTTPS services. Frontend lint passed. The existing Google Python support warning remains.
- Roughly 6 minutes active and elapsed within T03. About 33 hours remain on the assumed continuous clock including gaps. Scheduled P0 and conditional P1 estimates remain 16.25 and 1.75 hours. T04 is next, pending approval.

## T03 verification · 19 December 2026

- Added the versioned compiler, application controls, operator approval CLI, encrypted tool credential references, read policy and TLS transport. Updated app registration, API Hub imports, ORM, migration 0004, frontend tools, requirements, fixtures, tests and operator guidance. Pinned already-installed h11 for direct TLS connections.
- Two runs passed all 58 tests on disposable PostgreSQL with Chrome and a temporary Vite build. Lint passed. Chrome saved an import, reloaded, toggled a fixture-approved GET on and off, then confirmed deletion. Isolated test servers verified bearer and API-key GETs over TLS with path and query arguments. Test wiring supplied loopback sockets and synthetic DNS. Denials, timeouts, changed DNS answers, redirects, response validation, stale revisions and workspace isolation were checked. No external application, Meta, Google or hosted model was contacted.
- Created a local encrypted backup in ignored `data/backups/`, restored it into a disposable cluster and rehearsed migration 0004. Applied the authorized migration to the local database after checking the catalog matched. Verified three disabled unbound tools, zero credentials and all managed table probes after commit. No application restart. Existing Google SDK support warning remains.
- No third-party endpoint is authorized or verified. The samples are fictional. Per-agent permissions, write approvals and deployment network controls remain separate gates.

## WhatsApp ownership repair · 19 December 2026

- The operator selected the newer dashboard workspace. Created an encrypted local custom-format PostgreSQL backup under ignored `data/backups/` using the existing Fernet key. Keep the original key available separately. The first temporary cluster startup timed out on Windows output capture. Stopped that cluster, corrected output handling and successfully rehearsed twice on restored copies.
- In a single local transaction, compared both records with the backup, removed only the older connection, aligned the missing agents status default, ran checked baseline adoption and applied 0002 and 0003. Retained both agents and workspaces, sources, documents, Drive data, older unmanaged tables and the selected connection unchanged. Separate read-only verification found one binding, the correct agent, a unique phone index and eight queryable managed tables.
- Updated `app.py`, ORM index, `studio/scope.py`, baseline comparison, migration 0003, workspace and baseline tests and project docs. SQLite passed 46 with Chrome skipped. Disposable PostgreSQL and Chrome passed 47. Signed fixture dispatch used a mock. No live Meta send, production server restart or RAG reconciliation. The existing Google SDK support warning remains.

## T02 verification · 19 December 2026

- Updated `app.py`, `studio/api_hub/`, `studio/models.py`, Alembic environment and revision 0002, Python requirements, React App and ApiHub JSX/CSS, example files, baseline, dashboard and API Hub tests, and project guidance. PyYAML was already installed and is now pinned directly.
- Executed the two examples locally. Library produced GET and PUT and meeting rooms produced GET. Initial SQLite run passed 43 with Chrome skipped. Initial PostgreSQL and Chrome run passed 44. Added a regression for inherited metadata multiplying output size, bounded canonical encoding and guarded the initial catalog load.
- Final SQLite suite passed 44 with the opt-in browser skipped. Disposable PostgreSQL with real migrations, temporary Vite build, loopback Uvicorn and headless Chrome passed all 45. Frontend lint passed. The existing Google SDK Python support warning remains. I01, I02 and S01 include workspace denial, duplicate imports, version history, malformed files and local references. Chrome saved and reopened the library revision. Provider and model services were simulated. No production restart or provider calls.
- Catalog outage was simulated. The seven-table application database still needs authorized conflict resolution before migration. Full readiness and saved APIs require revision 0002. Preview needs only the existing workspace. No tool execution or host approval is included.

## T01 verification · 19 December 2026

- **Changes** — `studio/scope.py`, `app.py` and the React entry point now bootstrap explicitly and reuse the existing signed cookie. Ordinary GETs no longer create companies or import legacy WhatsApp settings. Protected management writes require the dashboard origin. Foreign agent bindings fail closed. Picker responses disable caching. `rag/managers/` and `rag/services/rag_service.py` now handle model process exits, partial startup cleanup and private readiness with schema probes.
- **Storage** — `data_connection/db_models.py`, `alembic.ini` and `migrations/` replace import-time DDL with a frozen baseline. Fresh setup, rerun, explicit legacy adoption, preservation of extra columns and refusal of partial or conflicting data were tested. Resolved SQLite UUID reflection failures by using SQLAlchemy's portable type. PostgreSQL still uses native UUIDs. The active database remains unversioned unless separately adopted. Existing duplicate phone bindings must be reconciled before adopting this baseline there.
- **Checks** — Installed Alembic and pytest with their dependencies in the existing virtual environment. Declared the existing session dependency. `pip check`, frontend lint and a Vite production build with environment loading disabled passed. Reviewed offline migration SQL. `python -m pytest -q` gave 18 passes and one opt-in browser skip. With PostgreSQL 18 and headless Chrome enabled, all 19 tests passed. The Google client library emitted one Python 3.11 future support warning.
- **Evidence boundaries** — Real loopback Uvicorn, disposable PostgreSQL and a fresh Chrome profile verified two dashboard loads, the first request order, cookie reuse and exactly one workspace. B01, S01, S03 and D01 cover current resources. Failure, cleanup and provider cases used controlled substitutes. Both already-running local llama.cpp health endpoints returned 200. Tokenization and grounding remain T07 gates. No live provider calls, external messages, application restart, index changes or cloud actions were performed for T01.
- **Preflight** — The operator confirmed WhatsApp was working before T01. Duplicate routing remains open for T09. No live delivery was re-tested. Google access, two approved demo services and an authorized deployment target remain unverified. Docker CLI was unavailable. A pip dry run resolved LangGraph 1.3.5 with the pinned requirements. It was not installed or executed. Local models remain the current runtime.
- **Handoff** — Restart the local API with the README command before refreshing the updated dashboard. Keep the existing browser profile and cookie. Rehearse migration only on disposable storage. The original running backend was left intact.

## What the audit established

The 37 tracked files include 22 Python modules, a React/Vite SPA with four views, a FastAPI application with 19 operations and seven SQLAlchemy models. PostgreSQL stores workspace and integration metadata. A SQLite registry, persistent Chroma collection, in-memory BM25 and local Qwen models support RAG. Five pre-existing untracked frontend assets were preserved. No application source changes were detected between the audit and documentation pass.

| Check actually run | Result | Evidence boundary |
|---|---|---|
| Python compilation and dependencies | 22 modules compiled, 20 direct pins matched, pip check passed | Existing environment only. No fresh install. |
| Existing tests | unittest discovery found zero. No frontend test script, pytest installation or tracked CI suite at audit time. | No automated product coverage claim. |
| Frontend | ESLint passed, Vite built in memory and served the root and source modules with HTTP 200 | Environment injection disabled. No actual browser walkthrough. |
| Database | Local PostgreSQL read-only metadata checks passed. All seven modeled tables and expected columns present. | Three extra nullable WhatsApp columns on agents. No row-level security on these tables. No business records inspected. |
| Startup | ASGI lifespan and both model processes started in about 74 seconds including imports. Root and OpenAPI returned 200. | Temporary source copy, read-only PostgreSQL import, disposable index. No public server or existing index test. |
| Agent and session operations | Creation, update, source listing, empty-chat validation and foreign-workspace denial observed | Disposable SQLite sessions. Null agent name update returned 500. |
| Local model and parsing | Short generated answer, direct 1,024-dimensional embedding, native PDF and DOCX extraction passed | Real local inference. No proof of end-to-end answer quality. |
| Application embedding | **Failed offline** on uncached tiktoken data for both query and document paths. Synthetic Drive indexing returned 500. | The direct embedding server worked independently. A warm cache was not tested. |
| Fixture ingestion | One TXT indexed, unchanged sync skipped and other-agent lookup empty | Fake Drive transport and synthetic vectors, real registry, Chroma and BM25. |
| WhatsApp fixtures | Encrypted storage, saved flags and known-phone unsigned rejection observed. Signed synthetic batch accepted. | Outbound delivery mocked. Multi-workspace selection and replay defects reproduced. |

No live Google or Meta API exchange, provider mutation, paid provisioning, external message or cloud deployment was performed. The ad hoc audit checks are documented evidence, not a committed test suite.

## Open defects and security concerns

| Finding | Evidence and release impact | Owner task |
|---|---|---|
| Local management boundary | T01 fixed company creation on reads. A signed session cannot establish operator identity. Restrict public ingress to approved paths. | T13 |
| Existing data and startup | Local adoption completed. Normal RAG startup still reconciles local uploads. | T07 |
| Invalid updates | Explicit null name produced 500. The UI lacks an editor and an enforced publish lifecycle. | T04 |
| Offline retrieval and stale content | Unavailable files stayed searchable. Empty replacements reported success while old text remained. Repetition produced duplicate chunk IDs. A parent and nested root recorded only one membership. | T07 |
| Knowledge isolation | Shared vector collection, global CLI, process-local caches and incomplete source connection binding. Blank-image OCR returned no text. | T07 |
| WhatsApp routing | Exclusive phone ownership enforced and mixed batches rejected. Independent challenges and durable replay claims verified. Mixed phone batches are rejected. | T09 |
| Transport and logging | T03 bounds tool GETs. Existing provider routes still need logging review and deployment egress restrictions remain open. | T06, T12, T13 |
| Deployment | No container or CI configuration. Docker and Podman were not available on PATH. Fixed-port Windows model binaries require a hosting decision. | T01, T13 |

## Reuse and architecture decisions

- Keep the React shell, CSS, avatar, file scanning, hashing, chunking, prompt loading, parsing and ranking where regression tests pass. Adapt API routes, ORM models, OAuth, source reconciliation, vector management, inference and WhatsApp transport.
- Build API import, tool bindings, grants, scoped execution, supervisor, approvals, deployments, conversation persistence, durable jobs, telemetry and widget inside a modular monolith. These are proposed components.
- **Latest scope decision** — No user login, account system or verified end-user context now. Keep operator access private and public capabilities narrowly restricted. Continue provider credential handling, signed sessions, source authorization, webhook verification and server-side workspace checks. This supersedes the historical audit's identity-gateway assumption and earlier time allocation.
- Prefer a bounded LangGraph supervisor after compatibility checks. Existing Qwen and LangChain integrations are the local starting point. No NVIDIA Nemotron integration was found. Do not depend on hosted inference without permission.
- Prioritize one end-to-end workflow repeated against two real demo applications. Approval applies only to an authorized, harmless sandbox effect. Do not expose consequential actions to anonymous visitors.

## External blockers and decisions

1. **Scope** — T05 is complete. T06 needs separate approval.
2. **Clock and capacity** are assumed. Confirm remaining elapsed time when starting. Drop conditional work before sacrificing release checks.
3. **Two demo applications** need controlled, reachable API specifications and permission to run safe requests. Library catalog and facilities scheduling are proposed examples. Their availability has not been verified.
4. **Provider acceptance** needs an approved Google test account, Meta test phone and recipient, callback and permission for live exchanges. Real deliveries and external effects need explicit authorization.
5. **Deployment** needs an authorized host, HTTPS and a compatible model runtime. No AWS provisioning or paid service use is authorized. Without a suitable target, deployment stays blocked.
6. **Model choice** defaults to the existing local path. A hosted provider, permission to transmit data or a material orchestration change requires a recorded decision.

## Change log and handoff

| Date | Work | Result |
|---|---|---|
| 2026-12-19 | T00 audit | Added SUPPORT_STUDIO_AUDIT.md. Recorded verified behavior, failures and limits. |
| 2026-12-19 | Documentation setup | Added AGENTS.md, PROJECT_SPEC.md, ARCHITECTURE.md, TASKS.md, PROGRESS.md and TEST_PLAN.md. No implementation, installation, deployment or commit. |
| 2026-12-19 | T01 | Verified isolated startup, readiness, scoped workspace bootstrap, additive migration baseline and tests. Updated operator guidance, architecture and verification plan. |
| 2026-12-19 | T02 | Verified bounded OpenAPI upload, preview and isolated revision storage. Updated the migration, test plan and operator walkthrough. |
| 2026-12-19 | T02 follow-up | Reconciled phone ownership and migrated the local database after restoration rehearsal. |
| 2026-12-19 | T03 | Verified tool management, approved GETs on temporary HTTPS applications and local migration. |

**After each implementation attempt** update this document and TASKS.md. Append task ID, date, actual elapsed and active hours, files changed, executed checks, observed results, evidence type, remaining blockers, next task and revised budget. Preserve failed or skipped results until superseded by a specific verified run. Record the commit only when authorized and created.
