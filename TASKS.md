# Support Studio implementation checklist

- [ ] Amplify public preview — local archive verified. Manual upload and public URL verification pending. No public management access.

- [x] T13 private EC2 React dashboard and SSH tunnel. [ ] Verify workspace in the operator browser, publish agents, authorize public HTTPS channel ingress and verify live delivery.

- [x] T07/T13 EC2 backend — Private FastAPI installed, cloud PostgreSQL and restored Chroma checked, both model services connected, restart verified. [ ] Private frontend, public HTTPS channel routes, published agent and live delivery acceptance remain.

- [x] T07/T13 private model services — Verified EC2 CPU inference, restart, managed clients, synthetic scoped retrieval and routing. [ ] Measure memory with API and OCR loaded, verify actual restored index and complete deployed channel checks.

- [x] T07/T13 RAG snapshot transferred and verified against EC2 PostgreSQL. [ ] Bind the deployed runtime to the restored directory, verify native Linux retrieval, restart and check drift before cutover.

- [x] T13 PostgreSQL copy — Verified and promoted EC2 database snapshot. [ ] Recheck for source drift before runtime cutover, configure secrets separately, move RAG files and verify application access.

- [x] T13 hackathon database preparation — Verified private PostgreSQL 18 on existing EC2. [ ] Confirm source data, protect backups and rehearse the actual restore before cutover.

- [x] Knowledge follow-up — Workspace Google Drive disconnect, reconnect and retained knowledge tested with synthetic OAuth.

- [x] T07/T13 storage preparation — Configurable RAG volume, aggregate inventory, disposable PostgreSQL and Chroma restore rehearsal. [ ] Verify intended demo dataset, provision authorized cloud resources and migrate. No live cutover.

- [x] T02/T04 UI follow-up — Compact API Hub with padded panels and saved API shortcuts. Agent Studio exposes confirmed deletion for saved agents through the existing workspace endpoint.

**Five-hour submission window** — [x] T09/T12 demo pass. Responsive navigation and dashboard, direct chat selection, channel review notices and WhatsApp disconnect verified with fixtures. [Three-minute recording guide](DEMO_3_MIN.md) prepared. Recording, submission, live checks and T13–T15 remain open. Reserve at least 90 minutes for recording and submission.

Follow the [20-day demo plan](HACKATHON_PLAN.md) for the next sequence. UI polish comes first, then storage, AWS CPU inference and deployment readiness. Implementation and provisioning remain pending.

[Requirements](PROJECT_SPEC.md) · [Architecture](ARCHITECTURE.md) · [Evidence and blockers](PROGRESS.md) · [Test cases](TEST_PLAN.md)

## Capacity and execution order

Assume **one developer** and **38 elapsed hours** from implementation start. No submission timestamp was provided. T00 through T05 and the user-approved read-only T08 website integration are complete. The table preserves the original allocations. After T08 the remaining scheduled work is 11 P0 hours and 1.75 conditional P1 hours. See [PROGRESS.md](PROGRESS.md) for actual time and open gates.

| Allocation | Hours |
|---|---:|
| P0 scheduled minimum | 22.25 |
| P1 conditional work | 1.75 |
| P2 scheduled | 0 |
| Sleep, meals and breaks | 10 |
| Protected recovery and submission buffer | 4 |
| **Total elapsed** | **38** |

- **P0** means essential to the complete end-to-end demonstration. **P1** means a differentiator. **P2** means optional backlog after P0 and P1 stabilize. Estimates are aggressive timeboxes for small slices, including their tests. They are not measured delivery rates.
- **Suggested clock** — Hours 0–11.5 cover T01–T06. Hours 11.5–21.5 reserve off-duty time, which may be split across the day. Hours 21.5–32.25 cover T07–T09 and T12–T15. Hours 32.25–34 are conditional T10–T11. Hours 34–38 remain protected, with two hours for recovery and two for final verification, packaging and submission. Do not submit externally without authorization.
- T01 checks dependencies and provider readiness early. Work on only one approved task at a time. Follow dependency order, not numeric order. If access is blocked, keep the blocked task open and request approval for a dependency-independent next task. Never substitute a mock for a live acceptance result.
- Drop T10 and T11 first if a task overruns. A local-only demo, unavailable RAG, missing WhatsApp delivery or unverified deployment is a partial result. Document it and seek a scope decision. Do not quietly reduce P0, weaken safeguards, consume rest time or provision cloud resources.
- Paths marked **new** are proposals. Test IDs link to [TEST_PLAN.md](TEST_PLAN.md). Each row is an acceptance checklist. After execution, record actual hours and evidence in PROGRESS.md, then change status only when the required cases pass.

Verified terminal diagnostics follow-up for T05 and T09 covers sanitized HTTP and processing events. Full playground work remains in T12.

## P0 · Essential path

- [x] T05 follow-up. Scope private Test Chat to one published agent's tools, knowledge and conversation (A02, S01).

- [x] T04 follow-up. Verify publication and discovery with enabled local tools and reject stale assignments (A01, S01).

| ID · status | Priority | Hours | Depends on | Task and relevant files | Acceptance criteria | Required tests |
|---|---|---:|---|---|---|---|
| T00 · [x] Verified | P0 | 0 | — | Repository audit and baseline evidence. `SUPPORT_STUDIO_AUDIT.md`, `README.md` | Source inventory, startup boundaries, verified defects and gaps recorded. This closes the audit only. | B00 |
| T01 · [x] Verified | P0 | 1.5 | T00 | Establish a safe execution baseline in `app.py`, `studio/scope.py`, `frontend/src/main.jsx`, `frontend/src/workspace.js`, `data_connection/db_models.py`, `rag/`, `alembic.ini`, `migrations/`, requirements and `tests/`. | Disposable PostgreSQL, Chrome bootstrap and session reuse, no GET provisioning, cleanup and schema checks passed. Readiness findings and external dependencies recorded in PROGRESS.md. | B01, S01, S03, D01 for current resources. 19 passed. |
| T02 · [x] Verified | P0 | 2 | T01 | Upload and preview OpenAPI 3.0 JSON/YAML in `studio/api_hub/`, `studio/models.py`, `frontend/src/features/ApiHub.jsx` and migration 0002. | Library and rooms fixtures imported. Verified methods, paths, parameters, bodies, responses, security, rejection cases and workspace revisions on disposable storage. Catalog installed locally during the approved WhatsApp repair. | I01, I02, S01. Full suite 45 passed. |
| T02 follow-up · [x] Verified | P0 | Included in T09 routing | T02 | Repair existing ownership and enforce one workspace per WhatsApp phone. | Checked adoption and migration 0003 applied locally after encrypted backup and restoration rehearsal. Save, bootstrap and mixed batch guards tested. Remaining T09 work stays pending. | S01, D01, partial M01. Full suite 47 passed. |
| T03 · [x] Verified | P0 | 2.5 | T02 | Generate disabled tools, edit, switch, delete and test declared REST operations. `studio/tools/`, `studio/policy/`, `frontend/src/features/Tools.jsx`, migration 0004. | Two approved temporary HTTPS applications received verified reads. Invalid arguments, disabled tools and unauthorized destinations rejected. Configured tests send actual requests. Runtime calls require the enabled tool switch and explicit agent assignment. | I03, X01 (reads), X02, X03, S01. Full suite 58 passed. |
| T03 follow-up · [x] Verified | P0 | Within T03 | T03 | Connect once per API revision from the private dashboard and test independently of the agent switch. | Chrome verified connection and testing while off. Controlled HTTPS GET verified. Origin, ownership, DNS and stale revision checks retained. | I03, X01 (reads), X02, S01. Full suite 59 passed. |
| API deletion · [x] Verified | P0 | Within T03 | T03 | Delete one saved OpenAPI revision with confirmation. | Verified cancellation, workspace isolation, related tool and credential cleanup, retained revisions and clean reimport. | S01, I01. Full suite 60 passed. |
| T03 connection options · [x] Verified | P0 | 1.5–2.5 | T03 | Approved early T16 OpenAPI 3.1 subset, missing response schemas, Public API and API Key choices, restricted local GET testing and connection test. | Verified 9 operations from the supplied download offline, local HTTP and HTTPS fixtures, browser controls and database migration 0005. | I01, I02, I03, X01 reads, X02, X03, S01. Full suite 63 passed. |
| T03 response detection · [x] Verified | P0 | Within connection options | T03 | Detect and review a missing response schema for an authorized GET. | Verified cancellation, confirmation and subsequent validation in isolated storage. Real local health GET passed. | I03, X01 reads, X03, S01. Full suite 65 passed. |
| T03 local tests · [x] Verified | P0 | 0.4 | T03 connection options | Allow dashboard tests of all declared REST methods against a directly entered loopback URL, using encrypted API-key or bearer credentials without per-target launcher flags. | Synthetic GET, POST, PUT, PATCH and DELETE executed once with bounded inputs against loopback and HTTPS fixtures. Switch and assignment gate runtime dispatch. | X01 local reads and sandbox writes, X03, S01. Full suite after runtime operation support: 95 passed, 5 skipped. |
| T03 local chat [x] | P0 | Included | T03 | Allow 90 seconds for local dashboard POST tests. | Slow reply, upstream HTTP error and event stream exercised on loopback. | X03 |
| T03 methods (verified) | P0 | Included | T03 | Configure authentication and test declared GET, POST, PUT, PATCH and DELETE operations. | Synthetic loopback and HTTPS fixtures verified actual requests, including runtime POST through an enabled assigned tool. No user live API was called. | I03, X01, X02, S01 |
| T04 · [x] Verified | P0 | 1.5 | T03 | Agent Studio, API suggestions, manual drafts, versioned tool and file assignments, publish and pause. | Two API catalogs and tag grouping verified. Foreign references denied. Published discovery reflects stale grants and pauses. Migration 0006 rehearsed and applied locally. | A01, S01, D01. Full suite 76 passed. Supervisor execution remains T05. |
| T05 · [x] Verified | P0 | 2 | T04 | Private supervisor with published document and API routes, scoped conversations and runs, bounded evidence and explicit two-step handoffs. | Local Qwen completed single and dependent reads over temporary HTTPS. Tested filename variants, unavailable files, clarification, ignored document arguments, malformed input, stale grants and isolation. Migration 0007 applied after rehearsal. | A02, A03, S02, O01 reads. Full suite 83 passed. |
| T06 (superseded) | P0 | 0 | T05 | Separate approval UI and approval gates are removed from this MVP. Tool switch plus agent assignment controls runtime access, with channel/deployment checks. | Disabled/unassigned denial and enabled/assigned controlled write verified. | X01, A01, S02 |
| T07 · [ ] Pending | P0 | 1.5 | T05 | Prove cold Qwen retrieval and filter active knowledge per workspace and agent. `rag/managers/`, `rag/document_parsing/`, `rag/services/rag_service.py`, **new** `studio/knowledge.py` | Real embeddings work without an unexpected download. Source replacement, removal and revocation exclude old content. No global fallback. Keep unavailable retrieval disabled if tests fail and record the blocker. | K01, K02, K03, S01 |
| T08 · [x] Verified locally | P0 | 1.75 | T05, switch and assignment policy | Website settings, generated snippet, isolated iframe and visitor history in `frontend/src/features/WebsiteChat.jsx`, `studio/channels/widget/`, `studio/channels/web.py`, migration 0009. Chrome and PostgreSQL checks passed. | A separate page embeds chat, queries a real application and resumes only its own session. Wrong origins and disabled deployments fail. No management credentials in the snippet. | W01, W02, S01, U01 |
| T09 · [ ] Partial | P0 | 2.25 | T05 | Supervisor routing, Knowledge/API/Hybrid switches and replay inbox verified with fixtures on 0008. Channel signature/replay and delivery acceptance remain open. `app.py`, **new** `studio/channels/whatsapp.py`, `studio/jobs.py`, `migrations/` | Authorized number maps to scoped runtime. Reject invalid signatures and unknown bindings. Replays and restarts do not duplicate work. Verify with fixtures here. Live delivery is a T13 release gate. | M01, M02, S01 |
| T12 · [ ] Pending | P0 | 1.5 | T05 | Extend existing test chat to run one tool or draft privately and show recorded steps, errors, latency and usage. `frontend/src/App.jsx`, **new** `frontend/src/features/Playground.jsx`, `studio/runtime/` | Trace matches actual requests, model selections, tool execution outcomes and failures. Show a safe empty state. No hidden reasoning, secrets or fabricated outcomes. | O01, O02, P01 |
| T13 · [ ] Pending | P0 | 1.75 | T07, T08, T09, T12 | Package and deploy on an authorized host, preferably existing AWS EC2. **New** `Dockerfile`, `compose.yaml`, `docs/runbook.md`. Inspect `frontend/vite.config.js` and model managers | Confirm target and deployment authorization first. Verify private administration, limited public ingress, persistent data, compatible inference, readiness and restart. Prove live text delivery with permission. Local packaging alone leaves deployment open. | D01, D02, M03, S03 |
| T14 · [ ] Pending | P0 | 1.5 | T13 | Run two-application release rehearsal. **New** `tests/e2e/`, `frontend/tests/`. Record results in `PROGRESS.md` | Both controlled apps work through both channels. Verify isolated histories, a dependent call, enabled and disabled tool behavior, pause, replay and trace accuracy. No real customer data. | E01, E02, S01, O02 |
| T15 · [ ] Pending | P0 | 0.5 | T14 | Prepare reproducible handoff and demo. `README.md`, `PROGRESS.md`, `TASKS.md`, **new** `docs/runbook.md` | Operator can repeat setup and demonstrate both applications. Record deployment evidence, safe rollback, known limitations and submission checklist. Never label partial delivery complete. | D02, E02 |

## P1 · Conditional differentiators

| ID · status | Priority | Hours | Depends on | Task and relevant files | Acceptance criteria | Required tests |
|---|---|---:|---|---|---|---|
| T10 · [ ] Conditional | P1 | 0.75 | T15 | Suggest compatible producer and consumer fields. **New** `studio/api_hub/dependencies.py`, `frontend/src/features/ApiHub.jsx` | Display typed candidates with evidence, ambiguity and manual review. Never autoexecute. | I04, A03, E01 |
| T11 · [ ] Conditional | P1 | 1 | T15 | Add validated cards and tables to both web surfaces. **New** `studio/runtime/responses.py`, `frontend/src/ui/` | Same schema and safe renderer in both views. Invalid payloads fall back to text. Recheck deployed build if changed. | U01, U02, W01, D02 |

## P2 · Unscheduled estimates beyond the 38-hour plan

Each P2 item also requires stable P0 and P1. Hours below must not be counted in the scheduled 24 hours. Re-estimate after the pilot.

| ID · status | Priority | Hours | Depends on | Task and relevant files | Acceptance criteria | Required tests |
|---|---|---:|---|---|---|---|
| T16 · [ ] Backlog | P2 | 5 | T10, T11 | URL import, Swagger 2 and manual REST entries. OpenAPI 3.1 subset moved to the approved T03 follow-up. | Equivalent operations normalize consistently. URL fetch obeys execution egress policy. | I01, I02, X02 |
| T17 · [ ] Backlog | P2 | 4 | T10, T11 | Reviewed workflow discovery and independent parallel reads. **New** `studio/runtime/` | Bounded acyclic plans, typed edges and deterministic merges. No concurrent writes. | I04, A02, A03 |
| T18 · [ ] Backlog | P2 | 3 | T10, T11 | Typed forms, confirmations and WhatsApp interactions. **New** `frontend/src/ui/`, `studio/channels/` | Action IDs expire, fields revalidate and visitor confirmation cannot grant authority. | U02, P02, M02 |
| T19 · [ ] Backlog | P2 | 4 | T10, T11 | Named knowledge bases, grants and revision history. **New** `studio/knowledge.py`, `studio/agents/`, `migrations/` | Reassignment immediately changes authorized results. Historical versions are reviewable. | K02, K03, A01, S01 |
| T20 · [ ] Backlog | P2 | 3 | T10, T11 | Optional approved model adapter and usage filters. **New** `studio/runtime/`, `frontend/src/features/Playground.jsx` | Verify provider access, privacy authorization, structured choices, honest failures and usage counts while preserving local operation. | A02, O01, O02 |

User authentication remains deferred outside this checklist. A public multi-tenant release requires a separate identity and security workstream. No task authorizes provisioning, external communication, paid usage or a commit.
