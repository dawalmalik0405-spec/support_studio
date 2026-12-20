# Support Studio product requirements

**Phase** — Hackathon MVP, 38 elapsed hours available for implementation planning. No product implementation has been approved in this documentation session. [TASKS.md](TASKS.md) governs sequencing and deferrals. [PROGRESS.md](PROGRESS.md) records what has actually run.

## Purpose and users

A developer with an existing REST application currently has to write custom tool definitions, routing, channel handlers and permission checks for each assistant. Support Studio should derive a working assistant from an API description, let the developer review its authority and expose the same behavior on a website and WhatsApp. A second application in a different industry must work without changing platform code.

| Actor | Need | Current boundary |
|---|---|---|
| Developer or workspace operator | Import APIs, correct mappings, test, publish, inspect runs and pause access | One trusted operator on a private management surface |
| Workspace operator | Configure destinations and credentials, then enable and assign intended operations | The operator controls the tool switch and agent assignment. Separate reviewer accounts are deferred. |
| Website visitor or WhatsApp participant | Ask questions, provide missing inputs and receive accurate results | Anonymous, deployment-scoped session with only explicitly public capabilities |
| Future organization owner, administrator, editor and auditor | Manage members, credentials, policy and evidence | Production roles only. No sign-in or role-management screens now. |

### Scope decision

The latest instruction defers **all platform user authentication**, including login, account creation, SSO and authenticated widget identity. Workspace isolation, tool authorization, provider OAuth, API credentials and webhook authenticity remain mandatory. Run the dashboard privately. A tool is callable by an agent only when its switch is enabled and that agent revision assigns it; deployment/channel grants are checked at dispatch. There is no separate approval step in this MVP. Enabling a mutating tool for a public website or WhatsApp agent lets anonymous participants trigger that operation, so operators must enable only APIs and operations they intend to expose.

**P0** is the smallest complete integration. **P1** adds differentiation if the P0 path is stable. **P2** is approved backlog beyond the scheduled slice. Future production requirements are separate. These labels describe targets, not existing features.

## User journeys

1. **Integrate** — Establish an isolated workspace, upload a specification, review extracted operations and disabled tools, select a permitted destination, attach credentials by reference and run a real test against a controlled application.
2. **Compose** — Generate agents from operation groups, edit or create a specialist manually, assign tools and eligible knowledge, preview instructions, test a draft privately, then publish. A pause must remove it from new routing decisions.
3. **Serve** — Create a deployment, copy the website snippet or bind an approved WhatsApp number, ask a question, supply missing parameters and receive the result or an honest failure. The same runtime enforces both channels' policies.
4. **Control access** — Test the configured operation, then use its switch and agent assignment to control runtime availability. Inspect the run, timing and outcome. Website and WhatsApp visitors can invoke enabled tools assigned to their deployment agents.
5. **Prove portability** — Repeat with the second demo application using only configuration. Demonstrate that one workspace cannot discover the other's tools, data or history.

## Functional requirements

| ID | Essential behavior and acceptance | Additional approved scope |
|---|---|---|
| F01 · API Hub | **P0** Upload bounded OpenAPI 3.0 JSON/YAML. Extract servers, operations, methods, parameters, required fields, request bodies, response schemas and security declarations. Resolve bounded local references. Report unsupported constructs by path. Operator configures the destination and credentials. | **P1** Suggest dependencies. **P2** Add trusted URL import, Swagger 2 normalization, OpenAPI 3.1 compatibility and manual REST configuration via the same validator. |
| F02 · Tools | **P0** Produce editable, versioned, disabled tool definitions with deterministic IDs, input/output contracts and credential references. Permit tests, enable/disable and assignment. Pin method, path and origin. Support declared GET, POST, PUT, PATCH and DELETE operations with bounded path/query arguments and JSON bodies. A configured test sends the actual method. The tool switch and agent assignment control runtime access; operation and destination policy is rechecked before each dispatch. | **P2** Extend authentication schemes, request types and methods after transport and policy tests. |
| F03 · Agent Studio | **P0** Group tools by tags or path capabilities and generate editable draft specialists. Support custom names, descriptions, instructions, responsibilities, tone, allowed tools and knowledge scope. Require operator review. Draft, published and paused states govern routing. Record a revision on change. | **P2** Version comparison and configuration rollback. |
| F04 · Supervisor | **P0** Discover eligible published agents dynamically for each run. Route by capabilities, validate model proposals, share only allowed structured results, support one bounded two-step handoff and ask for missing inputs. Cap steps and reject cycles. No application-specific routing code. | **P1** Suggest mappings using compatible schema fields. **P2** Infer longer workflows and parallelize independent reads only when safe. |
| F05 · Permissions | **P0** Intersect workspace, deployment, agent, tool and operation policy in backend code. Deny by default. Require the tool switch and an explicit agent assignment for runtime access, recheck deployment/channel grants immediately before execution and persist outcomes. No separate approval flow is used in this MVP. Operators must account for the fact that enabled write tools can be invoked by anonymous channel participants. | **Production** Add named principals, delegated scopes, reviewer roles and enforceable separation of duties. |
| F06 · Knowledge | **P0** Preserve Drive and local parsing. Treat each agent's selected sources as its first knowledge base. Return only available, authorized content with source metadata. Exclude missing, revoked or stale versions. Scope lexical search and vectors identically. Disable knowledge responses if readiness fails. | **P2** Add named, reusable knowledge bases with explicit agent assignments and tested access changes. |
| F07 · Website | **P0** Persist a deployment, allowed origins, title and accent. Generate a copyable JavaScript snippet containing only a public deployment reference. Embed an isolated chat surface, restore bounded session history and execute approved APIs through the supervisor. Reject disabled deployments. | **Production** Add server-verified end-user context and per-user application access. |
| F08 · WhatsApp | **P0** Bind a verified Meta phone to a workspace deployment, validate subscriptions and signed events, resolve each change independently and persist unique message IDs. Handle text via the shared runtime. Record send status and avoid duplicate replies. | **P2** Add supported list and button interactions, verified reply mapping and a text fallback. |
| F09 · Controlled UI | **P0** Safe text and a fixed private management control surface. **P1** Validate a closed JSON union for information/product cards and tables. Render only predefined React components with escaped values. | **P2** Add interactive forms and visitor confirmation buttons. Form submission and confirmation must repeat server checks. No generated HTML, scripts or dynamic code. |
| F10 · Playground and monitoring | **P0** Test individual tools, selected drafts and published routing. Show actual selected agents, executed tools, status, safe errors, latency and tool execution events. Persist conversation, run and step history. Derive basic usage counts from actual records. | **P2** Add richer filtering, aggregated usage views and retention controls. Never expose hidden model reasoning. |
| F11 · Operations | **P0** Reproducible private deployment, secrets supplied outside source control, migrations, readiness, restart checks, structured logs and a rollback procedure. Deploy on an authorized target only. | **Production** Automated delivery, monitored backups and disaster recovery. |

## Quality and safety requirements

- Persist workspace-owned agent, tool, knowledge, deployment, conversation and execution configuration. Use additive migrations. Existing Drive, WhatsApp and chat behavior must have regression coverage before replacement.
- Authenticate downstream services independently of visitors. Keep encrypted credential references out of generated schemas, traces and client bundles. Treat every specification, retrieved document, tool response and chat message as untrusted.
- Limit file size, schema expansion, destinations, request duration, response bytes, output fields, conversation history and run depth. Never follow unapproved redirects. Retry only bounded safe reads. Surface an uncertain write as unknown until reconciled.
- Confirm actual API execution using application-side evidence. A tool selection, generated answer or successful model response alone does not establish execution. Log durations and correlation IDs without private payloads. Show accessible text fallbacks and actionable failure states.
- Protect the deadline by dropping optional scope first. Do not weaken workspace isolation, channel grants, destination validation or secret handling to save time.

## Release acceptance

All P0 items must have evidence in [TEST_PLAN.md](TEST_PLAN.md). The full demonstration requires two distinct controlled applications, isolated workspaces, reviewed generated tools and specialists, a custom agent, an actual dependent API call, a denied action, one controlled write operation gated by an enabled tool switch and agent assignment, isolated knowledge, a working embedded widget and verified WhatsApp delivery through the same runtime. Pause or disable a capability and prove it stops working. Confirm persistence after restart, a sanitized execution trace and a reachable approved deployment.

If live provider access, infrastructure authorization or execution evidence is missing, label the result a local or simulated demonstration and leave the corresponding acceptance gate open. A successful P1 demo does not offset a failed P0 gate.

## Exclusions and roadmap

Excluded from this cycle are voice, continual reinforcement learning, automatic API adaptation or repair, mobile SDKs, a public developer Agent API, subscriptions, billing, unnecessary microservices and an advanced visual workflow builder. Dashboard, widget and webhook endpoints are internal integration surfaces. No general-purpose public tool execution endpoint.

After the pilot, prioritize authenticated organizations and memberships, production provider onboarding, audited tool grants, robust job recovery, independent security review and measured service objectives. Then expand API compatibility, reusable knowledge, workflow discovery, channel interactions and operational reporting. Reassess storage, model hosting and scaling from measured load before changing the stack.
