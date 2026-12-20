# Support Studio

## Current AWS hackathon deployment

The current deployment places FastAPI, PostgreSQL 18, the RAG/Chroma store, Qwen chat and embedding services, and Nginx on one EC2 instance in the Mumbai region. AWS Amplify hosts the React/Vite frontend. The EC2 address and Amplify hostname can change, so use the active values shown in AWS rather than treating example addresses as permanent.

### EC2 services and paths

The systemd unit files are in `deploy/systemd/`. The deployed backend is under `/opt/support-studio/app`, the dashboard under `/opt/support-studio/dashboard`, and the Python environment under `/opt/support-studio/venv`. Persistent RAG data is under `/var/lib/support-studio/rag`. PostgreSQL uses a local Unix socket and peer authentication.

Check the cloud services with:

```bash
sudo systemctl is-active nginx studio-api studio-dashboard studio-chat studio-embed
sudo pg_lsclusters
sudo ss -lntp
```

Only Nginx should accept public HTTP and HTTPS connections. Keep PostgreSQL, FastAPI, and model service ports private. Nginx should proxy dashboard API paths to FastAPI and serve the dashboard files. Validate Nginx changes with `sudo nginx -t` before reload. Back up PostgreSQL and persistent RAG data before migration or recovery work.

Backend secrets belong in the root-only `/etc/support-studio/backend.env`, never in Git or the frontend bundle. The API service runs as `support_studio`. Do not print environment files while diagnosing deployment problems.

### Amplify frontend

The frontend source is in `frontend/`. Amplify uses `frontend/amplify.jsonc` to install dependencies, build Vite output, and configure frontend routes. Configure the production environment variable `VITE_API_BASE_URL` to the EC2 HTTPS origin with no trailing slash. Its scope must include the frontend build. Create a new production deployment after changing environment variables or routes, then hard-refresh the site.

The Amplify app hostname is the public frontend link. Nginx on EC2 serves the API and integration endpoints. A browser request to `/undefined/...` means `VITE_API_BASE_URL` was absent during the frontend build. A CORS error means the Amplify origin is missing from the FastAPI allowlist. A 404 on a JS/CSS asset means the Amplify artifact is incomplete or the wrong ZIP type was selected.

This hackathon instance has no user login. Anyone who can reach the management dashboard can use its agent, workspace and integration controls. Treat it as a temporary demo and stop or restrict public access after the event. Do not store production customer secrets in this demo workspace.

### Google Drive OAuth

The Google OAuth web client must contain the exact redirect URI sent by the backend. The callback is configurable through backend-only `GOOGLE_REDIRECT_URI`; local development defaults to `http://localhost:8000/google/callback`. For the hosted dashboard, configure the backend with the hosted callback URL and add that exact URL under **Authorized redirect URIs** on the same Google client used by the backend. The Amplify callback route in `frontend/amplify.jsonc` forwards `/google/callback` to the EC2 callback endpoint. Redeploy Amplify after changing the route.

For hackathon demonstrations, use the Google account `dawalmalik0405@gmail.com` to authorize Google Drive. This is the demo account email only; testers must sign in to Google themselves. No password or OAuth token is stored in this repository.

Google Picker also needs the Amplify site origin in the browser API key’s website referrer restrictions, and the Picker API enabled. Never put the OAuth client secret, token encryption key, or backend credentials in Amplify frontend variables. A Google `redirect_uri_mismatch` means the request URI and saved client URI differ. A callback 404 means the Amplify route has not reached an active deployment.

### WhatsApp and website chat

The Meta webhook callback is `https://<EC2-HTTPS-host>/whatsapp/webhook`. Configure the matching verify token in Meta and subscribe to `messages`. Keep Meta secrets and access tokens on the backend. Website widgets use the deployment script and key provided in Website Chat. Confirm Nginx and API readiness before testing either channel. Local tests do not verify delivery from Meta.

### SSH dashboard access

To open the EC2-hosted dashboard through a local SSH tunnel, run this in PowerShell and keep that terminal open:

```powershell
ssh -N -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes -L localhost:5173:127.0.0.1:5173 -L localhost:8000:127.0.0.1:8000 -i "$HOME\Downloads\support-studio-key.pem" ubuntu@YOUR_EC2_HOST
```

Then open `http://localhost:5173`. Use the Amplify hostname for the hosted frontend.

For the optional public API explorer run `npm --prefix frontend run build:demo`. Zip the contents of frontend/demo/dist with index.html at the archive root for Amplify manual deployment. Keep frontend/dist private.

### View the private cloud dashboard

Open http://localhost:5173 with the original browser profile while the SSH forward is running. Keep local Vite and FastAPI stopped. To reconnect after reboot, run the following in PowerShell with the verified host and keep that terminal open.

```powershell
ssh -N -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes -L localhost:5173:127.0.0.1:5173 -L localhost:8000:127.0.0.1:8000 -i "$HOME\Downloads\support-studio-key.pem" ubuntu@YOUR_EC2_HOST
```

Closing the tunnel only ends operator access. The dashboard serves the production dist directory under /opt/support-studio/dashboard with its own unprivileged systemd service. Never publish this operator bundle or management routes.

### Private EC2 backend

The Ubuntu host runs the single-worker unit in deploy/systemd/studio-api.service with Python 3.12 in /opt/support-studio/venv and backend files in /opt/support-studio/app. Install requirements.txt, the matching RapidOCR assets and tokenizer cache before making the runtime read-only. Provision only session signing, application encryption and Google OAuth client settings in the root-only EnvironmentFile. Keep it outside the repository. The service account uses PostgreSQL peer authentication. Preserve a separate storage copy before any restart that can reconcile the index.

On EC2 run `systemctl is-active studio-api` and `curl -fsS http://127.0.0.1:8000/ready`. Keep this port private. To pause backend processing use `sudo systemctl stop studio-api`. This leaves PostgreSQL and the two inference units running. Changes made in the local checkout do not update EC2 automatically.

### EC2 model services

The EC2 host uses the two units under `deploy/systemd/`. Both use the Linux x86-64 CPU build of llama.cpp b13548 under /opt, plus the same GGUF filenames and bytes used on Windows under the service account's models directory. Keep weights root-owned with group read access for the service group. Keep the binaries read-only to both dynamic service users.

On the application host, check `systemctl is-active studio-chat studio-embed` and `systemctl is-enabled studio-chat studio-embed`. The two health endpoints are loopback-only on ports 8080 and 8081. Never open these ports to the web. On a fresh install after provisioning the runtime, models and accounts, place both unit files in /etc/systemd/system, run `sudo systemctl daemon-reload` then `sudo systemctl enable --now studio-chat studio-embed`.

Set `STUDIO_MODEL_MODE` to `service` for the backend on the same host. This checks the expected alias at startup and readiness and leaves model lifecycle to systemd. A container's default loopback cannot reach host services. Leave the variable unset for the existing Windows process manager. If the host services are unavailable, restore them before starting the API. There is no automatic hosted model fallback.

### EC2 hackathon database

The migrated RAG snapshot is under `/var/lib/support-studio/rag` on the EC2 disk. Set STUDIO_RAG_ROOT to that directory when configuring the service. The registry is in `data/documents.sqlite3`, vectors in `data/chroma`, and local uploads in `uploads`. Keep this directory private and back it up separately from PostgreSQL. Restore from the Windows account-protected tar backup using the same DPAPI procedure as the database backup, unpacking into an empty staging directory. Check for newer changes before replacing any copy.

After SSH login, run `sudo -u support_studio env PGOPTIONS=-cdefault_transaction_read_only=on psql -X -d supportstudio` to inspect the self-hosted database with read-only transactions by default. Use `\dt` for tables, `SELECT count(*) FROM agents;` for an aggregate and `\q` to exit. Avoid dumping credential or conversation rows. This is a point-in-time copy. Changes on the laptop do not propagate.

The migration backup in the operator's Windows profile under SupportStudioBackups uses current-user DPAPI. On that Windows account, decrypt with ProtectedData.Unprotect using CurrentUser scope and no optional entropy. Pipe the binary result to pg_restore against a new empty database using the original migration procedure. Keep application encryption keys separate.

On the provisioned host run the backend and Alembic as the dedicated service user. Configure DATABASE_URI privately with the psycopg driver, local Unix socket and application database. Omit a network host and password. A local laptop connection string or container loopback will not reach this database. Verify with a read-only connection on the host before restoring. The remote RDS guidance below applies only if using a separate managed database.

### Disconnect Google Drive

Open **Knowledge → Disconnect Drive** beside **Check status**. Confirm to clear this workspace's stored Google account email and refresh token. Picker, new imports and sync require **Connect Drive** again. Already indexed knowledge remains available to agents and channels. Remove the source separately to withdraw it. This action leaves Google account permissions and original files unchanged. Operations already in progress can finish.

### Rehearse moving storage

1. Run `python -m studio.storage_check` from the project root with the intended private environment. It checks the current Alembic head, PostgreSQL counts and decryption of saved Drive, WhatsApp and tool credentials in a read-only transaction. It also checks the SQLite files. Counts include all workspaces. Chroma metadata counts alone cannot establish search quality or index completeness.
2. Confirm the expected agents and channels in the dashboard before freezing writes. Stop the backend and all writers before copying files. Take a private PostgreSQL custom-format dump and copy both `rag/data` and `rag/uploads` in full, including empty directories, to encrypted storage. Keep session and encryption keys separate from the dump. Retain the original installation unchanged.
3. Restore into an empty disposable PostgreSQL database with `pg_restore --exit-on-error --no-owner --no-acl`. Use an isolated configuration with `DATABASE_URI` pointing only to that database. For remote PostgreSQL require verified TLS and a trusted CA. Keep provider traffic blocked during rehearsal.
4. Set `STUDIO_RAG_ROOT` to the absolute parent of the restored `data` and `uploads` directories. Use a writable persistent disk and one application writer. Keep the same Chroma version and Qwen3-Embedding-0.6B Q8_0 weights. Omit this setting for the original laptop paths. A missing registered local upload on a custom volume stops startup to protect indexed documents.
5. Repeat the inventory and compare counts. Test scoped retrieval, a restart and removal of a synthetic source on the copy. Check that API destinations are reachable from the new host. A laptop loopback URL points to the new host after migration. Never enable both copies for live webhooks. Before cutover, rollback means stopping the copy and resuming the unchanged original. After new writes, reconcile changes before reverting.

For a synthetic rehearsal, configure `STUDIO_PG_BIN` to locate installed PostgreSQL utilities and run `python -m pytest -q --postgres tests/test_storage.py tests/test_baseline.py`. This creates a temporary loopback cluster. It does not migrate your installation.

Support Studio is a local-first support-agent demo. It connects Google Drive, parses and chunks selected documents, stores embeddings in a local Chroma database, and uses local Qwen GGUF models for retrieval and answers. A configured WhatsApp Cloud API test number can route incoming text messages to a selected agent.

This guide describes the current single-workspace development setup on Windows. It is not a production deployment guide. Google OAuth and Meta credentials belong to the developer running the app; WhatsApp currently uses a Meta test number and a temporary access token.

## Requirements

- Windows 10/11 and PowerShell
- Python 3.11 (the current app has been used with Python 3.11)
- Node.js with npm
- PostgreSQL database reachable from this computer (a hosted PostgreSQL database also works)
- A public HTTPS tunnel to port 8000 for Meta webhooks
- Several GB of free disk space for the local GGUF models

## Quick start

Run commands from the repository root (`D:\csagent` in the examples).

### 1. Get the project and install Python dependencies

```powershell
git clone <repository-url> csagent
cd csagent
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell prevents activating the environment, allow scripts for this terminal only, then activate it:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

### 2. Install frontend dependencies

Open another PowerShell terminal at the project root:

```powershell
cd frontend
npm install
```

### 3. Download the local LLM runtime and models

The app runs `llama-server.exe` locally. Download a Windows CPU build of [llama.cpp](https://github.com/ggml-org/llama.cpp/releases), extract it, and copy the contents of its `bin` folder into `rag/runtime/`. Keep the DLL files next to `llama-server.exe`. Confirm this file exists:

```text
rag/runtime/llama-server.exe
```

Download these GGUF model files into `rag/models/` with the exact filenames shown. They are large files and are intentionally excluded from Git.

```powershell
New-Item -ItemType Directory -Force rag\models | Out-Null
Invoke-WebRequest -Uri "https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf" -OutFile "rag\models\Qwen3-4B-Q4_K_M.gguf"
Invoke-WebRequest -Uri "https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/main/Qwen3-Embedding-0.6B-Q8_0.gguf" -OutFile "rag\models\Qwen3-Embedding-0.6B-Q8_0.gguf"
```

Expected paths:

```text
rag/runtime/llama-server.exe
rag/models/Qwen3-4B-Q4_K_M.gguf
rag/models/Qwen3-Embedding-0.6B-Q8_0.gguf
```

At startup the app runs the embedding model on `127.0.0.1:8081` and the chat model on `127.0.0.1:8080`. The local Chroma database is stored under `rag/data/chroma/` and is excluded from Git.

### 4. Configure environment variables

Create a `.env` file in the repository root. Do not commit it. Fill in the database and Google OAuth values using the following keys:

```dotenv
DATABASE_URI=postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require
SESSION_SECRET=replace_with_a_long_random_secret
GOOGLE_TOKEN_ENCRYPTION_KEY=replace_with_a_fernet_key

Client_ID=your_google_oauth_web_client_id
Client_secret=your_google_oauth_web_client_secret
```

Generate the two random secrets from the activated virtual environment:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Use the first output for `SESSION_SECRET` and the second for `GOOGLE_TOKEN_ENCRYPTION_KEY`. Keep the encryption key stable: the database stores Google refresh tokens and WhatsApp secrets encrypted with it, and they cannot be decrypted if this key is lost or changed. URL-encode special characters in the database username or password if needed.

Create `frontend/.env` with the Google Picker configuration and API address:

```dotenv
VITE_API_BASE_URL=http://localhost:8000
VITE_GOOGLE_API_KEY=your_google_api_key
VITE_GOOGLE_APP_ID=your_google_cloud_project_number
```

Vite reads these values when it starts, so restart the frontend after changing this file.

### 5. Prepare the schema

Only for a **fresh, empty** database selected by your local configuration, run:

```powershell
python -m alembic upgrade head
```

Do not initialize an existing installation as a fresh database. For an authorized migration, first back up the database and rehearse on a disposable restored copy. Offline SQL is available through `python -m alembic upgrade 0003_whatsapp_phone --sql` for fresh-install review only. Revision 0004 needs an online connection to generate disabled tools from existing imports. Pause imports during upgrades.

The online baseline checks schema compatibility and rejects partial installations, ambiguous bindings and mismatched ownership. Three known nullable legacy WhatsApp columns on agents are preserved. A verified existing schema still requires explicit consent. Only after review and authorization use `python -m alembic -x adopt_existing=true upgrade 0001_baseline` to record the revision. If it refuses, resolve the reported conflicts through a separately approved change. Never bypass checks with a blind stamp. Rolling back the application leaves the original tables in place.

After authorized baseline adoption and rehearsal, `python -m alembic upgrade head` adds the API catalog (0002) and exclusive WhatsApp phone ownership (0003). Baseline comparison leaves the retired `agent_whatsapp_connections` and `whatsapp_webhook_events` tables untouched. If duplicate phone IDs exist, stop, back up and rehearse reconciliation on a restored copy. Confirm the owner before removing a redundant binding. Never infer ownership from recency.

Use the original browser profile for WhatsApp settings. Saving the same phone ID updates that workspace’s connection. Another workspace receives HTTP 409. Do not clear cookies to resolve a conflict. A new browser profile cannot reclaim the existing connection.

### 6. Start the app

Terminal 1, from the repository root with `.venv` activated:

```powershell
uvicorn app:app --host localhost --port 8000 --no-access-log
```

Startup loads both local models and reconciles the local uploads index. Wait for `Application startup complete` and `Qwen3 model is ready`. Check `GET /ready` locally for model process health and access to the expected database columns. This does not test tokenizer availability, provider delivery or answer quality. Keep URL query strings out of access logs because provider callbacks may contain credentials.

At the default INFO level, Support Studio prints the HTTP method, route template, response status and time to response headers even with `--no-access-log`. A short request ID links related lines. Dynamic path values, headers, query strings and bodies are omitted. An unmatched or intercepted request can show `<unmatched>`. For WhatsApp, a webhook 200 acknowledges receipt. Look for the separate processing, supervisor, knowledge or tool events and the Meta acceptance line. Acceptance does not prove delivery. Agent and tool references are shortened IDs.

Terminal 2:

```powershell
cd frontend
npm run dev
```

Open the Vite URL printed in the terminal (normally `http://localhost:5173`). Use the same hostname consistently: the Google OAuth redirect is registered for `localhost`, and the frontend API URL above also uses `localhost`.

The interactive API reference is at `/docs` on the API server. Open the dashboard at `http://localhost:5173`. It sends a credentialed `POST /workspace/bootstrap` before loading data. Local management writes require that exact browser origin. Existing signed workspace cookies continue to work. Without a valid session, workspace reads return 401. This is a private development setup with no user login.

### Try API Hub

1. Start the updated backend and frontend as above. Select **API Hub**. Choose [library.json](examples/library.json). Expand GET and PUT to inspect the path ID, language choices, nested book body and responses. Expand the security declarations to see bearer authentication metadata.
2. Choose [rooms.yaml](examples/rooms.yaml). Expect one GET operation for availability, a required day parameter and an API key declaration. These examples use fictional hosts. No host is contacted.
3. With the catalog migration installed, select **Save API**, reload and reopen the saved revision. Saving the same file twice reuses the revision. Change the version in a copy and save it to create a new revision under the same title.
4. For a negative test, change the OpenAPI version in a copy to `3.2.0`. Expect an error at `$.openapi` with no save. Use only sanitized specs. Names, URLs, constraints and enum values are visible to the workspace.

To exercise saving without migrating your database, run `python -m pytest -q tests/test_api_hub.py` in the activated virtual environment.

### Delete a saved OpenAPI revision

In **API Hub**, select the title and revision under **Saved revisions**. Choose **Delete API revision**, check the title and revision number, then choose **Confirm deletion** or **Cancel**. Confirmation permanently removes the saved specification, its tools and their stored credentials. Other revisions, your original file and the external service remain unchanged. Saving the file again creates fresh disabled tools without credentials.

### Manage tools

Revision `0005_tool_options` is required. On an authorized, backed-up older installation, run `python -m alembic upgrade head` after rehearsal. Start the updated backend and open **API Hub**. Select a saved revision. Each operation starts with a tool switched off. Edit its name or description and save. Edits turn off the tool for review. **Delete** requires confirmation and permanently hides that tool from this revision, clears the binding and removes its encrypted credential. The imported specification and external application remain unchanged. Reimporting identical content reuses that revision.

Use the private dashboard to connect a trusted HTTPS service once for each saved API revision. No terminal step is required.

1. Under **Tools**, review the listed read operations and confirm the HTTPS base URL independently. Include a fixed path prefix if needed. Omit credentials, query strings and operation paths. A detected server is only a suggestion.
2. Select **Public API** for anonymous operations, **API Key** for a shared header or **Bearer Token** for bearer authentication. Check all listed paths before attaching a key. Use a restricted key header such as `X-API-Key` or `X-Service-Token`. Existing bearer or multiple declared schemes keep their dedicated fields. Click **Connect API**. Connecting validates the destination and saves settings. It does not verify upstream credentials.
3. Leave the switch off. Click **Test**, enter the arguments and choose **Run test** to send a real read request. Review the response and elapsed time. Testing does not grant agent access. Use the switch for workspace availability. Per-agent permissions are a separate task.
4. **Change connection** lets you update the URL or disconnect. Saving resets switches. Changing servers or disconnecting clears old credentials. A blank credential on the same server preserves the stored value. Use **Disconnect** to block further dashboard tests too.

For Tavily, reopen the saved Search revision or import [the Search subset](examples/tavily-search.openapi.json). Confirm the exact base `https://api.tavily.com`. Enter the key in **Bearer Token** without a prefix and choose **Connect API**. Use **Test**, set `body.query` and optionally `body.max_results` (1–5), then **Run test**. This sends a real search and may consume provider credits. Other declared methods can also be configured and tested against their API.

For a configured POST, PUT, PATCH or DELETE operation, choose **Test ? Run test**. This sends the request upstream using the saved credential and may change API data. Use synthetic values when testing. The tool switch controls whether assigned agents can call it; testing does not enable it.

The library and meeting room sample hosts are fictional. Leave them unapproved. Run `python -m pytest -q tests/test_tools.py` to try the temporary services with synthetic data. Local HTTP is accepted only for dashboard tests and agent calls targeting loopback; local writes may change data in your local application.

### Test a local backend

1. Run your own backend on `127.0.0.1:8001`. Start Support Studio and its frontend normally. No separate local target command or target/path flags are needed. (`python -m studio.local_dev` remains an optional simple app launcher with no target arguments.)
2. In **API Hub**, upload your OpenAPI 3.0 or 3.1 JSON/YAML file and save. Enter your backend's base URL, such as `http://127.0.0.1:8001`, then click **Connect API**. Declared API-key and bearer schemes use the corresponding credential field; an API without a declared scheme can use the API Key/Bearer selector. All declared methods can be tested locally and enabled for assigned agents, including writes that may change local test data. Keep the URL on `127.0.0.1` or `localhost`; local credentials are sent only to that pinned loopback port.
3. If a connected GET lacks a JSON 200 schema, choose **Detect response**. For parameterized GETs, enter the arguments and click **Send GET and detect**. Detection makes one real request. Review the suggested field names, types and required list. Remove private fields. Click **Confirm schema** to save or **Cancel** to discard. Empty arrays or ambiguous samples may need a different query or manual entry under **Edit**. For a health response containing a string status, the manual schema would be as follows.

```json
{"type":"object","required":["status"],"properties":{"status":{"type":"string"}}}
```

4. Use **Test connection** for a configured GET without required inputs. It sends a real request and validates the response. Use **Test → Run test** on the tool to inspect the projected data or supply required inputs. A local destination remains available for dashboard testing without special launcher flags; agent access still requires the tool switch, agent assignment and channel/deployment grant.

### Agent Studio

Use migration `0006_agent_revisions` on a backed-up installation. Restart the backend and refresh the dashboard. Existing agents appear in **Agent Studio**. Existing API revisions can provide suggestions without reimporting.

1. Choose **+ New agent** or a suggested specialist. Set the name, description, tone, responsibilities and instructions.
2. Select read tools with the agent switches. Enable them globally in **API Hub** before publishing. If an assigned tool changed, review its current settings and switch it off and back on in the agent editor to accept the new version.
3. **Save draft**, then choose **Manage Drive files** to link files to this agent. Return to Agent Studio, select indexed files and save. An empty selection gives a Studio agent no knowledge files. **Test knowledge** opens private RAG chat. Automatic tool use comes with T05.
4. Review the saved configuration and choose **Publish**. **Pause** removes the agent from new routing decisions. **Republish** checks permissions again. Saving edits returns the agent to draft.

Previously configured WhatsApp agents keep their direct knowledge replies until edited or rebound. After saving in Agent Studio, publish to resume replies. Published agents still require a separate WhatsApp connection.

### Disconnect WhatsApp

In WhatsApp, select **Disconnect WhatsApp** and confirm. This releases the phone binding in Support Studio, removes saved credentials and agent permissions, and skips queued replies. A send already in flight may still arrive. Agents and replay history remain. Meta settings are unchanged. To reconnect, enter fresh credentials and choose routing again. If settings changed in another tab, reload and review before retrying.

### Website Chat

1. After backing up and upgrading to migration 0009, restart the API and refresh the dashboard. Publish specialists in Agent Studio with information suitable for every visitor. The website has its own switches. Review and select agents again after republishing.
2. Open **Website Chat**. Add the exact origin of each website, including scheme and any port. For local testing use a separate site such as `http://localhost:3000`. For production supply HTTPS and list www and bare domains separately. Select a single agent or the AI Supervisor, choose agents, customize the chat, enable it and save.
3. For local testing leave **Chat service origin** at the local FastAPI address. For a live site enter the public HTTPS origin serving the widget routes. This field controls the copied script. It does not deploy a server. Copy the snippet into your site's HTML immediately before `</body>` and rebuild or redeploy the site. For Vite edit the root index.html. The host page needs no application backend.
4. Open the allowed page, ask a question and reload the page in that tab. The widget restores up to ten prior exchanges for up to 24 hours when browser storage permits. Only the previous clarification is available to the planner. A new browser profile starts fresh. Saved theme changes appear on refresh without changing the snippet. Disabling blocks requests immediately.

Keep the dashboard, model and management routes private. For a public install, proxy only `/widget/widget.js`, `/widget/chat.js`, `/widget/chat.css`, `/widget/{deployment-id}/frame` and `/widget/{deployment-id}/chat` for the website. Preserve Host and the iframe's origin referrer. The embedding page must permit scripts and frames from the chat service. A missing origin referrer, mismatched site or disabled deployment prevents the launcher from appearing. Use only public data. Origin checks cannot establish who a visitor is.

### AI Supervisor in Test chat

Use migration `0009_website` after backup and rehearsal. HTTPX 0.28.1 is now a runtime dependency. Restart the backend and refresh the browser. The private dashboard uses the local llama.cpp service. Never expose management routes publicly.

1. In Agent Studio, describe the specialist's responsibilities and assign indexed documents, enabled API reads or both. Save and publish. Updating or re-enabling a tool requires reviewing its assignment and publishing again.
2. Open **Test chat → AI Supervisor**. Ask a specific question such as “Search the web for spring flowers” with a published search tool. Relevant inputs can reach the real connected API and incur credits. Keep secrets out of chat. For a document lookup, include the exact filename in your question. A unique authorized filename takes priority over API tools. The supervisor also accepts a missing or extra final s before the extension. If a supported filename is unavailable or ambiguous, check the spelling and agent selection. Check the agent name and Knowledge or API label below the answer. Test chat includes all eligible published agents in the workspace. WhatsApp switches apply only to WhatsApp.
3. For a dependent read, open **Approved handoffs** and select the source tool, a top-level scalar response field, a different destination tool and a compatible argument. Verify both API destinations and the data being shared before approving. The mapping allows the private supervisor to pass this field automatically. Revoke it there. Changes to either pinned agent or tool revision invalidate the mapping.
4. Ask a question requiring both operations. The supervisor can use one tool or an approved pair. It displays selected returned fields and per-step status. Provide missing details when asked. The clear button starts a new conversation. It does not delete stored history.

The private conversation stores encrypted turns and operational metadata. Only a bounded previous clarification is reused. There is no transcript restore UI, background retry, write execution or channel integration in T05. Local inference can misunderstand a request. Verify the chosen agent and returned evidence before relying on a result.

### Isolated development checks

Install test dependencies with `python -m pip install -r requirements-dev.txt`. Run `python -m pytest -q` for disposable SQLite checks. For PostgreSQL use `python -m pytest -q --postgres` with PostgreSQL's bin directory on PATH or set `STUDIO_PG_BIN` to that directory. The suite creates its own password-protected local cluster and never uses the configured application database. To include the browser check set `STUDIO_TEST_CHROME` to an installed Chrome executable and ensure frontend dependencies are installed. The check uses an ephemeral profile and a temporary Vite build. Model and provider calls are simulated. From `frontend/` run `npm run lint` and `npm run build` for frontend checks.

## Google Drive authentication setup

Google Drive connection uses OAuth. The user signs in through Google once; the app saves an encrypted refresh token in PostgreSQL so it can access Drive later. The app requests the `drive.file` scope.

1. In [Google Cloud Console](https://console.cloud.google.com/), create or select a project.
2. Enable **Google Drive API** and **Google Picker API** for that project.
3. Configure the OAuth consent screen. While the app is in testing mode, add the Google account you will use as a test user.
4. Create an OAuth client ID with application type **Web application**.
5. Add this exact **Authorized redirect URI**:

   ```text
   http://localhost:8000/google/callback
   ```

6. Add this **Authorized JavaScript origin** for local development:

   ```text
   http://localhost:5173
   ```

7. Put the OAuth client ID and client secret in root `.env` as `Client_ID` and `Client_secret`.
8. Create a Google API key for Picker, restrict it to the Google Picker API (and the APIs required by your project), and restrict its website referrer to `http://localhost:5173/*`. Set it as `VITE_GOOGLE_API_KEY` in `frontend/.env`.
9. Copy the Google Cloud project **number** (not its name) into `VITE_GOOGLE_APP_ID`.
10. Restart the frontend, open Support Studio, and choose **Connect Google Drive**. Complete the Google consent flow.

After connecting, select Drive files or folders for an agent and choose **Index**. Drive changes are synchronized manually using **Sync changes**. The original Drive files are not copied into the repository; extracted content is chunked and embedded into Chroma, with source metadata tracked in PostgreSQL.

## WhatsApp test-number connection

The current integration is for the developer's own Meta app and test number. It is not Embedded Signup and does not onboard other businesses. The access token from Meta's API Setup is temporary and must be replaced when it expires.

### Set up the Meta app

1. In [Meta for Developers](https://developers.facebook.com/), create/select your app and add the **Connect with customers through WhatsApp** use case.
2. Open the WhatsApp **API Setup** page. Use the provided test WhatsApp Business Account and test phone number for this demo.
3. Add and verify your own WhatsApp number as an allowed recipient in Meta's test-number setup. Record the **Phone Number ID** shown on API Setup.
4. Generate a temporary access token from the same Meta app and WhatsApp account.
5. In Meta **App settings → Basic**, copy the **App Secret**. This is used to validate webhook signatures; it is not the access token.

### Expose the webhook and configure Meta

Meta needs a public HTTPS URL for GET and POST on `/whatsapp/webhook`. Forward only that exact path through a trusted HTTPS proxy or tunnel to FastAPI on port 8000. Keep the rest of the API, the dashboard and model ports private. A proxy that rewrites its upstream host to localhost and strips forwarding headers can defeat local-only checks. Enforce the route restriction at ingress too.

In the Meta app's WhatsApp webhook configuration, enter:

- **Callback URL:** `https://YOUR-PUBLIC-TUNNEL/whatsapp/webhook`
- **Verify token:** create any private string and enter the exact same value in Meta and the Support Studio WhatsApp settings
- Subscribe to the **messages** webhook field

Use the public tunnel hostname only for the webhook. Google OAuth should continue using its localhost callback.

### Save the connection in Support Studio

Existing connections keep single-agent routing after migration 0008. In Agent Studio, assign indexed files for Knowledge, enabled read tools for API, or both for Hybrid. Describe what the agent handles in Responsibilities and publish it. Test privately first. Under **WhatsApp > Routing**, choose **AI Supervisor with selected agents**, switch on the agents and save. Leave saved secrets blank to retain them. Reload to verify the selection. Select only information safe for any sender. The WhatsApp supervisor chooses one document lookup, API read or configured API handoff per message. Re-select and save document agents after republishing. Existing API-only grants keep their previous access until you save the reviewed selection.

For a new single-agent connection follow these steps.

1. In the app, create/select the agent that should answer WhatsApp messages.
2. Open **WhatsApp setup** and enter the selected agent, Phone Number ID, temporary access token, Meta App Secret, and webhook verify token.
3. Save the settings. The backend encrypts the token, App Secret, and verify token before saving them to PostgreSQL.
4. In Meta, verify the webhook callback and subscribe to `messages`.
5. Send a WhatsApp message from the allowed recipient number to the Meta test number. The webhook queues the incoming text for the selected agent; the agent retrieves context from indexed sources, then the backend sends its answer using the WhatsApp Cloud API.

The backend validates `X-Hub-Signature-256` using the Meta App Secret. A `401 Unauthorized` on webhook POSTs usually means the saved App Secret is not the one for the Meta app delivering the event. A webhook verification failure usually means the verify-token strings do not match. Meta also sends non-message notifications; those receive an OK response and do not cause an agent reply.

The Meta temporary access token expires. Generate a replacement token from Meta API Setup and save it in WhatsApp setup. A permanent/production token and public deployment are outside this local demo setup.

## Local models and document processing

- `rag/managers/llm_manager.py` starts the Qwen3 chat GGUF through `llama-server.exe` on port 8080.
- `rag/managers/embeddings_manager.py` starts the Qwen3 embedding GGUF on port 8081. Embeddings are generated locally through the OpenAI-compatible local endpoint; no OpenAI API key is used.
- `rag/document_parsing/` contains file parsing, chunking, and Google Drive ingestion code.
- `rag/managers/vector_store.py` stores and removes document chunks in the persistent Chroma collection.
- `rag/services/rag_service.py` wires retrieval, embeddings, vector storage, and local generation together.

The app needs enough RAM for the chosen quantized models; startup errors about missing files usually mean the runtime or GGUF filenames do not match the paths above. The model weights and runtime are not included in a fresh clone.

## Data and troubleshooting

- PostgreSQL stores workspace, agent, Drive connection, selected-source, and WhatsApp connection metadata.
- `rag/data/chroma/` stores embeddings and chunk text locally. It persists across application restarts and is ignored by Git.
- `.env`, `frontend/.env`, model files, runtime binaries, and local databases must not be committed.
- If Google login fails, check that you are using `http://localhost:5173`, the redirect URI is exactly `http://localhost:8000/google/callback`, and your account is an OAuth test user if the app is in testing mode.
- If Google Picker does not open, check the browser API key, project number, enabled Picker API, referrer restriction, and restart Vite after editing `frontend/.env`.
- If WhatsApp webhook POSTs return `401`, verify the saved App Secret against the Meta app's current App Secret. If the subscription handshake fails, verify the callback URL and matching verify-token value.
- If a WhatsApp message receives no answer, check Uvicorn logs, ensure the webhook tunnel is still running, the sender is an allowed test recipient, the correct phone-number ID is saved, and the selected agent has any required Drive sources indexed.
- A missing `llama-server.exe` or GGUF file prevents the API from completing startup. Check the exact file locations and filenames before starting Uvicorn.

## Repository notes

- `app.py` contains the FastAPI routes and starts/stops the RAG service with the application lifecycle.
- `frontend/src/App.jsx` contains the React dashboard, agent management, Drive indexing, chat testing, and WhatsApp setup pages.
- `data_connection/db_models.py` contains the PostgreSQL models. Alembic migrations live under `migrations/`. Importing the models does not create tables.
- `rag/main.py` is a terminal-only RAG test harness. For the platform, start the API with `uvicorn app:app --host localhost --port 8000 --no-access-log`.
