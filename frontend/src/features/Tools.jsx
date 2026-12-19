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

function Connection({ rows, record, spec, onSave }) {
  const tools = rows.filter(row => row.eligible);
  const ops = tools.map(tool => spec.operations.find(op => op.operationId === tool.operation_id));
  const servers = [...new Set(ops.flatMap(op => op.servers).filter(url => url.startsWith("https://")))];
  const bases = [...new Set(tools.map(tool => tool.destination))];
  const current = bases.length === 1 && bases[0];
  const [editing, setEditing] = useState(!current);
  const [base, setBase] = useState(current || (servers.length === 1 ? servers[0] : ""));
  const [credentials, setCredentials] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const schemes = [...new Map(tools.filter(t => t.scheme).map(t => [t.scheme, t.header]))];
  if (!tools.length) return null;

  async function save(disconnect) {
    setBusy(true);
    setError("");
    try {
      const next = await call("catalog/" + record.id + "/connection", "PUT", {
        base: disconnect ? null : base.trim(),
        revisions: Object.fromEntries(tools.map(t => [t.id, t.revision])),
        credentials: disconnect ? {} : Object.fromEntries(Object.entries(credentials).filter(([, v]) => v)),
      });
      setCredentials({});
      setEditing(disconnect);
      setBase(next.find(t => t.eligible)?.destination || "");
      onSave(next);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return <section className="tool-row api-connection">
    <strong>{current ? "API connected" : "Connect this API"}</strong>
    {current && <code>{current}</code>}
    {!editing ? <button onClick={() => setEditing(true)}>Change connection</button> :
      <form onSubmit={event => { event.preventDefault(); save(false); }}>
        <label>HTTPS base URL
          <input type="url" required maxLength={512} value={base} list="api-servers"
            placeholder="https://api.example.com/v1" onChange={event => {
              setBase(event.target.value);
              setCredentials({});
            }} />
        </label>
        <datalist id="api-servers">{servers.map(url => <option key={url} value={url} />)}</datalist>
        <p>Verify the server before entering credentials. This URL applies to all listed GET operations in this revision.</p>
        {ops.map(op => <code key={op.operationId}>GET {op.path}</code>)}
        {schemes.map(([scheme, header]) => <label key={scheme}>{scheme} · {header}
          <input type="password" autoComplete="new-password" maxLength={4096}
            value={Object.hasOwn(credentials, scheme) ? credentials[scheme] : ""}
            placeholder={header === "Authorization" ? "Bearer token without prefix" : "API key"}
            onChange={e => setCredentials({ ...credentials, [scheme]: e.target.value })} />
        </label>)}
        {schemes.length > 0 && <p>Each credential applies to tools using its scheme. Leave blank to configure later or keep saved credentials on the same URL.</p>}
        {bases.some(Boolean) && <p>Saving turns off the listed tools. Changing the URL clears previous credentials.</p>}
        <button disabled={busy} className="connect-api">{busy ? "Saving…" : "Connect API"}</button>
        {bases.some(Boolean) && <button type="button" disabled={busy} onClick={() => {
          if (window.confirm("Disconnect these GET tools and remove their saved credentials?")) save(true);
        }}>Disconnect</button>}
        {current && <button type="button" disabled={busy} onClick={() => {
          setBase(current); setCredentials({}); setEditing(false); setError("");
        }}>Cancel</button>}
      </form>}
    {error && <p role="alert">{error}</p>}
  </section>;
}

function ToolRow({ tool, op, update }) {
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
    setMode(next);
    setError("");
    setResult(null);
    setName(tool.name);
    setDescription(tool.description);
    setCredential("");
    setClear(false);
  }

  async function run(method, fields = {}) {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const testing = method === "POST";
      const response = await call(tool.id + (testing ? "/test" : ""), method,
        { revision: tool.revision, ...fields });
      if (testing) setResult(response);
      else update(response.deleted ? null : response);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function test(event) {
    event.preventDefault();
    const values = {};
    for (const p of op.parameters) {
      const key = p.in + "." + p.name;
      const raw = args[key];
      if (!raw) continue;
      values[key] = p.schema.type === "boolean" ? raw === "true" :
        p.schema.type === "string" ? raw : Number(raw);
    }
    run("POST", { arguments: values });
  }

  return <section className="tool-row">
    <div className="tool-line">
      <div>
        <strong>{tool.name}</strong> <small>v{tool.revision}</small>
        <code>{op.method} {op.path}</code>
      </div>
      <button role="switch" aria-checked={tool.enabled} aria-label={"Enable " + tool.name}
        disabled={busy || (!tool.enabled && !!tool.blocked)}
        onClick={() => run("PATCH", { enabled: !tool.enabled })}>
        <span />{tool.enabled ? "On" : "Off"}
      </button>
    </div>
    {tool.description && <p>{tool.description}</p>}
    {tool.blocked && <p className="tool-note">{tool.blocked}</p>}
    <div className="tool-actions">
      <button disabled={busy} onClick={() => show("edit")}>Edit</button>
      <button disabled={busy || !!tool.blocked} onClick={() => show("test")}>Test</button>
      <button disabled={busy} className="remove-tool" onClick={() => show("delete")}>Delete</button>
    </div>
    {mode === "edit" && <form onSubmit={event => {
      event.preventDefault();
      run("PATCH", { name, description, credential: clear ? "" : credential || undefined });
    }}>
      <label>Tool name<input required maxLength={256} value={name} onChange={e => setName(e.target.value)} /></label>
      <label>Description<textarea maxLength={500} value={description} onChange={e => setDescription(e.target.value)} /></label>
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
    {mode === "test" && <form onSubmit={test}>
      <p>Send a GET request to {tool.destination}{op.path}</p>
      {op.parameters.map(p => {
        const key = p.in + "." + p.name;
        const choices = p.schema.enum || (p.schema.type === "boolean" ? ["true", "false"] : null);
        const props = { required: p.required, value: args[key] ?? "",
          onChange: e => setArgs({ ...args, [key]: e.target.value }) };
        return <label key={key}>{key} {p.required ? "· required" : "· optional"}
          {choices ? <select {...props}><option value="">Choose a value</option>
            {choices.map(v => <option key={String(v)} value={String(v)}>{String(v)}</option>)}</select> :
            <input {...props} type={p.schema.format === "date" ? "date" : p.schema.type === "string" ? "text" : "number"}
              step={p.schema.type === "integer" ? "1" : "any"} />}
        </label>;
      })}
      <button disabled={busy}>Run test</button>
      {result && <><p>Validated response · {result.elapsed_ms} ms</p><pre>{JSON.stringify(result.result, null, 2)}</pre></>}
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
    <p>Test a connected GET even when its switch is off. Switches control availability to agents across the workspace.</p>
    {rows && <Connection rows={rows} record={record} spec={spec} onSave={setRows} />}
    {error ? <p role="alert">{error}</p> : !rows ? <p>Loading tools…</p> :
      rows.length === 0 ? <p>No tools remain in this revision.</p> :
      rows.map(tool => <ToolRow key={tool.id + ":" + tool.revision} tool={tool}
        op={spec.operations.find(op => op.operationId === tool.operation_id)}
        update={next => setRows(old => next ? old.map(t => t.id === tool.id ? next : t) : old.filter(t => t.id !== tool.id))} />)}
  </section>;
}
