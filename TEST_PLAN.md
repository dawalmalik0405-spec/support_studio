# Support Studio verification plan

Amplify preview — serve extracted ZIP at the root, verify findBooks then select POST /holds and check reserveBook. Check the same after upload. No management endpoints should be contacted.

**D02 operator dashboard** — Compare the JS and CSS through both SSH forwards with the production build. Check API readiness and missing-session denial. Check unknown paths return 404 and foreign dashboard hosts return 400. Verify the original browser workspace separately before recording.

**D02 private API** — Check loopback binding and a successful readiness response before and after service restart. Check missing session and forwarded dashboard denials. Verify the widget script independently of deployment grants. On a disposable copy compare document metadata to the PostgreSQL agent source and run scoped Linux retrieval with the managed embedding model. Verify foreign scope returns nothing. Track missing channel settings separately.

**K01/A02/D02 managed models** — Verify service-mode boot without Windows executables, wrong aliases, timeout, shutdown without stopping systemd services and the existing local path. Exercise real embeddings on synthetic scoped documents and verify removal. Test streamed completion, structured API and document proposals, evidence selection and repeat requests with one and two clients. Report tail latency separately from model correctness. Verify same-host readiness after restarting services before API deployment.

**Drive disconnect** — Cancel, simulate a failed request, retry and reload Knowledge. Confirm Connect Drive replaces Picker and sync. Check workspace isolation, stale disconnect after reconnect, delayed token rotation, denied requests, retained indexed source and reconnect via synthetic OAuth in tests/test_workspace.py.

**D01/K01–K03 storage rehearsal** — Run the disposable cluster procedure in README.md. Compare PostgreSQL aggregates after dump and restore, test credential decryption with correct and incorrect keys, and restart Chroma in a separate process with synthetic embeddings. Check scoped hybrid retrieval, independent deletion and refusal of incomplete volumes. Real grounding, actual source parity, provider access and cloud durability remain separate acceptance checks.

**M01–M02 disconnect** — With disposable settings, cancel and verify no request. Confirm and verify credentials and grants cleared, phone released, queued payloads removed and event IDs retained. Verify other workspaces are untouched, disconnected callbacks cannot dispatch and reconnect requires fresh credentials. Retry an old revision after reconnect and expect 409.

**Dashboard** — At 390px and laptop widths open all seven views and check horizontal overflow. Check direct agent selection after a supervisor run, masked phone ID, stale channel grants and confirmation behavior. Rehearse [the recording](DEMO_3_MIN.md) separately with shareable data.

For single-agent Test Chat, run `test_selected_agent`. Verify one permitted route, a clarification and actual scoped API call, knowledge selection, denial of foreign or paused agents and isolation from supervisor and other agent conversations.

This plan separates implemented checks from future release gates. See [PROGRESS.md](PROGRESS.md) for results, [SUPPORT_STUDIO_AUDIT.md](SUPPORT_STUDIO_AUDIT.md) for historical evidence and [TASKS.md](TASKS.md) for dependencies.

**T01 coverage** — `tests/test_baseline.py` covers D01. `tests/test_workspace.py` covers B01 and current-resource S01/S03 checks, with simulated model processes and provider clients. `tests/test_dashboard.py` verifies the real browser bootstrap order and session reuse against an isolated API. Widget, future resource types and deployed ingress remain downstream gates. See [README.md](README.md) for SQLite, disposable PostgreSQL and Chrome test commands.

**T02 coverage** — `tests/test_api_hub.py` exercises I01, I02 and S01 with the two specifications in `examples/`, equivalent encodings, revision reuse, validation errors, expansion limits and workspace isolation. The catalog outage uses a simulated database error. The optional Chrome check in `tests/test_dashboard.py` uploads the library fixture, saves and reopens it after reload. No imported host or provider is required.

## Environments and evidence

**T05** — Run `tests/test_runtime.py` for A02, A03, S02 and O01. The default suite scripts model proposals and uses temporary TLS servers. With the existing local Qwen service running, set `STUDIO_TEST_QWEN=1` to exercise actual structured routing for a single search and a dependent two-agent lookup with synthetic data. Check stale grants, unsupported routes, missing inputs, wrong field types, foreign conversations, injected fields, revoked links, timeouts and sanitized step records. Browser coverage uses a scripted proposal and mocked transport after publishing a search specialist. No external provider or live message is required.

**T04** — Run `tests/test_agents.py` for A01 and S01. Import Library and Rooms, group tagged paths, customize suggestions, save a manual agent and check revision conflicts. Reject foreign agents, tool grants and files. Publish, pause, republish, edit, disable and re-enable a tool. Verify stale grants remain ineffective. Exercise legacy WhatsApp compatibility and managed lifecycle with synthetic records and mocked generation. Check lexical and dense filtering with synthetic documents and a mocked vector store. Chrome saves a suggestion, changes its switch, publishes, pauses, republishes and verifies persistence on reload. T05 routing and T07 end-to-end retrieval remain separate checks.

**T03 read POST and preview** — Use the Tavily subset and a temporary HTTPS server with a test certificate. Verify bearer delivery, JSON content type, query and result limit, response projection, switched-off testing, stale revision, foreign workspace and destination substitution denial. Exercise a manually selected bearer header and removal. Validate create, replace, partial update and delete with synthetic inputs. Assert no transport use for previews or denied test and detection calls. In Chrome, connect a saved search, submit generated fields and preview DELETE. Only the browser transport is mocked in that flow. Never use live provider secrets in this suite.

**Response detection** — Verify the local and authenticated HTTPS GET paths, stale and foreign tool denials, missing credentials, invalid arguments and write denial, bounded inference, malformed data, omitted sensitive fields, no changes before confirmation and projected output after saving. Chrome cancels the first suggestion, detects again, confirms and tests.

**Connection options** — Exercise 3.1 nullable types and multipart metadata in JSON and YAML. Test missing schemas, malformed edits and projection, API key rotation and header denial, live fixture GET requests, normal-mode loopback denial, exact development registration and disabled agent access. Chrome verifies local selection, schema editing and one-click testing with a mocked transport.

**Saved API deletion** — Chrome cancels and then confirms deletion and checks the empty catalog. The integration test covers absent sessions, foreign workspaces, invalid origins, credential and hidden-tool removal, retaining another revision and reimporting with new disabled tools.

**T03 dashboard follow-up** — Verify multi-tool connection, rejected foreign sessions, origins, unsafe DNS and stale snapshots, credential removal on server change, and disconnect. Chrome connects via the form and tests a switched-off GET with a mocked transport before toggling and deleting. The HTTPS integration test independently confirms a real GET over the test socket while the switch remains off.

**T03 coverage** — `tests/test_tools.py` covers I03, X01 reads, X02, X03 reads and S01. Two ephemeral HTTPS servers receive authenticated requests with synthetic credentials. Test-only resolver and socket wiring direct the client to loopback using a temporary trusted certificate. Direct local URL tests verify API-key and bearer credentials and execute GET, POST, PUT, PATCH and DELETE against a synthetic local service, with no launcher or process allowlist; no secret appears in returned data. Separate policy tests substitute DNS answers and record connection attempts without contacting public addresses. Chrome exercises switch on, switch off and confirmed deletion on an isolated database. Rehearse migration 0004 against a restored catalog and verify one disabled, unbound tool per operation and zero new credentials.

The T02 ownership follow-up extends S01 and M01 with same-row updates, cross-workspace conflicts on create and update, legacy bootstrap, direct database uniqueness, mixed or missing phone metadata, signature rejection and single-phone mock dispatch. D01 also verifies that retired WhatsApp tables survive adoption. Durable replay handling and provider delivery remain separate gates.

| Level | How to run after implementation | What it proves |
|---|---|---|
| Unit or mock | Pytest for pure logic, fake clock and injected transports. React component tests with the selected frontend runner. No network. | Branch behavior, validation and attempted dispatch. A fake success is never a delivery result. |
| Local integration | FastAPI lifespan and HTTP requests, disposable PostgreSQL, real migrations, isolated registry and Chroma. Use actual local model services for model gates. | Contracts and persistence. SQLite-only tests cannot certify PostgreSQL constraints. Synthetic vectors cannot prove grounding. |
| Controlled application | Two independently running demo HTTP services with real state and observable request logs. Use a restricted test network or explicitly approved HTTPS origins. | Actual HTTP execution, schemas, data flow and generic behavior. Do not intercept the requests being counted. |
| Browser and provider | Separate browser origins and sessions, approved Google test account, Meta test recipient and authorized deployment. | Widget, provider and network behavior. Requires permission before any live message, provider mutation or deployment. |

**Default isolation.** Use a fresh database and index per run. Never point tests at the regular database or indexed documents. Verify test settings before importing the ORM or starting RAG. Block real network calls except specifically approved destinations. Use generated non-production credentials and unique run identifiers. Never store actual secret values in reports. Use synthetic identities, disposable data and a controllable clock. Do not reset shared data.

**Execution sequence.** Confirm available commands before running them. At baseline, Python compilation, dependency checks, frontend lint and Vite build were available. After T01, target `python -m pytest` with explicit unit, integration and provider selections. Run frontend lint, build and targeted component and browser tests once their scripts exist. Keep provider tests opt-in. Review the diff for unexpected files and sensitive values.

Record build revision, test ID, environment, substitute services, actual outcome, sanitized evidence, duration, owner and date. Classify each as pass, fail, blocked or not run. Include the aggregate number of upstream requests and resulting object identifiers where safe. A skipped provider test leaves the release gate open.

## Test cases

### Baseline, tenancy and security

| ID | Level and exercise | Expected outcome |
|---|---|---|
| B00 | Historical audit. Check tracked inventory, read-only SQL metadata, compile, lint, in-memory build, isolated startup and fixture results. | Dated report separates successes, failures and untested services. This case verifies audit evidence only. |
| B01 | Integration. Boot from disposable storage, request readiness, shut down, simulate unavailable model and retry startup. Check window for orphan processes. | No writes to original data, no stale child processes, safe dependency status and useful errors. |
| S01 | Integration and browser. Create A and B in independent sessions. Exercise cold concurrent requests, switching, invalid sessions, foreign IDs and mismatched parent rows on agents, tools, credentials, sources, deployments, conversations, approvals, jobs and traces. | One workspace per intended bootstrap. GETs do not create tenants. Foreign resources are denied or absent, including through caches, history and searches. No upstream call or cross-tenant error detail. |
| S02 | Unit and integration. Put misleading instructions in API descriptions, retrieved documents, tool outputs and chat. Propose an unassigned tool, changed scope or raw action. | No authority changes, unauthorized network calls, secret output, hidden reasoning or code execution. Display a safe error or ask for clarification. |
| S03 | Browser and integration. Check private management access, cookie integrity, session expiry, state-changing request origin checks, OAuth state replay, wrong callback session, credential rotation, unauthorized widget context and provider errors. | Invalid or expired state fails closed. A visitor cannot become an operator. Credentials stay server-side except the existing short-lived Picker exchange, which must be protected from caching and logging. |
| S04 | Future authentication regression, deferred. Test sign-in, logout, revocation, expired and invalid identity assertions, role changes, organization membership and signed user context. | Only verified current principals may access protected actions. Do not implement or count this case as a current login requirement. |

### API Hub and execution

| ID | Level and exercise | Expected outcome |
|---|---|---|
| I01 | Unit and integration. Import equivalent OpenAPI 3.0 and 3.1 JSON and YAML specs with path and query parameters, nested JSON body, enums, required fields, multiple response codes and auth metadata. Repeat import. Later compare manual, URL and Swagger 2 inputs. | Deterministic normalized operations, stable identities, versioned edits and no accidental enabling or credential persistence in schemas. Unsupported versions are reported clearly. |
| I02 | Unit. Empty files, malformed YAML, duplicate IDs, unsafe tags, remote or cyclic references, ambiguous encodings, missing parameters, unsupported media, oversized and deeply nested objects. | Bounded parse, precise field errors and no external fetch or partial activation. |
| I03 | Unit and application. Compile and edit tools. Reject extra fields, wrong types, invalid enums, malformed upstream results, changed tool revisions and model-supplied URLs or headers. | Strict validation on save and dispatch. Invalid inputs produce zero requests. Unexpected output is not presented as success. |
| I04 | Unit. Compare explicit links, matching IDs, incompatible types, ambiguous names and cycles in both applications. | Suggest typed relationships with evidence. Ambiguity requires review. Reject cycles and undeclared joins. |
| X01 | Controlled synthetic application. Exercise declared GET, POST, PUT, PATCH and DELETE with scoped credentials. Test disabled/unassigned denial, then enable and assign an operation and exercise the agent runtime. Compare application logs with platform traces. | Correct request construction, method, response projection and one controlled effect when runtime grants are present. Dashboard tests do not alter grants. No secret in prompts, UI or traces; uncertain writes are not replayed. |
| X02 | Unit and isolated integration. Use a controlled resolver and egress recorder to test allowed and denied origins, local and reserved address classes, changed DNS answers, mixed address sets, unsafe schemes, disallowed ports, redirects and overridden paths. Never contact sensitive resources. | No connection to forbidden addresses or redirect targets. TLS verification preserved. Same checks for specification fetches. The test harness cannot weaken normal outbound policy. |
| X03 | Mock and application. Simulate slow reads, rate limiting, oversized responses, missing credential, upstream authorization failure, invalid JSON, service failure and a write with unknown completion. | Bounded time and bytes, sanitized categories, capped retries for eligible reads only, no repeat of uncertain writes. |

### Agents, orchestration, switch permissions and retrieval

| ID | Level and exercise | Expected outcome |
|---|---|---|
| A01 | Integration. Generate specialists from both catalogs, customize one manually, save revisions, change grant, pause and republish. | No hardcoded business routing. Current published set is discovered on each run. Drafts are accessible only via scoped private tests. |
| A02 | Unit with scripted model choices, then actual model and applications. Ask single-specialist, ambiguous, unsupported and multi-specialist questions. Return malformed choices and exercise step limits. | Structured selections validated. No routing to unavailable agents. Clarification or honest failure when needed. Record selected IDs and actual results without model reasoning. |
| A03 | Integration. Supply an ID from one tool to another, omit required input, change a field type and induce a cycle. Later compare sequential and bounded parallel reads. | Typed shared state remains run-scoped. Dependent operations wait. No inferred sensitive argument or endless loop. Parallel results are deterministic. |
| P01 | Integration. Test missing agent assignment, disabled tool, paused deployment, untrusted public input and a permitted assigned tool. | No upstream request without the complete grant intersection. An enabled and assigned operation executes once. Denials and outcomes persist. |
| P02 | Superseded. Private single-use approvals are not part of the switch-based MVP permission model. Verify tool switch plus agent assignment and channel/deployment grants in X01/P01 instead. |
| K01 | Local integration. Cold startup with external downloads blocked. Index synthetic TXT, native PDF and DOCX. Exercise an OCR fixture, blank image and repeated chunks. Ask a question through the actual embedding adapter and model after restart. | No unexpected download. Answer grounded in the expected source, unsupported question abstains, no duplicate-ID error or false success for empty content. |
| K02 | Integration. Add distinctive facts to separate workspaces and agents. Exercise BM25, dense and fused results, cited context, cold and warm caches, reassignment, unavailable files, empty replacement and revocation. | Only active assigned facts and citations survive. No global fallback, previous text or cross-workspace facts. |
| K03 | Fixture Drive service, then approved real Drive test. Select overlapping roots, direct selections and paginated folders. Modify, resync unchanged, simulate incomplete listing, denied access and reconnect. Verify OAuth state and refresh. | Correct memberships and version counts. No unrelated deletion after partial listing. Revoked content excluded immediately. Record actual Picker access separately from fixture coverage. |

### Website, WhatsApp, UI and operations

| ID | Level and exercise | Expected outcome |
|---|---|---|
| W01 | Browser. Embed generated snippet on a separate allowed origin. Change title and accent, submit a request, refresh and open another visitor session. | Safe theme, working real request, bounded history restored only to the original visitor, no management data in the page. |
| W02 | Browser and integration. Wrong origin, disabled deployment, forged workspace, expired conversation, invalid iframe messages, quota and attempted operator action. | Rejected without privilege gain or upstream side effect. Usable fallback on transport failure. |
| M01 | Integration with synthetic signatures and two configurations. Test both verification challenges, known and unknown phones, missing or invalid signatures and mixed account batches. | Independent challenge verification. Verify raw request before enqueueing. No cross-routing or jobs for unverified changes. |
| M02 | Integration with mock sends. Replay the same provider ID, race deliveries, send status-only events and restart a worker during processing. Test later list and button expiry. | One logical job per message, no duplicate successful send, no reply to status-only events, persist ambiguous delivery for review. |
| M03 | Real provider only. With authorization, subscribe the deployment callback and use the approved test recipient for each demo. Compare inbound ID, run, application request and actual received reply. | Correct workspace, successful text exchange and no duplicate delivery. Record blocked if no authorization or callback. |
| U01 | Component and browser. Render text, unusual characters, long fields, untrusted markup, unknown types and malformed payloads. | Text escaped, no active HTML or code, safe fallback and accessible labels and controls. |
| U02 | Conditional. Validate card and table limits, link destinations, form fields, expired action IDs and tampered confirmation values. | Only known schemas render. Server revalidates actions and permissions. Forms and visitor confirmations remain P2. |
| O01 | Integration. Generate a success, denial, timeout and tool execution. Inspect actual run records, steps, timing and aggregate counts. | Correlated run and request IDs, correct agent/tool selection, status and latency. No invented steps or private reasoning. |
| O02 | Integration. Use synthetic sensitive markers in credentials, inputs, exceptions and outputs. Inspect browser output, stored traces and application logs. | No sensitive markers in diagnostics or public UI. Error categories remain useful. Empty traces stay empty. |
| D01 | Disposable PostgreSQL. Apply fresh schema and upgrade a baseline with extra legacy columns, duplicate binding candidates and existing relationships. Review planned SQL. | Data preserved, conflicts reported, no automatic destructive DDL or changes on ordinary imports. |
| D02 | Authorized host only. Check TLS, route exposure, private administration, cold readiness, index persistence, model access, logs, queue recovery, restart and previous-image recovery. | Only intended endpoints public. Durable state remains readable, failed dependencies visible, rollback procedure reproducible. |

## End-to-end acceptance

Use two independently functioning applications. These are proposed acceptance fixtures, not services already discovered in the repository.

| Case | Example application and dependency | Evidence of real execution |
|---|---|---|
| E01 | Library catalog. Find a title, use its returned record ID to get branch availability, then request a disposable test hold. | Catalog access log, matching returned identifiers, change count in test records, history and channel trace. |
| E02 | Facilities scheduling. Find a room, use its returned room ID to check open slots, then request a disposable booking. | Scheduling service log, actual returned slot, single controlled test booking after switch and assignment enable the operation and a separate workspace trace. |

Run the following **for each application** with separate workspaces and actual API services. Example nouns belong in demo data only. If only one test number is available, use explicitly approved sequential bindings and verify isolation across the switch. Keep real mutations limited to disposable data with explicit authorization.

1. Create the workspace on the private dashboard. Verify the other workspace is invisible. Import the application's specification and review the normalized operations.
2. Generate tools, configure the approved origin and credential reference, test an actual read and enable only selected capabilities. Verify an invalid input sends nothing.
3. Generate at least two specialists. Customize one and create a manual agent. Grant minimal access, assign a scoped knowledge source and confirm an unrelated document cannot be returned.
4. Test agents in the playground. Clarify a missing input, perform the dependent lookup and compare both returned identifiers with the application logs. Deny one proposed sandbox action. Approve a separate harmless intent exactly once.
5. Publish and deploy the website snippet and WhatsApp binding on the approved host. Execute actual application reads through **both** channels. Confirm channel history, source evidence and route selection. A text response alone does not prove an API call.
6. Pause a specialist, revoke a grant and replay an inbound fixture. Ensure no stale execution or duplicate effects. Restart, verify persistence and inspect redacted traces and latency.
7. Save sanitized results and scope limitations. Repeat the second application without changing platform source. Check that the first application's credentials, results, tool grants and conversation history remain inaccessible.

**Release rule.** Require the scheduled P0 cases, including S03 and both E01 and E02, to pass. Conditional parts apply only when their feature ships. A simulated provider cannot satisfy M03 or D02. Record a partial demo explicitly if an external gate is blocked. Rerun affected cases after any late fix or optional change.

### WhatsApp supervisor regression

Run `python -m pytest -q tests/test_whatsapp_routing.py tests/test_workspace.py tests/test_baseline.py --postgres` with the disposable cluster setup. Check both challenges, signed delivery, two local HTTPS reads, removal of a specialist, sender separation, concurrent duplicate delivery, recovery across two application lifecycles and uncertain sends. The planner and Meta send are simulated. M03 still needs live authorization.

The WhatsApp routing suite also checks Knowledge, API and Hybrid labels, selection persistence, stale document revisions, switched-off agents, scoped retrieval, foreign results and legacy API grants. Scripted routing and fixture answers do not establish live retrieval quality.

Private Test chat regression in tests/test_runtime.py covers a published document specialist alongside two API specialists. Verify the chosen agent, scoped document IDs, absence of API calls and immediate exclusion after pause. The optional local model test checks the routing decision with a synthetic handbook and simulated retrieval.

Repeat private document routing with extra model arguments for query, filename, agent and document IDs. Confirm retrieval receives the user's question and only the authorized agent and documents. Neither API should be called.

Test named document priority with an API-biased proposal, mixed capitalization, punctuation and a longer unrelated filename. Verify the exact match bypasses planning and both API fixtures.

Check terminal logs for GET and POST with Uvicorn access logging enabled and disabled. Expect one line per response with no synthetic query, path parameter, header or payload values. Verify signed webhook queue, duplicate, supervisor, tool and send acceptance markers with mocked delivery.

Replay a signed WhatsApp question with a missing final s in an assigned filename. Verify retrieval from the unique assigned document, denial for an API-only grant, and no planner calls or API traffic for unknown or ambiguous supported filenames.

### T08 website checks

Run tests/test_website.py and tests/test_website_browser.py on disposable PostgreSQL with STUDIO_TEST_CHROME set. Include tests/test_dashboard.py for snippet generation. Browser tests use separate loopback origins and a temporary Chrome profile. Scripted planning selects two real local TLS reads. Verify correct mapping, inert welcome markup, frame reload with no repeated reads and a second visitor with no history. Exercise origin, disabled state, expiry, forged inputs, quotas, stale settings, single-agent scope and pause denials.
