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
      <button disabled={busy || !tool.enabled} onClick={() => show("test")}>Test</button>
      <button disabled={busy} className="remove-tool" onClick={() => show("delete")}>Delete</button>
    </div>
    {mode === "edit" && <form onSubmit={event => {
      event.preventDefault();
      run("PATCH", { name, description, credential: clear ? "" : credential || undefined });
    }}>
      <label>Tool name<input required maxLength={256} value={name} onChange={e => setName(e.target.value)} /></label>
      <label>Description<textarea maxLength={500} value={description} onChange={e => setDescription(e.target.value)} /></label>
      <p>Tool ID <code>{tool.id}</code></p>
      {op.method === "GET" && <p>{tool.destination || "To approve this operation, run python -m studio.tools.approve on the backend."}</p>}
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
    <p>Switches apply across this workspace. Only approved GET tools can run.</p>
    {error ? <p role="alert">{error}</p> : !rows ? <p>Loading tools…</p> :
      rows.length === 0 ? <p>No tools remain in this revision.</p> :
      rows.map(tool => <ToolRow key={tool.id + ":" + tool.revision} tool={tool}
        op={spec.operations.find(op => op.operationId === tool.operation_id)}
        update={next => setRows(old => next ? old.map(t => t.id === tool.id ? next : t) : old.filter(t => t.id !== tool.id))} />)}
  </section>;
}
