# Support Studio architecture

[Audit evidence](SUPPORT_STUDIO_AUDIT.md) · [Product requirements](PROJECT_SPEC.md) · [Delivery plan](TASKS.md) · [Verification](TEST_PLAN.md)

## 1. Current system at a5095be

The following diagram describes source wiring. A line to a provider does not indicate that a live exchange was tested.

```mermaid
flowchart LR
  UI["frontend/src/App.jsx"] --> API["app.py · FastAPI"]
  API --> DB["data_connection/db.py and db_models.py"]
  DB --> SQL[(PostgreSQL)]
  API --> Drive["data_connection/google_drive.py"]
  Drive --> Google["Google Drive and Picker"]
  Meta["Meta Cloud API"] <--> API
  API --> RAG["rag/services/rag_service.py"]
  CLI["rag/main.py · global CLI"] --> RAG
  RAG --> Ingest["rag/document_parsing and chunking.py"]
  Ingest --> Reg[(SQLite registry)]
  Ingest --> Vec[(Chroma)]
  RAG --> Search["retriever.py · BM25 and dense"]
  Search --> Vec
  Search --> Emb["Qwen3 embedding server"]
  RAG --> Generate["rag_pipeline.py and prompt_manager.py"]
  Generate --> LLM["Qwen3 chat server"]
```

- The React application uses a single component tree, four state-selected views, credentialed fetch and local chat history. Vite and ESLint configs are under `frontend/`. The agent editor, runtime trace and widget do not yet exist.
- `app.py` owns 19 operations, request schemas, signed-cookie workspace provisioning, provider configuration, synchronous indexing and webhook dispatch. `data_connection/db_models.py` creates tables on import. PostgreSQL holds seven modeled tables, including two older folder and document tables outside the active indexing path. No migration system exists.
- Each Drive document has an agent-prefixed identifier. A single Chroma collection and per-agent BM25 caches support retrieval. There is also an unscoped CLI path. Startup scans local uploads, may remove missing entries and starts two fixed-port Windows executables. The tokenization path failed offline even though direct model output worked.
- The current agent is instructions, tone and retrieval. The classifier is inactive. No API importer, tool executor, LangGraph supervisor, NVIDIA provider, durable queue or general workflow system exists. The historical audit describes observed failures in detail.

## T01 implementation delta

The preceding inventory describes the audited commit. T01 adds two FastAPI operations and retains the existing provider routes.

- The Vite entry point calls `frontend/src/workspace.js` before mounting React. It serializes bootstrap across tabs when Web Locks are available. Only `POST /workspace/bootstrap` provisions a company and imports eligible legacy WhatsApp configuration. `studio/scope.py` reuses signed workspace cookies. Workspace reads fail closed without a valid binding. Independent cookie-less clients represent separate workspaces.
- Management routes check loopback peer and host, reject common forwarding headers and require the local dashboard origin on writes. Only `/whatsapp/webhook` bypasses this guard. Preserve path restrictions at the proxy. This is local development isolation, with no login or production identity.
- Alembic revision `0001_baseline` snapshots the original seven tables. Imports are DDL-free. Fresh setup and explicit adoption are separate paths. Adoption checks schema, binding conflicts and ownership, preserving the known nullable legacy fields. Existing unversioned installations can still run at this revision. No live database was adopted. See [README.md](README.md) for the procedure.
- `GET /ready` checks both owned model processes, loopback health responses and access to the modeled columns. Partial startup runs cleanup. The endpoint does not assert embedding or provider readiness. Local upload reconciliation is unchanged. The test harness substitutes model startup and runs against isolated storage.

## 2. Target modular monolith

All components in the next diagram describe intended boundaries. Keep one FastAPI application, one React dashboard and one PostgreSQL database. A worker may run the same Python package with a separate command. No service mesh or external broker is required for the first version.

```mermaid
flowchart TB
  Admin["Private dashboard and playground"] --> Control["FastAPI management routes"]
  Site["Widget iframe"] --> Web["Deployment and conversation adapter"]
  Meta["Meta webhook"] --> Inbox["Verify each binding and persist inbox"]
  Control --> Catalog["API Hub, tool and agent catalog"]
  Control --> Policy["Policy and approval service"]
  Web --> Runtime["Workspace-scoped supervisor"]
  Inbox --> Worker["Durable job consumer"]
  Worker --> Runtime
  Control --> Runtime
  Runtime --> Model["Model adapter"]
  Runtime --> Knowledge["Authorized retrieval"]
  Runtime --> Policy
  Policy --> Executor["Bounded HTTPX executor"]
  Executor --> Targets["Registered upstream APIs"]
  Runtime --> Results["Validated response and trace"]
  Results --> Web
  Results --> Worker
  Results --> Control
  Catalog --> PG[(PostgreSQL)]
  Policy --> PG
  Worker --> PG
  Runtime --> PG
  Results --> PG
  Knowledge --> Index[(Chroma and BM25)]
```

### Files and ownership

| Existing locations | Proposed additions and responsibilities |
|---|---|
| `app.py`, `data_connection/db.py`, `data_connection/db_models.py`, `studio/scope.py`, `alembic.ini`, `migrations/` | Register routers and lifecycle hooks in place. Add `studio/models.py` for the new catalog when required. |
| `frontend/src/App.jsx`, `App.css`, `index.css` | Incrementally introduce `frontend/src/api.js`, `frontend/src/features/` for Hub, Studio, Knowledge, deployments and playground, and `frontend/src/ui/` for safe response views. Keep existing styling. |
| No API Hub or tool service | `studio/api_hub/` owns parsers and normalized operations. `studio/tools/` owns schemas, transport and credentials. `studio/policy/` owns grants and approval transitions. |
| Agent routes and chat in `app.py` | `studio/agents/` generates and versions profiles. `studio/runtime/` owns graph nodes, model adapters, shared state, run events and result validation. |
| `rag/` and `data_connection/google_drive.py` | Adapt existing ingestion and retrievers behind `studio/knowledge.py`. Preserve supported parsers, chunking and rank fusion. Keep the global CLI out of request paths. |
| WhatsApp routes and sends in `app.py` | `studio/channels/` owns website, Meta and conversation adapters. `studio/jobs.py` handles durable dispatch. `frontend/public/widget.js` is a small loader for a proposed `frontend/src/widget/` iframe app. |
| README, requirements and `tests/` | Proposed `frontend/tests/`, `Dockerfile`, `compose.yaml` and `docs/runbook.md`. Install only task-required packages. |

## 3. Data and tenancy

Use existing `companies.id` as workspace identity. Do not add a competing tenant hierarchy. This diagram combines existing names with **proposed** entities. Existing entities are `companies`, `agents`, `drive_connections`, `connected_folders`, `documents`, `agent_drive_sources` and `whatsapp_connections`.

```mermaid
erDiagram
  companies ||--o{ agents : owns
  companies ||--o{ drive_connections : owns
  drive_connections ||--o{ connected_folders : includes
  connected_folders ||--o{ documents : groups
  companies ||--o{ documents : owns
  agents ||--o{ agent_drive_sources : selects
  companies ||--o| whatsapp_connections : configures
  agents ||--o{ whatsapp_connections : legacy_binding
  companies ||--o{ api_connections : owns
  api_connections ||--o{ tools : defines
  agents ||--o{ agent_tools : receives
  tools ||--o{ agent_tools : grants
  companies ||--o{ deployments : operates
  deployments ||--o{ deployment_agents : permits
  agents ||--o{ deployment_agents : participates
  deployments ||--o{ conversations : scopes
  conversations ||--o{ messages : contains
  conversations ||--o{ runs : starts
  runs ||--o{ run_steps : records
  runs ||--o{ approvals : requests
  deployments ||--o{ inbox_events : receives
  inbox_events ||--o{ jobs : schedules
```

**Proposed invariants**

- Require workspace ownership on every new business row. Use composite workspace/parent foreign keys, unique constraints and scoped repository queries. Enforce unique provider account and phone routing, one tool identity per connection/operation, and unique provider message IDs per bound account. Never silently choose a row when several match.
- Store approved origin, encrypted credential reference and normalized specification revision in the connection. Tools contain method, path template, input/output schema, enabled state, sensitivity and revision. Agent revisions record capabilities and grants. Deployments constrain channel, allowed agents, origins, theme and status. Private playground runs use a private deployment context.
- Keep existing agent sources initially. Add explicit authorizing connection, workspace and active index version. Normalize membership when a file belongs to multiple roots. Reusable knowledge bases and many-to-many agent grants can follow. A changed account or revoked document invalidates access before cleanup.
- Transactions write inbox events and jobs together. Persist claim status, attempt count, next eligible time, expiry and sanitized error category. Record a unique intent for each write. Do not assume a remote service completed an operation after a timeout.
- Baseline a disposable copy of the seven-table schema. Inventory the three extra nullable columns on the current agents table. Check duplicates and foreign ownership before adding constraints. Review generated Alembic SQL and backfills. An existing database may be stamped only after verified schema equivalence and authorization. Keep old columns and data. Prove fresh setup, upgrade and application rollback on disposable storage.

### Identity and permissions

Revision 0003 adds a unique phone number ID index alongside the one-connection-per-company constraint. Dashboard saves update the signed workspace's existing row. A conflicting claim returns 409. Legacy bootstrap skips claimed phones. The inbound handler checks for exactly one phone across message changes and one matching connection before signature verification. Mixed batches are rejected. The reply handler checks the queued phone against the current connection. Per-change processing and durable deduplication remain T09.

Platform login is deferred. Restrict management and approvals to a private, operator-controlled interface. Establish one signed workspace session before issuing dashboard reads. Do not create companies on ordinary GET requests. Secure cookie flags, origin and CSRF checks protect state changes. Cookie possession cannot prove reviewer identity. If the private surface cannot be isolated, disable approval execution.

A website deployment reference is public. Resolve it server-side and issue an opaque, expiring, deployment-bound conversation handle. Exact origin checks reduce embedding abuse but cannot authenticate a visitor. WhatsApp maps a verified account and phone to a deployment, then scopes conversation by channel and sender. Neither channel can set its own workspace, grants, agent list or credential reference. Anonymous channels receive public-safe capabilities only.

Future production adds users, memberships, named roles, revocation, signed end-user context and database row-level policies. Keep all current checks when identity is introduced.

## 4. Import, generation and execution

### T02 implemented contract

Private signed workspace routes accept raw UTF-8 `application/json` or `application/yaml` files. `POST /api-hub/preview` returns normalized metadata without writing. `POST /api-hub/imports` independently parses the upload and saves one immutable `api_connections` row in a transaction. `GET /api-hub/imports` lists workspace summaries and `GET /api-hub/imports/{record_id}` loads one owned definition. Foreign IDs return 404. A missing catalog blocks persistence and readiness but leaves preview available.

Revision 0002 adds the catalog. A PostgreSQL workspace row lock serializes revision assignment per title. A unique workspace and canonical SHA-256 fingerprint makes equivalent uploads idempotent. Operation IDs fall back to method and path. The catalog stores no raw file, examples, schema defaults, descriptions or vendor extensions. Only sanitized specifications should be uploaded. Declared servers and security metadata grant no permissions. Credentials, approved origins and tools remain separate future work.

The OpenAPI 3.0 and 3.1 subset supports local component references, JSON bodies and response content, path and operation parameters, API key and HTTP basic/bearer declarations. Nullable type pairs and nullable anyOf pairs normalize to nullable schemas. Other supported anyOf alternatives remain metadata only. Multipart write bodies are flagged without enabling execution. Unsupported constructs including remote references, cycles, YAML aliases, explicit serialization styles and server variables fail import. Limits are 256 KiB per file, 10 seconds for receipt, 32 levels, 12,000 nodes, 100 operations and 1 MiB of canonical output.

### T03 implemented contract

`DELETE /api-hub/imports/{record_id}` removes only the signed workspace's selected revision. It takes the same workspace lock as import and locks its tools in ID order before deleting credentials, all tool rows including previously hidden tools, and the specification in one transaction. Missing and foreign revisions return 404. Reimport assigns a fresh ID. Revision numbers are based on remaining records and can be reused after deleting the latest revision.

Saving an immutable API revision compiles each operation to a disabled tool. Migration 0004 uses the same frozen compiler for existing revisions. UUIDv5 combines the connection ID with method and path. Composite foreign keys enforce workspace ownership. The original operation remains the input and output contract. The tool stores its latest metadata with a monotonic revision for concurrency control. A locked row protects updates, deletion and tests. A deleted tool remains a disabled tombstone so duplicate imports cannot resurrect it.

The private dashboard lists `GET /tools/catalog/{connection_id}`, edits or switches via `PATCH /tools/{tool_id}`, deletes via `DELETE /tools/{tool_id}` and tests via `POST /tools/{tool_id}/test`. Mutations and tests require the current revision. The operator can confirm a destination once via `PUT /tools/catalog/{connection_id}/connection`. The server validates the URL and DNS and locks the complete supported read set, rejecting stale or partial revision maps. It applies credentials per security scheme to encrypted tool-scoped records with key version 1. A null base disconnects. Changing the base clears previous credentials. All affected switches reset to off. The original single-tool CLI remains optional.

Private dashboard tests use signed workspace, local origin, destination, credential, schema and transport checks independently of the switch. Tests cannot grant agent access. Agent and public dispatch must enforce enabled state and explicit grants separately and may never call the dashboard test route.

Execution permits reviewed GET operations with scalar path and query parameters and a declared JSON 200 response. The transport uses asyncio TLS and h11 with validated numeric addresses, the original hostname for certificate verification, port 443, an eight-second deadline and zero retries. No redirects, environment proxies or compressed results. Limits include 16 KiB input, 64 KiB upstream body, 32 KiB projected JSON and 100 items per array. Unsupported contracts stay locked. Only anonymous, bearer and restricted X-prefixed key or token headers are supported. Tests emit correlation IDs and timing without payloads. Deployment egress restrictions, durable run traces and agent grants remain downstream.

### Read-only POSTs and request previews

The server's `READ_POSTS` registry pins reviewed HTTPS bases, literal paths and JSON object contracts. The only current entry is Tavily Search with bearer authentication, a required nonblank query and optional result count (1–5). Both the saved operation and runtime destination must match. Transport rechecks the pinned destination and JSON before sending a single POST. An imported operation cannot grant itself read access. No POST is permitted on the local transport.

`POST /tools/{tool_id}/preview` requires private workspace ownership and the current revision. It validates supported scalar path/query parameters and bounded JSON object bodies, rejecting extra fields recursively. It returns the method, relative path, submitted body and `sent: false`. No network call or credential decryption occurs. Unregistered POST, PUT, PATCH and DELETE remain blocked for testing, detection and enabling. No write approval is granted.

### Dashboard response detection

`POST /tools/{tool_id}/detect` accepts the same revision and arguments as the test route. It allows only a missing JSON 200 schema and shares scoped ownership, read eligibility, argument validation, destination restrictions, credential handling and bounded transport with testing. The inference service builds a bounded suggestion from one sample. It excludes common secret field names and null-only object fields, marks properties present throughout an observed group as required and rejects ambiguous types. The response contains schema metadata only. Review remains necessary because field names can be sensitive and a sample cannot prove which fields the upstream requires. Confirmation uses the existing revision-checked PATCH, leaving the switch off. Detection alone writes nothing.

### Downstream design

Revision 0005 adds nullable tool fields for restricted API key headers and reviewed response schemas. The connection request accepts public, API key or bearer mode. Existing declared bearer and multi-scheme connections retain their per-scheme fields. Header or destination changes prevent credential reuse. Missing JSON 200 schemas can be supplied via the revision-checked tool edit. The immutable source remains intact. Connection tests invoke the selected GET through the same test route and output validation.

The opt-in `studio.local_dev` entry point registers an exact IPv4 loopback port and static paths in process memory. Only credential-free, parameter-free GETs may use the local transport. The default registration permits the health endpoint only. The test route and transport recheck the registration. Switches stay locked for these tools. Production startup never installs the registration. No redirect, proxy or DNS resolution is used on this path.

1. **Acquire and normalize.** Start with bounded uploaded JSON or safe YAML. Reject duplicate identifiers, unsupported versions, excessive nesting, alias expansion, unresolved or cyclic references and remote references. For later URL import, use the same restricted transport as execution without inherited API credentials. Map Swagger 2 and manual entries into the same operation representation.
2. **Compile tools.** Derive a stable operation key from connection, method and normalized path. Resolve parameter location, requiredness, scalar constraints, body media type and response schema. Compile a strict Pydantic-compatible input schema. Reject unknown fields and unsupported semantics. Report partial imports explicitly. Default to disabled. Operator edits pass the same validation and advance the revision.
3. **Specify authority.** A private operator selects an independently approved destination and credential scope. Imported server declarations and model text cannot expand either. Only backend policy may enable a reviewed operation. Preview tests use the same executor and authorization gates.
4. **Generate agents.** Group reviewed operations by tags with deterministic path-based fallback. Produce editable responsibilities and requested tool references. An optional model may propose names and instructions. Validate all references against the workspace and require review before publishing. Do not derive authority from generated text.
5. **Discover relationships.** Match producer response fields to required consumer inputs by explicit links, object identity, field name and compatible type. Store field paths, evidence and confidence. Suggest ambiguous mappings for review. Only validated, approved mappings may pass values. Limit inferred workflows to acyclic bounded paths. P0 uses explicit mappings, P1 suggests them and P2 expands workflow inference.

### Transport and secret boundary

The executor accepts a scoped tool revision and typed arguments. It constructs requests from approved templates. Never accept a raw model URL, arbitrary headers or executable code. Enforce HTTPS, exact approved host and port, canonical paths, encoded parameters and a narrow method set. Reject userinfo, unsafe schemes, unapproved ports and address classes including private, loopback, link-local, reserved and metadata destinations. Check all resolved addresses and bind the connection to validated resolution with correct TLS hostname verification, or use an enforcing egress proxy. A preliminary DNS check alone is insufficient. Disable automatic redirects and inherited proxies. Apply the same controls to imports.

Use an isolated test transport for local fixtures. Do not weaken production egress policy to reach a demo application. Resolve approved credentials just before sending. Store encrypted secrets with key versions or provider references. Keep keys outside the database and browser. Prefer a managed secret store when available. Never pass raw credentials to the model, widget or logs.

Limit connect, read and total time, response bytes and content types. Validate and project result fields before adding them to shared state. Retry safe reads only with a bounded backoff and deadline. For uncertain writes, stop and reconcile. Persist safe status, elapsed time and correlation IDs.

### T04 Agent Studio

Private `GET /agent-studio` loads the workspace editor, available read tools, current agents and eligible files. New imports retain bounded operation tags. Suggestions group tools by API revision and first tag, falling back to a literal path segment for untagged and older imports. They are unsaved proposals. No model or provider receives the catalog.

`POST /agent-studio` creates a draft. `PUT /agent-studio/{id}` saves a replacement draft and stops publication. `POST /agent-studio/{id}/status` publishes a reviewed revision or pauses a published agent. All updates lock the owned agent and compare the current revision. Migration 0006 adds a workspace and agent unique index and an append-only snapshot table with a composite ownership constraint. Deleting the parent agent removes its history. Existing agents start at revision zero with no tool grants. Legacy creation and editing preserve the original private knowledge workflow until Studio takes over. Legacy PATCH cannot overwrite a Studio configuration.

Publishing validates the selected tool versions against current workspace policy, credentials, availability and enabled state. `published_agents` reads current published snapshots and intersects their assignments with active versions every time. A changed or re-enabled tool requires explicit review. T05 must recheck at dispatch. No runtime tool execution is included here.

Studio stores selected source row IDs belonging to that agent. Private chat and WhatsApp resolve eligible linked files again, restrict BM25 documents and apply agent and document filters to dense search. Empty selection produces no retrieval. T07 still owns source versioning and full ingestion isolation. Existing direct WhatsApp bindings without a snapshot retain their RAG path until edited or rebound. Studio drafts and paused agents cannot start new WhatsApp replies. No agent without a published snapshot enters supervisor discovery.

## 5. Dynamic supervisor and approvals

**T05 implementation decision, 20 December 2026.** LangGraph is absent from the environment and T01 verified dependency resolution only. Use the documented typed two-step coordinator fallback within the two-hour task. Reuse local llama.cpp, Pydantic and the reviewed read transport. The private operator must specify each allowed field handoff. The model may choose from current routes but cannot construct edges or grant permissions.

**T05 contract.** Migration 0007 adds workspace-owned conversations, runs with a composite conversation reference, and explicit handoffs. The private server fixes the channel. `GET /runtime/options` lists current capabilities and mappings. `POST /runtime/handoffs` binds one declared top-level scalar to a type-compatible input on a different tool. Both agent and tool revisions are pinned. `DELETE /runtime/handoffs/{id}` revokes a mapping. Inactive mappings are excluded from routing.

`POST /runtime/chat` accepts a message and optional owned conversation ID. A local constrained JSON proposal selects a numbered route and input strings. The backend checks names, verbatim input provenance, types and contracts. It resolves published grants and locks records before each dispatch. Step two rechecks the first grant and the approved edge. Only the mapped projected value crosses tools. Model text cannot supply the mapped value, invent a third step or turn results into actions. Workspace test routes remain independent. Runtime reads reuse the validator and pinned transport with stricter eligibility.

The coordinator limits routes to 32, user messages to 1600 characters and clarification context to 1200 characters. Model requests have 45-second timeouts within a 100-second planning and execution budget. A final model pass selects numbered evidence lines. Returned text is extracted from the bounded projected response. Run records contain timestamps, correlated IDs, status, duration and step metadata. Turns are encrypted separately from diagnostics with the existing Fernet helper. No model reasoning is retained. A process interruption can leave a running record. Automatic recovery, transcript browsing, approvals and other channels remain outside T05.

```mermaid
flowchart LR
  Start["Resolve scope and published capabilities"] --> Plan["Select specialist and propose step"]
  Plan --> Check{"Valid and permitted?"}
  Check -->|No| Deny["Explain denial or request missing input"]
  Check -->|Read| Run["Execute scoped tool or retrieval"]
  Check -->|Sensitive| Hold["Persist pending approval"]
  Hold -->|Approved once| Recheck["Revalidate exact action and current policy"]
  Hold -->|Denied or expired| Stop["Close without execution"]
  Recheck -->|Allowed| Run
  Recheck -->|Changed| Stop
  Run --> Result["Validate and record actual result"]
  Result -->|More work within budget| Plan
  Result -->|Done or limit reached| Reply["Safe response and trace"]
```

Use a small LangGraph state graph if compatibility is proven in T01. Load the published workspace and deployment intersection at run time. The playground may explicitly select a private draft for testing. The model proposes structured choices from this catalog. A deterministic validator resolves every ID and dependency. A typed two-step coordinator is a fallback decision if LangGraph blocks delivery. Record that deviation before implementation.

Shared state contains workspace, deployment, conversation, run and request IDs, allowed agent revisions, active agent, validated inputs, projected outputs, source references, remaining steps, time budget, approval ID and safe errors. Persist necessary checkpoints in PostgreSQL. No hidden reasoning or raw secrets. Independent reads may run concurrently only with separate policy checks, bounded fan-out, no dependency edges and deterministic result merging. Serialize writes.

An approval contains scope, run, tool revision, canonical argument digest, intended effect, expiry and state. Only a private operator can transition pending to denied or approved. Consume approval atomically once after rechecking policy, version, arguments and expiry. Record executed, failed or unknown separately. Cancellation, changed inputs or revoked permission require a fresh decision. The pilot permits only a reversible action on disposable demo data. A chat button alone cannot authorize it.

## 6. Knowledge and channels

**Knowledge.** Use the existing Drive OAuth consent and encrypted refresh flow with configurable HTTPS callbacks, short-lived state and connection-specific source membership. Validate local Qwen tokenization before indexing. Index a new version in staging, ensure unique chunk IDs and nonempty content, then publish it. Exclude unavailable sources immediately. Filter both lexical and dense candidates by workspace, assigned agent and active version. Recheck authorization before assembling context. Do not fall back to global retrieval. Provide citations and abstain when evidence is missing. PostgreSQL owns authorization and versions. Chroma and BM25 are rebuildable. Reconcile the existing SQLite registry during transition.

**Website.** The deployment snippet loads a fixed script that mounts an isolated iframe with theme values from a validated allowlist. Validate message origin, source window and schema. Keep transcript access bound to the current session. Restrict framing to approved sites. Enforce request quotas and text fallback. Dashboard management cookies and upstream credentials stay outside the widget.

**WhatsApp.** Verify the challenge against the correct subscription binding. For POST, bound the raw body, verify the provider signature and authorize each phone/account association before dispatch. Reject or isolate mixed unauthorized entries. Commit unique inbound IDs and jobs before acknowledgment. A worker loads the scoped deployment, invokes the same supervisor and records delivery status. Future lists and buttons resolve to opaque, expiring action references. Quarantine ambiguous send outcomes. Reuse current Cloud API transport where safe.

**Generative UI.** The server validates a versioned discriminated union of text, card, table, form and confirmation data. P0 supports text and private review, P1 cards and tables, P2 forms and visitor confirmations. Reject extra fields and unsupported actions. Bound list sizes, field types and links. React maps known types to fixed components and escapes strings. Action IDs reference server-side state. An invalid payload falls back to safe text. Never evaluate scripts, HTML, styles or model-selected component imports.

## 7. Operations and deployment

```mermaid
flowchart TB
  Public["Approved public HTTPS paths"] --> Proxy["TLS reverse proxy"]
  Operator["Private operator access"] --> Admin["Dashboard and management routes"]
  subgraph Host["Proposed authorized EC2 host with Docker"]
    Proxy --> API["FastAPI and static widget"]
    Admin --> API
    API --> DB[(PostgreSQL)]
    Jobs["Worker from same application image"] --> DB
    API --> Index[(Persistent index storage)]
    API --> Models["Private model endpoints"]
    Jobs --> Models
  end
  API -.-> Logs["Optional CloudWatch"]
  Jobs -.-> Secrets["Optional Secrets Manager"]
  Jobs -.-> S3["Optional S3 for retained objects"]
```

**Proposed only.** Start with an approved host and a single index writer. Avoid multiple uncoordinated Chroma writers or per-worker model startup. Existing Windows executables cannot run unchanged inside a Linux container. T01 must establish reachable model services or a compatible runtime. Keep PostgreSQL, inference endpoints, management and diagnostics private. Publish only required widget and webhook routes. Use persistent volumes and a verified restore procedure. Do not provision resources without explicit permission.

Separate liveness from database, schema, tokenizer, model and worker readiness. Unavailable knowledge must not masquerade as an empty answer. Expose sanitized error categories for validation, policy, provider, timeout, unavailable dependency and uncertain completion. Correlate run and step events with timestamps, status and duration. Redact content by default. Derive usage counts from persisted events. Check queue age, failures and readiness before a demo.

**Trade-offs.** The monolith favors delivery speed. PostgreSQL-backed jobs avoid new infrastructure. An isolated dashboard preserves a usable demo while login is deferred, but cannot provide accountable production administration. Local inference preserves the existing path at the cost of runtime packaging. A Nemotron adapter remains optional until provider access, data handling and compatibility are verified. Preserve a working read-only flow before investing in automation.

### WhatsApp supervisor routing in 0008

One workspace connection selects single-agent RAG or a set of published specialists. In supervisor mode the required legacy agent FK points to one selected specialist for compatibility. It grants no fallback access. Both ends of a handoff must be selected. The coordinator checks binding freshness before each read and scopes clarification history by workspace, channel and a keyed digest of connection, phone and sender.

A signed text creates an encrypted queued request with a unique connection and provider message ID. Background dispatch and startup recovery compete for an atomic claim. Only queued requests resume. A crash during processing requires inspection. Before sending, the worker records an uncertain outcome and clears the queued payload. A successful HTTP response indicates acceptance only. Unknown sends are never automatically retried.

### WhatsApp knowledge and hybrid specialists

Settings derive Knowledge, API and Hybrid labels from explicit, indexed source assignments and current enabled reads. The dashboard submits agent IDs and the displayed revisions for selections with documents. The existing JSON grant list retains string IDs for API-only agents and stores ID and revision pairs for document access. A changed document agent revision requires reselection. Existing string grants never add document access during dispatch.

The WhatsApp planner sees bounded role descriptions and a document route with no inputs for each eligible selection. A hybrid agent also supplies its API routes. Only the original question and scoped clarification context go into retrieval. The server rechecks binding and publication, resolves selected document IDs and rejects absent or out-of-scope evidence. Document output cannot trigger another operation. Private supervisor chat shares document routing and selects from all eligible published agents in its workspace. WhatsApp additionally requires a matching channel grant and binding.

### Explicit document references

After channel filtering, the shared supervisor resolves exact filenames case-insensitively against indexed published assignments. A single match bypasses model planning and limits retrieval to that document after rechecking access. Exact matches outrank a unique trailing-s variant of the filename stem. Multiple matches or unresolved references to TXT, PDF, DOCX, PNG or JPEG files stop before planning. The unavailable status prevents reusing the failed filename in clarification context. Other questions use the normal planner.

### Terminal diagnostics

The outer ASGI request logger wraps framework error responses and reports route templates at response start. A request context filter suppresses Uvicorn's raw access line for this app. The context follows background tasks and worker threads. Recovered jobs without an HTTP context use the worker label. Logs contain operational statuses and short identifiers only.

### Website channel in migration 0009

One deployment per workspace stores a public UUID, enabled flag, versioned appearance, exact origins and reviewed agent revisions. Private GET and PUT /website use dashboard scope and optimistic revision checks. Both routing modes invoke the same read-only coordinator. Single mode restricts its catalog to one specialist. Website grants are independent of WhatsApp. Check publication and deployment freshness at dispatch and again before returning an answer.

FastAPI serves the loader and isolated iframe from studio/channels/widget. The frame requires an approved parent origin referrer, restricts frame ancestors with CSP and sends only validated sizing messages to the parent. HTTP is limited to local development. An encrypted 24-hour handle binds the public deployment and parent. The iframe stores it in sessionStorage when available, omits credentials on requests and sends the handle in the body. Dashboard cookies are stripped server-side. History uses a digest of the handle, workspace and channel and returns ten encrypted-at-rest turns at most. Model context is limited to a previous clarification. No visitor can set a workspace, tool, agent or conversation ID.

Per-process limits allow ten messages per visitor, sixty per deployment and three hundred overall per minute, with three concurrent website model runs. Shared quotas and production hosting remain deployment work. Only anonymous public reads are supported. No new write approvals or identity assertions.
