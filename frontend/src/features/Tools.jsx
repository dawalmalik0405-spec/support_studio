import { useEffect, useState } from "react";

async function call(path, method = "GET", payload, signal) {
  const response = await fetch(import.meta.env.VITE_API_BASE_URL + "/tools/" + path, {
    method, credentials: "include", signal,
    headers: payload ? { "Content-Type": "application/json" } : {},
    body: payload && JSON.stringify(payload),
  });
  const value = await response.json().catch(() => null);
  if (!response.ok || value === null) {
    throw new Error(typeof value?.detail === "string" ? value.detail : "Could not load tools.");
  }
  return value;
}

function isLocalUrl(value) {
  try {
    const url = new URL(value);
    const port = Number(url.port);
    return url.protocol === "http:" && ["127.0.0.1", "localhost"].includes(url.hostname) &&
      port >= 1024 && port <= 65535 && ![5173, 8000].includes(port) &&
      url.pathname === "/" && !url.search && !url.hash && !url.username && !url.password;
  } catch {
    return false;
  }
}

function Connection({ rows, record, spec, onSave }) {
  const candidates = rows.filter(row => row.eligible || row.local_capable);
  const opsById = new Map(spec.operations.map(op => [op.operationId, op]));
  const candidateOps = candidates.map(tool => opsById.get(tool.operation_id));
  const servers = [...new Set(candidateOps.flatMap(op => op.servers).filter(url => url.startsWith("https://")))];
  const bases = [...new Set(candidates.map(tool => tool.destination).filter(Boolean))];
  const current = bases.length === 1 && bases[0];
  const [editing, setEditing] = useState(!current);
  const [base, setBase] = useState(current || (servers.length === 1 ? servers[0] : ""));
  const localMode = isLocalUrl(base.trim());
  const tools = candidates.filter(tool => localMode ? tool.local_capable : tool.eligible);
  const ops = tools.map(tool => opsById.get(tool.operation_id));
  const [credentials, setCredentials] = useState({});
  const [auth, setAuth] = useState(tools.some(t => t.header === "Authorization") ? "bearer" : tools.some(t => t.header) ? "api_key" : "public");
  const [header, setHeader] = useState(tools.find(t => t.header && t.header !== "Authorization")?.header || "X-API-Key");
  const [key, setKey] = useState("");
  const [testId, setTestId] = useState("");
  const [result, setResult] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const targets = tools;
  const schemes = [...new Map(targets.filter(t => t.scheme).map(t => [t.scheme, t.declared_header]))];
  const declared = schemes.length > 0;
  const requiresKey = targets.some(t => t.declared_header);
  const method = requiresKey ? "api_key" : auth;
  const testable = tools.filter((t, i) => !t.blocked && ops[i].method === "GET" && !ops[i].parameters.some(p => p.required));
  const selected = testable.find(t => t.id === testId) || testable[0];
  if (!tools.length && !(editing && candidates.some(tool => tool.local_capable))) return rows.length ? <section className="tool-row api-connection">
    <strong>API configuration</strong>
    {[...new Set(spec.operations.flatMap(op => op.servers))].map(server => <code key={server}>{server}</code>)}
    <p>No supported operations are available. Check the requirements shown under each tool.</p>
  </section> : null;

  async function testConnection() {
    setBusy(true);
    setResult("");
    setError("");
    try {
      const response = await call(selected.id + "/test", "POST", { revision: selected.revision, arguments: {} });
      setResult("Validated GET response in " + response.elapsed_ms + " ms.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function save(disconnect) {
    setBusy(true);
    setError("");
    try {
      const next = await call("catalog/" + record.id + "/connection", "PUT", {
        base: disconnect ? null : base.trim(),
        revisions: Object.fromEntries((disconnect ? tools : targets).map(t => [t.id, t.revision])),
        credentials: disconnect || !declared ? {} : Object.fromEntries(Object.entries(credentials).filter(([, v]) => v)),
        auth: disconnect || declared ? undefined : method,
        header: !disconnect && !declared && method === "api_key" ? header : undefined,
        key: !disconnect && !declared && method !== "public" ? key || undefined : undefined,
      });
      setCredentials({});
      setKey("");
      setResult("");
      setEditing(disconnect);
      setBase(next.find(t => t.destination)?.destination || "");
      onSave(next);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return <section className="tool-row api-connection">
    <strong>{current ? "Connection saved" : "Connect this API"}</strong>
    {current && <code>{current}</code>}
    {!editing ? <>
      {selected ? <>
        <label>Test with
          <select disabled={busy} value={selected.id} onChange={e => { setTestId(e.target.value); setResult(""); }}>
            {testable.map(t => <option key={t.id} value={t.id}>{ops[tools.indexOf(t)].method} {ops[tools.indexOf(t)].path}</option>)}
          </select>
        </label>
        <button disabled={busy} onClick={testConnection}>Test connection</button>
        {result && <p role="status">{result}</p>}
      </> : <p>Use Test on the tool to enter inputs. Complete any missing credentials or response schema first.</p>}
      <button disabled={busy} onClick={() => { setEditing(true); setError(""); }}>Change connection</button>
    </> :
      <form onSubmit={event => { event.preventDefault(); save(false); }}>
        <label>Base URL
          <input type="url" required maxLength={512} value={base} list="api-servers"
            placeholder="https://api.example.com/v1" onChange={event => {
              setBase(event.target.value);
              setCredentials({});
              setKey("");
            }} />
        </label>
        <datalist id="api-servers">{servers.map(url => <option key={url} value={url} />)}</datalist>
        <p>Verify the server before entering credentials. This URL applies to all listed operations in this revision.</p>
        {targets.map(t => <code key={t.id}>{ops[tools.indexOf(t)].method} {ops[tools.indexOf(t)].path}</code>)}
        {localMode && <p>Requests are pinned to this loopback port. Any declared method can run here and may change local test data. The tool switch controls availability to assigned agents.</p>}
        {!declared && <>
          <label>Authentication
            <select value={method}
              onChange={e => { setAuth(e.target.value); setKey(""); }}>
              <option disabled={requiresKey} value="public">Public API</option>
              <option value="api_key">API Key</option>
              <option disabled={requiresKey} value="bearer">Bearer Token</option>
            </select>
          </label>
          {method === "bearer" && <label>Bearer Token
            <input type="password" autoComplete="new-password" maxLength={4096}
              placeholder="Token without the Bearer prefix" value={key} onChange={e => setKey(e.target.value)} />
          </label>}
          {method === "api_key" && <>
            <p>The key is sent on all listed operations. Use a key header such as X-API-Key or X-Service-Token.</p>
            <label>Header name<input required maxLength={64} value={header} onChange={event => {
              setHeader(event.target.value); setKey("");
            }} /></label>
            <label>API key<input type="password" autoComplete="new-password" maxLength={4096}
              placeholder="Enter key or leave blank to keep an unchanged binding"
              value={key} onChange={event => setKey(event.target.value)} /></label>
          </>}
        </>}
        {declared && schemes.map(([scheme, header]) => <label key={scheme}>{scheme} · {header === "Authorization" ? "Bearer Token" : header}
          <input type="password" autoComplete="new-password" maxLength={4096}
            value={Object.hasOwn(credentials, scheme) ? credentials[scheme] : ""}
            placeholder={header === "Authorization" ? "Bearer token without prefix" : "API key"}
            onChange={e => setCredentials({ ...credentials, [scheme]: e.target.value })} />
        </label>)}
        {declared && <p>These operations require the credential schemes declared by the API.</p>}
        {bases.some(Boolean) && <p>Saving turns off the listed tools. Changing the URL clears previous credentials.</p>}
        <button disabled={busy} className="connect-api">{busy ? "Saving…" : "Connect API"}</button>
        {bases.some(Boolean) && <button type="button" disabled={busy} onClick={() => {
          if (window.confirm("Disconnect these tools and remove their saved credentials?")) save(true);
        }}>Disconnect</button>}
        {current && <button type="button" disabled={busy} onClick={() => {
          setBase(current); setCredentials({}); setKey(""); setEditing(false); setError("");
        }}>Cancel</button>}
      </form>}
    {error && <p role="alert">{error}</p>}
  </section>;
}

function ToolRow({ tool, op, update }) {
  const [responseSchema, setResponseSchema] = useState("");
  const [mode, setMode] = useState("");
  const [name, setName] = useState(tool.name);
  const [description, setDescription] = useState(tool.description);
  const [credential, setCredential] = useState("");
  const [clear, setClear] = useState(false);
  const [args, setArgs] = useState({});
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function show(next) {
    setResponseSchema(tool.response_schema ? JSON.stringify(tool.response_schema, null, 2) : "");
    setMode(next);
    setError("");
    setResult(null);
    setName(tool.name);
    setDescription(tool.description);
    setCredential("");
    setClear(false);
  }

  async function run(method, fields = {}, action = "test") {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const testing = method === "POST";
      const response = await call(tool.id + (testing ? "/" + action : ""), method,
        { revision: tool.revision, ...fields });
      if (testing && action === "detect") {
        setResponseSchema(JSON.stringify(response.suggestion, null, 2));
        setMode("review");
      } else if (testing) setResult(response);
      else update(response.deleted ? null : response);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const bodySchema = op.requestBody?.content?.["application/json"]?.schema;
  const bodyFields = Object.entries(bodySchema?.properties || {})
    .filter(([, schema]) => !schema.readOnly && !schema.writeOnly)
    .map(([name, schema]) => ({ in: "body", name, schema,
      required: op.requestBody.required && bodySchema.required.includes(name) }));
  const fields = [...op.parameters, ...bodyFields];

  function test(event) {
    event.preventDefault();
    const values = {};
    const body = Object.create(null);
    for (const p of fields) {
      const key = p.in + "." + p.name;
      const raw = args[key];
      if (!raw) continue;
      try {
        const value = p.schema.type === "string" ? raw :
          ["number", "integer"].includes(p.schema.type) ? Number(raw) : JSON.parse(raw);
        if (p.in === "body") body[p.name] = value;
        else values[key] = value;
      } catch {
        setResult(null);
        setError("Enter valid JSON for " + key);
        return;
      }
    }
    run("POST", { arguments: values, body: Object.keys(body).length || op.requestBody?.required ? body : undefined }, mode);
  }

  return <section className="tool-row">
    <div className="tool-line">
      <div>
        <strong>{tool.name}</strong> <small>v{tool.revision}</small>
        <code><span className="method-tag" data-method={op.method}>{op.method}</span> {op.path}</code>
      </div>
      <button role="switch" aria-checked={tool.enabled} aria-label={"Enable " + tool.name}
        disabled={busy || (!tool.enabled && !!tool.blocked)}
        onClick={() => run("PATCH", { enabled: !tool.enabled })}>
        <span />{tool.enabled ? "On" : "Off"}
      </button>
    </div>
    {tool.description && <p>{tool.description}</p>}
    {tool.blocked && <p className="tool-note">{tool.blocked}</p>}
    {tool.local_only && <p>Local tool · enabling it allows agents and connected channels to call this loopback service.</p>}
    {tool.can_detect && !mode && <p>Detection sends one {op.method} to <code>{tool.destination}{op.path}</code></p>}
    <div className="tool-actions">
      <button disabled={busy} onClick={() => show("edit")}>Edit</button>
      {tool.previewable ? <button disabled={busy} onClick={() => show("preview")}>Preview request</button> :
        <button disabled={busy || !!tool.blocked} onClick={() => show("test")}>Test</button>}
      {tool.can_detect && mode !== "review" && <button disabled={busy} onClick={() => {
        show("detect");
        if (!fields.length) run("POST", { arguments: {} }, "detect");
      }}>{busy && mode === "detect" ? "Detecting…" : "Detect response"}</button>}
      <button disabled={busy} className="remove-tool" onClick={() => show("delete")}>Delete</button>
    </div>
    {mode === "edit" && <form onSubmit={event => {
      event.preventDefault();
      run("PATCH", { name, description, credential: clear ? "" : credential || undefined,
        response_schema: responseSchema.trim() || undefined });
    }}>
      <label>Tool name<input required maxLength={256} value={name} onChange={e => setName(e.target.value)} /></label>
      <label>Description<textarea maxLength={500} value={description} onChange={e => setDescription(e.target.value)} /></label>
      {tool.needs_schema && <label>Expected JSON response schema (HTTP 200)
        <textarea rows={6} value={responseSchema} maxLength={10000}
          placeholder='{"type":"object","required":["status"],"properties":{"status":{"type":"string"}}}'
          onChange={e => setResponseSchema(e.target.value)} />
      </label>}
      <p>Tool ID <code>{tool.id}</code></p>
      {tool.eligible && <p>{tool.destination || "Use Connect API above to set the server."}</p>}
      {tool.header && tool.destination && <>
        <label>{tool.header} credential
          <input type="password" autoComplete="new-password" disabled={clear} maxLength={4096}
            placeholder={tool.credential_saved ? "Saved · leave blank to keep" : "Enter credential without prefix"}
            value={credential} onChange={e => setCredential(e.target.value)} />
        </label>
        {tool.credential_saved && <label><input type="checkbox" checked={clear}
          onChange={e => setClear(e.target.checked)} /> Remove saved credential</label>}
      </>}
      <p>Saving edits turns the tool off for review.</p>
      <button disabled={busy}>Save tool</button>
    </form>}
    {mode === "review" && <form onSubmit={event => {
      event.preventDefault();
      run("PATCH", { response_schema: responseSchema });
    }}>
      <strong>Review suggested response schema</strong>
      <p>Based on one sample. Check the fields and required list. Remove any private fields before saving. Saving keeps the agent switch off.</p>
      <label>Suggested JSON schema
        <textarea rows={12} required maxLength={10000} value={responseSchema}
          onChange={e => setResponseSchema(e.target.value)} />
      </label>
      <button disabled={busy || !responseSchema.trim()}>Confirm schema</button>
    </form>}
    {(mode === "test" || mode === "preview" || (mode === "detect" && fields.length > 0)) && <form onSubmit={test}>
      {mode === "preview" ? <p>Validate only. Use synthetic inputs. No request will reach the external API.</p> :
        <p>{tool.local_only ? "Send local test request" : "Send " + op.method} to {tool.destination}{op.path}{!tool.local_only && op.method !== "GET" && " · May change upstream data (POST may use API credits)"}{tool.local_only && op.method !== "GET" && " · May change local test data"}</p>}
      {fields.map(p => {
        const key = p.in + "." + p.name;
        const choices = p.schema.enum || (p.schema.type === "boolean" ? ["true", "false"] : null);
        const props = { required: p.required, value: args[key] ?? "",
          disabled: busy, onChange: e => {
            setResult(null);
            setArgs({ ...args, [key]: e.target.value });
          } };
        return <label key={key}>{key} {p.required ? "· required" : "· optional"}
          {["object", "array"].includes(p.schema.type) ? <textarea {...props} placeholder={"JSON " + p.schema.type} /> :
          choices ? <select {...props}><option value="">Choose a value</option>
            {choices.map(v => <option key={String(v)} value={String(v)}>{String(v)}</option>)}</select> :
            <input {...props} type={p.schema.format === "date" ? "date" : p.schema.type === "string" ? "text" : "number"}
              min={p.schema.minimum} max={p.schema.maximum} step={p.schema.type === "integer" ? "1" : "any"} />}
        </label>;
      })}
      <button disabled={busy}>{mode === "preview" ? "Validate request" : mode === "detect" ? "Send " + op.method + " and detect" : tool.local_only ? "Run local test" : "Run test"}</button>
      {result?.sent === false ? <><p>Valid request · Nothing sent</p><pre>{JSON.stringify(result, null, 2)}</pre></> : result && <><p>{tool.local_only ? "Local request completed · HTTP " + result.status_code : "Validated response"} · {result.elapsed_ms} ms</p><pre>{JSON.stringify(result.result, null, 2)}</pre></>}
    </form>}
    {mode === "delete" && <div>
      <p>Delete {tool.name} and its credential from this revision? The external API is unchanged. This cannot be undone.</p>
      <button className="remove-tool" disabled={busy} onClick={() => run("DELETE")}>Confirm deletion</button>
    </div>}
    {mode && <button disabled={busy} onClick={() => show("")}>Cancel</button>}
    {error && <p role="alert">{error}</p>}
  </section>;
}

export default function Tools({ record, spec }) {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    call("catalog/" + record.id, "GET", null, controller.signal)
      .then(setRows).catch(err => { if (!controller.signal.aborted) setError(err.message); });
    return () => controller.abort();
  }, [record.id]);

  return <section className="tool-panel">
    <h2>Tools</h2>
    <p>Tests send the selected operation to the configured API and may change its data. The tool switch controls availability to assigned agents across enabled channels.</p>
    {rows && <Connection key={rows.map(t => t.revision).join("-")} rows={rows} record={record} spec={spec} onSave={setRows} />}
    {error ? <p role="alert">{error}</p> : !rows ? <p>Loading tools…</p> :
      rows.length === 0 ? <p>No tools remain in this revision.</p> :
      rows.map(tool => <ToolRow key={tool.id + ":" + tool.revision} tool={tool}
        op={spec.operations.find(op => op.operationId === tool.operation_id)}
        update={next => setRows(old => next ? old.map(t => t.id === tool.id ? next : t) : old.filter(t => t.id !== tool.id))} />)}
  </section>;
}
