# Support Studio repository audit

**19 December 2026 · main · a5095be · 38-hour MVP decision**

**Decision** — Keep the current application as the base for a restricted pilot. The frontend and API started in isolation, and both local model servers produced output. End-to-end document answering through the application remains unverified. A cold offline index failed before reaching the embedding server. Public multi-tenant use also has release blockers in identity, document access and message routing.

The 38-hour plan at the end assumes one engineer, an existing Windows host, an available identity provider or private access gateway, and one approved data source and channel. It covers a narrow read-only assistant. A general platform with arbitrary integrations and autonomous actions needs a separate scope.

## 1. Audit boundaries and evidence

Reviewed all 37 tracked files at the cited revision, with the npm lockfile used for version and dependency metadata. The application has 22 Python modules. Five pre-existing untracked frontend assets were inventoried. Generated data, model weights, runtime binaries, dependency trees, virtual environments and build output were excluded from source review. Existing installed tools, packages and local models were used for checks. No package installation, application edits, live provider calls, outbound messages, database resets, data migrations or real customer records were needed.

- **Verified** means a check ran on this machine. A fixture result applies to the tested inputs and substituted services only.
- **Source finding** means the behavior follows from the code. It does not certify a provider, browser flow, deployment or production workload.
- **Recommendation** means proposed work. No upgrade has been implemented.

### Runtime checks

| Check | Result and limits |
|---|---|
| Repository and dependencies | Python 3.11.1 and Node 24.5.0. All 22 Python files compiled in memory. All 20 declared Python pins matched installed distributions. `pip check` passed. |
| Existing tests | `python -B -m unittest discover -s .` discovered zero tests. No tracked test suite, frontend test script or CI workflow. Pytest was absent. `rag/main.py` is an interactive CLI. The following smoke checks were ad hoc. |
| Frontend | `npm run lint` exited 0. Vite built three outputs in memory and served HTTP 200 for the root, entry module, App and CSS. Environment injection was disabled for the build and serve checks. No browser interaction, visual regression or real Picker test. |
| PostgreSQL | Read-only connection and catalog inspection passed. Seven expected tables and all modeled columns were present. No modeled nullability mismatches. Three additional nullable WhatsApp columns exist on `agents`. None of the seven tables had row-level security enabled. No business rows were inspected. |
| Backend startup | A temporary source copy used the real local model binaries and weights, read-only local PostgreSQL for import and disposable RAG storage. FastAPI TestClient completed the ASGI lifespan in about 74 seconds including imports. Root and OpenAPI returned 200. Both model processes shut down. This did not exercise a public Uvicorn listener or the original index. |
| API with disposable SQL storage | SQLite replaced application session factories for request tests. Agent list, creation, update and source listing succeeded. Empty chat returned 400 and unconnected Picker returned 401. Another cookie session saw zero agents and received 404 for the first session's sources and assignment. Null name update returned 500. No live data was changed. |
| Local inference | The chat manager streamed a nonempty short answer. A direct loopback embedding request returned HTTP 200 and a 1,024-dimensional vector. Neither result establishes answer quality. |
| Real application embedding path | **Failed offline.** Both query and document calls entered LangChain's token-length handling and attempted to obtain the tiktoken `cl100k_base` resource. External access was blocked. Indexing synthetic Drive text returned 500. A warm cache or networked environment may behave differently. |
| Parsing and retrieval | Native PDF and DOCX fixtures yielded expected text. A blank PNG returned no OCR text. With a fake Drive client and synthetic embeddings, real parsing, SQLite registry, Chroma and BM25 indexed one TXT file, skipped its unchanged resync and returned its chunk for the correct agent only. No real Drive access or semantic accuracy test. |
| WhatsApp | Disposable configuration, encrypted storage, saved flags, handshake and signature checks ran with synthetic secrets. Unsigned input for a known phone returned 401. A signed fixture returned 200. Outbound delivery and answer generation were mocked. Multi-workspace and retry failures are detailed below. |

**Still unverified** — Fresh installation, existing-index integrity, authenticated Google consent, Picker folder coverage, token renewal, real Meta handshake and delivery, browser-to-API behavior, actual end-to-end grounding, concurrent load, cloud deployment and backup recovery. No external vulnerability database or penetration test was used.

## 2. Repository and technology

```text
app.py                         FastAPI lifecycle, schemas, routes, workspace and integration logic
data_connection/
  db.py, db_models.py          SQLAlchemy engine, sessions, seven ORM models
  google_drive.py              OAuth, credentials, Drive client and listing
  secret_encryption.py         Fernet helpers used by WhatsApp
frontend/
  index.html, src/main.jsx     Vite entry, React StrictMode mount
  src/App.jsx                  Four views, forms, requests, local state and AgentAvatar
  src/App.css, src/index.css   Layout, responsive CSS, typography
  package*.json, *.config.js   npm dependencies and lock, Vite, ESLint
rag/
  main.py                      Interactive global CLI
  services/rag_service.py      Model lifecycle, indexing and per-agent retrieval
  document_parsing/            Scanner, PDF/DOCX/TXT/OCR parser, local and Drive ingestion
  managers/                    SQLite registry, Chroma, embedding and chat servers
  chunking.py, retriever.py    Recursive splitting and hybrid ranking
  rag_pipeline.py              Context, sources and model invocation
  prompt_manager.py, prompts/  Prompt loading and rag_answer.md
  query_router.py              Inactive classifier
  utils/file_fingerprint.py    Streaming file hash
README.md, requirements.txt    Windows instructions and pinned Python dependencies
```

### Frontend

React and React DOM 19.3.1, Vite 8.3.4 and ESLint 10.13.0 are resolved in the lockfile. JavaScript and JSX use hooks, native credentialed fetch, conditional rendering and plain CSS. No router, shared API client, external state store or component library. The 724-line `frontend/src/App.jsx` contains `App` and `AgentAvatar`. Responsive rules target 800 and 560 pixels. Google Fonts and the Google API script add network dependencies. The HTML references an untracked favicon.

| View | Current behavior from source | Gaps |
|---|---|---|
| Dashboard | Agent and document counts, selected-agent details, shortcuts and onboarding checklist | One source request per agent. Failed requests look like zero documents. Saved configuration is displayed as connection readiness. |
| Agents | Sidebar, suggestions, per-agent message bubbles, source chips and clear chat | History lives in component memory. Only the current message reaches the API. Sending and error state are shared across agents. |
| Knowledge | Draft creation, tone and instructions, deletion, Drive connect, multi-select, indexing, sync and source removal | Agent PATCH has no editor. No publish transition or disconnect. Pending file selection survives agent changes. Older fetches can overwrite newer source lists. |
| WhatsApp | Choose an agent, store phone ID and masked secret inputs, retain or replace saved secrets | No ownership check, connection test, delivery status, onboarding or disconnect. |

The navigation is state-based. Reloading returns to Dashboard. Initial status, agents and WhatsApp requests can race before the browser receives a workspace cookie. See `App.jsx:68–185,265–389,391–470,473–724`.

### Backend and complete application API

FastAPI 0.141.1, Uvicorn 0.54.0, Starlette sessions, Pydantic request models, synchronous SQLAlchemy 2.1.5 and psycopg 3.3.6. The 1,057-line `app.py` mixes HTTP, SQL, workspace provisioning, integration state, reconciliation and dispatch. The async webhook performs synchronous database work. The lifespan starts an in-process RAG service. OpenAPI confirmed 19 application operations, excluding framework documentation routes.

| Methods and paths | Responsibility | Source |
|---|---|---|
| GET `/` | Static message, no dependency checks | app.py:76 |
| GET `/google/login`, `/google/callback` | Start OAuth, validate state, exchange code, store credential | 81–167 |
| GET `/google/status`, `/google/files`, `/google/picker-token` | Saved status, paged listing, short-lived Picker access | 170–265 |
| POST `/google/index` | Synchronous selection ingestion and SQL reconciliation | 489–645 |
| GET, POST `/agents` | List and create drafts | 367–398 |
| PATCH, DELETE `/agents/{agent_id}` | Update fields or remove agent, index and related configuration | 401–486 |
| GET `/agents/{agent_id}/sources` | List roots, discovered files and sync state | 648–676 |
| POST `/agents/{agent_id}/sources/sync` | Manually rescan selected roots | 679–699 |
| DELETE `/agents/{agent_id}/sources/{drive_item_id}` | Remove a selection and reconcile remaining folder membership | 702–768 |
| POST `/agents/{agent_id}/chat` | Return a buffered answer and retrieved source metadata | 771–793 |
| GET, PUT `/whatsapp/config` | Read flags, optionally import legacy settings, save or rotate credentials | 796–900 |
| GET, POST `/whatsapp/webhook` | Subscription challenge and signed inbound events | 973–1057 |

### Data model and migrations

`data_connection/db_models.py:23–301` uses UUID primary keys and timestamps. The relationship graph is as follows.

- `companies` owns multiple `agents` and potentially multiple `drive_connections`. Drive handlers assume a single connection but SQL does not enforce it.
- `drive_connections` owns `connected_folders`. Each `documents` row references a company and folder with uniqueness on company and Drive file. These last two tables are outside the active indexing flow.
- `agents` owns `agent_drive_sources` with cascading deletion, uniqueness on agent and Drive item, a primary root and JSON root list, modification version, hash and status. No source-to-connection foreign key identifies the authorizing Drive account.
- `whatsapp_connections` references a company and an agent with cascade rules. Company is unique. Phone ID is not unique, and the two foreign keys do not guarantee that the agent belongs to that company.
- A separate SQLite `documents` registry stores document ID, path, fingerprint and indexing time. Chroma persists text, vectors and metadata. There is no shared transaction across these stores.
- Import runs `Base.metadata.create_all`. No Alembic, version history, backfill or rollback scripts. The extra PostgreSQL columns are `whatsapp_business_account_id`, `whatsapp_phone_number_id` and `whatsapp_phone_number`. Their purpose and contents were not assumed. Baseline the existing schema and reconcile it additively before changing constraints.

No user, membership, role, conversation, message, delivery, job, run, tool grant or audit-event models were found.

## 3. Connectors, retrieval and models

**Drive** — The Google OAuth client requests offline consent with the `drive.file` scope. The callback checks browser session and state before exchanging the code. Refresh credentials are Fernet-encrypted and rotation is handled on selected paths. Picker receives a short-lived access credential. Listing supports pagination. The recursive ingestion path fetches metadata, expands folders, compares modification times and SHA-256 fingerprints, downloads bytes to temporary files and records source membership. Sync is manual. Status reads saved state without testing current access.

**Coverage** — PDF text with per-page OCR fallback, DOCX paragraphs, UTF-8 TXT, PNG and JPEG. No native Google Docs, Sheets or Slides export, spreadsheets, URL crawler, business-database connector, general REST connector or provider registry. Folder visibility under the granted scope requires a real provider test. The local filesystem scanner reads `rag/uploads` at startup. Its documents lack agent metadata, so they are for the global path and do not populate an agent through the UI. No upload API was found.

**RAG path** — `rag/document_parsing/` → `chunking.py` → `managers/vector_store.py` → `retriever.py` → `rag_pipeline.py`.

1. Recursive text splitting uses 1,000 characters with 200 overlap. Drive document IDs include the agent and file. Chunks use a hash of document, filename, page, item index and text.
2. LangChain OpenAIEmbeddings points to local llama.cpp serving Qwen3-Embedding-0.6B Q8_0. Queries add a retrieval instruction. Chroma 1.5.9, through langchain-chroma 1.1.0, uses one persistent `rag_documents` collection.
3. Per-agent retrieval loads matching text for in-memory BM25 and filters dense search by agent ID. Each side contributes up to 30 candidates. Weighted reciprocal-rank fusion assigns 40% to dense and 60% to BM25. Browser chat uses up to eight chunks and WhatsApp four.
4. Qwen3-4B Q4_K_M runs through a second local llama.cpp server with an 8,192-token context. The prompt combines grounding instructions, tone, agent instructions, context and current question. The manager parses streaming events. HTTP chat joins them into one response. The source list represents retrieved candidates, with no verification that the model used or cited them.
5. LangChain Core, splitters, Chroma and OpenAI-compatible clients support a handwritten RAG pipeline. No hosted OpenAI call is required by design. There is no active planning loop, tool catalog, function execution, permission policy, durable memory or workflow engine. An agent is a configured retrieval assistant. Routing defaults to RAG. The unused query router and overview refer to two absent prompt files.

**WhatsApp** — One saved connection per company maps a Meta phone ID to one agent. The Cloud API flow verifies a challenge, checks an HMAC-SHA256 signature for recognized phones, accepts inbound text, launches FastAPI BackgroundTasks, uses the same RAG path and posts a text reply through Graph API. Replies are capped at 300 generated tokens and truncated to 4,096 characters. The README documents a test number and temporary credentials. No production signup, media support, delivery tracking, durable retry, idempotency or dead-letter handling. A send exception is logged after acknowledgment.

## 4. Release blockers and defects

### Highest priority before connecting customers

| Finding and evidence | Consequence | Recommended change |
|---|---|---|
| **Workspace identity.** A signed session supplies a workspace UUID. Missing cookies create a company, including on GET. Three independent cookie-less initial GETs created three companies in disposable storage. `app.py:61–74,299–315,472–486` | Signed cookies and company filters offer some separation. No user authentication, membership, roles, recovery or revocation. New sessions can lose access to earlier workspaces. Concurrent first requests can create orphans. | Require authenticated identity, resolve one authorized workspace before other requests, enforce membership on each resource and test denial across tenants. Use secure cookies, explicit protection on state-changing requests and restricted origins. |
| **Stale knowledge.** A synthetic unavailable file remained retrievable. A later empty version reported one indexed file while old text still appeared. `app.py:580–603`, `rag/managers/vector_store.py:36–38`, `ingestion_pipeline.py:134–151` | Revoked or obsolete information may still reach web or WhatsApp users. The index has no current source-authorization check. | Exclude unavailable and invalid versions immediately in both retrieval paths. Separate transient errors from confirmed revocation. Track the last valid version, quarantine uncertain data and reconcile storage before reporting success. |
| **WhatsApp ownership and routing.** Verified that saving B changed A's challenge from 200 to 403, two companies could store the same phone ID, and a signed two-phone fixture routed both messages to one agent. `app.py:846–900,937–945,973–1057` | The latest global configuration determines verification. First-phone selection determines the entire batch. A multi-tenant deployment can misroute messages and answers. Actual provider batch behavior was not tested. | Bind subscriptions to verified provider accounts, enforce unique routing and company/agent consistency, validate each change against the authorized account and reject ambiguous events. Restrict pilots to one verified mapping until fixed. |
| **Offline indexing.** The same uncached tokenizer path blocked document and query embeddings. `rag/managers/embeddings_manager.py:21–25,72–82` | Healthy model processes do not guarantee working retrieval. A cold offline demo can fail immediately. | Validate a local, model-compatible embedding client or package required tokenizer assets. Prove indexing and querying on a cold machine. Version the embedding configuration and check index compatibility before any reindex. |
| **Public exposure.** HTTP redirects and CORS are fixed to local development. Session Secure is disabled. OAuth insecure transport is enabled globally. OAuth flows live in an unbounded process dictionary. `data_connection/google_drive.py:9–20,37–68`, `app.py:61–74,157–166` | A tunnel forwarding the whole API can expose management operations. OAuth state is lost at restart or across workers. | Publish only required webhook routes, configure HTTPS origins and callbacks, expire one-use OAuth state and keep management access private pending authentication. |

### Other reproduced failures

- **Repeated content** produced five chunks and only two distinct IDs. Chroma raised `DuplicateIDError` during a synthetic update. The sync deletes old IDs before adding new ones. A failed replacement can leave an incomplete index. Include stable position information or deduplicate within each version and publish only after successful writes. See `vector_store.py:23–85`.
- **Overlapping selections** of a parent and nested folder recorded just one membership for their shared file. The visited set is global across roots. Partial additions can also overwrite earlier memberships or direct selection state. Removing one root can then remove a still-authorized file. See `google_drive_ingest.py:39–95` and `app.py:525–603`.
- **Webhook redelivery** of the same two-message fixture increased mock sends from two to four. Persist provider message IDs and job state before acknowledgment. Use bounded retries and a failure queue.
- **Null updates** returned 500 for an explicitly null agent name. Optional PATCH fields accept nulls that SQL rejects. Enforce nullability, length, allowed fields and request-size limits. See `app.py:282–288,458–469`.
- **Empty OCR** returned no text for a blank image. The image and scanned-page normalizers join the result without a missing-text guard. Recognize empty output explicitly. See `documentProcessor.py:28–37,71–75` and `google_drive_ingest.py:148–150`.

### Additional source findings

- SQL, SQLite, Chroma and in-memory retrievers can diverge on failure or concurrent sync. A matching registry fingerprint may skip rebuilding missing vectors. One unsupported file can suppress stale-child cleanup for every folder in a batch. An inaccessible root is marked unavailable without quarantining descendants. Sync needs per-root completeness and recovery checks.
- The global CLI and startup retriever load all documents. No global search route was found in the HTTP API. Keep these paths separate from tenant requests. Agent-only metadata and cache keys lack a second workspace boundary. Global and per-agent BM25 copies grow in memory, with no cache limit or cross-worker invalidation.
- Startup can write schema, initialize OCR, index changed uploads and remove missing local documents. Fixed model ports, suppressed subprocess diagnostics, no ownership check on the health response and cleanup only after successful startup complicate crash recovery and worker scaling. Keep a single process for the pilot and separate model serving before adding workers.
- No enforced publish lifecycle. A draft can be assigned to WhatsApp. No per-sender entitlement check limits which customer can receive indexed material. Treat every document on an exposed agent as potentially visible to its audience.
- The system prompt requests grounding. There is no minimum relevance score, context budget check, enforced abstention or citation validation. Retrieved documents and user input are untrusted. Do not give a future model direct authority to execute integrations. Require tool-specific authorization and human confirmation for consequential actions.
- No app-level rate limits, ingestion size/page/depth budgets or per-workspace quotas were found. Recursive downloads, OCR and synchronous generation can occupy workers and memory. Connections and SQL sessions may remain open across long operations.
- Google and WhatsApp use the same Fernet key, with duplicate encryption helpers and no rotation version. Raw provider exceptions can reach logs or indexing responses. Protect the Picker endpoint from caching, restrict public browser keys, redact logs, and protect stored text, SQL data, backups and keys separately. No claim is made about host disk encryption.
- `GET /whatsapp/config` may import legacy settings and commit. OAuth reconnect can replace the account without invalidating old knowledge. Avoid configuration writes on reads and bind source lifecycle to a specific provider connection.

## 5. Configuration, deployment and reproducibility

| Area | Requirements and state |
|---|---|
| Backend | Python 3.11, PostgreSQL, psycopg binary, python-dotenv, FastAPI, Uvicorn, SQLAlchemy, Google auth/OAuth and Drive clients, cryptography and requests. Root settings are `DATABASE_URI`, `SESSION_SECRET`, `GOOGLE_TOKEN_ENCRYPTION_KEY`, `Client_ID` and `Client_secret`. Required names were present and nonempty. Fernet format was accepted. Provider validity was not checked. |
| Frontend | Node and npm, React, Vite and ESLint. `VITE_API_BASE_URL`, `VITE_GOOGLE_API_KEY` and `VITE_GOOGLE_APP_ID` were present. Browser settings are public at build time. Configure OAuth consent, Drive and Picker APIs, matched callback/origin and key restrictions. |
| WhatsApp | Normally configured through the UI. Optional legacy names are `WHATSAPP_AGENT_ID`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, `META_APP_SECRET` and `WHATSAPP_WEBHOOK_VERIFY_TOKEN`. `WHATSAPP_GRAPH_API_VERSION` selects the Graph version. A public HTTPS callback and provider setup are required. |
| RAG | PyMuPDF, python-docx, RapidOCR, ONNX Runtime, LangChain, Chroma and rank-bm25. Local Windows llama.cpp executable, DLLs and both GGUFs were available here. The weights total about 3.14 GB on disk and are excluded from Git. Chroma, registry and uploads need persistent storage. |
| Reproducibility | Python direct versions are pinned, with no full lock. SessionMiddleware needs `itsdangerous`, installed here but absent from the declared dependency closure checked on this machine. Make it explicit and verify a fresh install. Python package consistency alone missed the tokenizer asset. npm has a lockfile. No checked-in environment template or pinned runtime checksum manifest. |
| Deployment | README describes manual Windows startup with Uvicorn and Vite, plus a development tunnel. Source uses ports 8000, 5173, 8080 and 8081 for API, frontend, chat and embeddings. No Dockerfile, Compose, CI/CD, managed worker, production reverse proxy, migrations, readiness endpoint or deployment manifests were found. Docker and Podman were unavailable on PATH. |

## 6. Reuse decisions

| Decision | Components | Effort |
|---|---|---|
| Keep unchanged initially | `AgentAvatar`, responsive styling, `FileScanner`, streaming fingerprint helper, `DocumentChunker` for existing formats, prompt loader, source formatting and rank-fusion calculation. Keep native text parsing for supported fixtures. | Low. Preserve with focused regression tests. These are reuse candidates, not independently certified modules. |
| Adapt in place | Split UI views and API access incrementally. Keep FastAPI contracts, SQLAlchemy models, Google OAuth and Picker flow, Fernet primitives, parser pipeline, Chroma adapter, RAG chat and WhatsApp text transport. Correct scoping, input validation, source lifecycle, retries, model configuration and error handling. | Medium to high. Drive reconciliation, model compatibility and tenant-safe delivery dominate. |
| Build new for a pilot | Authentication or gateway integration, membership enforcement, migration baseline, typed connector interface, durable event IDs and jobs, readiness checks, structured audit records and isolated integration tests. | High in aggregate. Keep each limited to the chosen workflow. |
| Build after the pilot | General connector catalog, provider onboarding, arbitrary action tools, policy and approval engine, multi-step orchestration, run history, conversation persistence, production deployment automation and recovery tooling. | High. Each additional provider has separate auth, data semantics and acceptance tests. |

## 7. Recommended architecture and 38-hour delivery boundary

Keep a modular FastAPI application and the existing React shell. Start with one authenticated operator, one workspace, one Drive account, one text-only WhatsApp number and the browser test chat. Restrict documents to content approved for the channel. Use one read-only knowledge connector interface for list, fetch, version and access checks. Use a separate channel interface for verify, normalize and send. Pass an authorized workspace and agent through both.

Let PostgreSQL own identity, connections, source versions, event IDs and job state. Treat Chroma and BM25 as rebuildable indexes. Keep the current SQLite registry behind the ingestion layer until migration and reconciliation are tested. Separate indexing and reply work from HTTP requests through a small durable worker. Add a provider-neutral model client and independent readiness probes. Defer replacing the vector database or introducing a general agent framework unless a measured need justifies the work.

### Timeboxed pilot estimate

These are proposed engineering allocations, not guarantees. They assume existing accounts, infrastructure and a usable identity gateway. Provider approvals and waiting time are excluded.

| Hours | Work | Completion check |
|---|---|---|
| 0–4 | Prove local model and embedding compatibility with cold caches | A synthetic document indexes, retrieves and answers with the expected source after restart. |
| 4–10 | Restrict operator access, resolve workspace once, baseline schema | Anonymous access denied, second workspace cannot read or configure the first. Existing data remains intact. |
| 10–17 | Fix Drive membership, stale access, repeated chunks and empty files | Missing or revoked content cannot be returned. Repeated sync is safe. |
| 17–23 | Bind one verified WhatsApp mapping and persist deduplication and job state | Reject ambiguous batches, process each message once and recover a queued job after restart. |
| 23–27 | Wrap Drive and WhatsApp behind narrow interfaces and surface failures in the UI | One existing workflow completes through browser chat and the channel adapter. |
| 27–34 | Regression checks, restricted deployment, readiness, sanitized logs and runbook | Repeat a clean startup, isolation tests, offline fixture run and approved provider acceptance checks. |
| 34–38 | Contingency, fixes and handoff | Document confirmed limitations and go/no-go results. |
| **38 total** | **Restricted pilot** | **No general-purpose tool execution or public multi-tenant release.** |

**Decision gates** — If the embedding path is unresolved at hour four, prioritize a reproducible browser-based RAG demonstration. If identity, document exclusion or phone routing remains unsafe, keep the build private with synthetic data. If provider access is unavailable, label that flow as simulated and reserve real acceptance for later. A production estimate requires the target providers, permitted actions, tenant model, load, hosting and retention requirements.
