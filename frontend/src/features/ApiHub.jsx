import { useEffect, useState } from "react";
import "./ApiHub.css";
import Tools from "./Tools";

const base = import.meta.env.VITE_API_BASE_URL + "/api-hub/";

async function request(path, file, signal, method = "GET") {
  const options = { credentials: "include", signal, method };
  if (file) {
    if (file.size > 262144) throw new Error("Maximum file size is 256 KiB.");
    if (!/\.(json|ya?ml)$/i.test(file.name)) throw new Error("Choose a JSON or YAML file.");
    options.method = "POST";
    options.body = file;
    options.headers = { "Content-Type": /\.json$/i.test(file.name) ? "application/json" : "application/yaml" };
  }
  const response = await fetch(base + path, options);
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) {
    throw new Error(typeof result?.detail === "string" ? result.detail : "API Hub is unavailable.");
  }
  return result;
}

function Metadata({ label, data }) {
  return <section><h3>{label}</h3><pre>{JSON.stringify(data, null, 2)}</pre></section>;
}

function Preview({ spec }) {
  return <>
    <h2>{spec.title} <small>v{spec.version}</small></h2>
    <p>OpenAPI {spec.openapi} · {spec.operations.length} operation{spec.operations.length === 1 ? "" : "s"}</p>
    <details>
      <summary>Servers and security declarations</summary>
      <Metadata label="Declared servers" data={spec.servers} />
      <Metadata label="Security schemes" data={spec.securitySchemes} />
      <Metadata label="Default security" data={spec.security} />
    </details>
    {spec.operations.map(op => <details key={op.operationId}>
      <summary><b className={op.method === "GET" ? "read" : ""}>{op.method}</b>
        <code>{op.path}</code> {op.deprecated && "(deprecated)"}
      </summary>
      <h3>{op.operationId}</h3>
      <Metadata label="Parameters" data={op.parameters} />
      {op.requestBody && <Metadata label="Request body" data={op.requestBody} />}
      <Metadata label="Responses" data={op.responses} />
      <Metadata label="Effective security" data={op.security} />
      <Metadata label="Effective servers" data={op.servers} />
    </details>)}
  </>;
}

export default function ApiHub() {
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [storageError, setStorageError] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [current, setCurrent] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    request("imports", null, controller.signal)
      .then(rows => { if (!controller.signal.aborted) setRecords(rows); })
      .catch(err => { if (!controller.signal.aborted) setStorageError(err.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, []);

  async function open(file, record) {
    setConfirming(false);
    setNotice("");
    setBusy(true);
    setError("");
    setCurrent(null);
    try {
      const spec = await request(file ? "preview" : "imports/" + record.id, file);
      setCurrent({ spec, file, record });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    setBusy(true);
    setError("");
    try {
      const record = await request("imports", current.file);
      setRecords(rows => [record, ...rows.filter(row => row.id !== record.id)]);
      setCurrent({ spec: current.spec, record });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteRevision() {
    const { id, title, revision } = current.record;
    setBusy(true);
    setError("");
    try {
      await request("imports/" + id, null, undefined, "DELETE");
      setRecords(rows => rows.filter(row => row.id !== id));
      setCurrent(null);
      setNotice("Deleted " + title + " · Revision " + revision);
    } catch (err) {
      setError(err.message);
    } finally {
      setConfirming(false);
      setBusy(false);
    }
  }

  return <section className="api-hub">
    <header className="page-heading">
      <div>
        <div className="eyebrow">INTEGRATIONS</div>
        <h1>API Hub</h1>
        <p>Import an OpenAPI 3.0 or 3.1 file to review endpoints and configure tools.</p>
      </div>
    </header>
    <div className="hub-grid">
      <aside className="dashboard-panel">
        <h2>Import API</h2>
        <label className="hub-upload">
        <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="M12 16V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/></svg>
        <strong>Choose a file</strong>
        <small>JSON or YAML · Up to 256 KiB</small>
        <input aria-label="OpenAPI specification" type="file" accept=".json,.yaml,.yml" disabled={busy}
          onChange={event => {
            const file = event.target.files[0];
            event.target.value = "";
            if (file) open(file);
          }} />
        </label>
        <p>Remove secrets before uploading.</p>
        <h2 className="hub-library">Saved APIs <span>{records.length}</span></h2>
        {loading ? <p>Loading saved APIs…</p> : storageError ? <p role="alert">{storageError} Preview is still available.</p>
          : records.length === 0 && <p>No saved APIs in this workspace.</p>}
        {records.map(row => <button key={row.id} className="hub-record" disabled={busy}
          aria-pressed={current?.record?.id === row.id} onClick={() => open(null, row)}>
          <span>{row.title}</span><small>Rev. {row.revision}</small>
        </button>)}
      </aside>
      <article className="dashboard-panel" aria-busy={busy}>
        <div className="hub-heading">
          <h2 role="status">{busy ? "Working…" : current?.record
            ? current.record.title + " · Revision " + current.record.revision : "Operation preview"}</h2>
          {current?.file && <button className="button button-primary" disabled={busy || loading || !!storageError} onClick={save}>Save API</button>}
          {current?.record && !confirming && <button className="button delete-api" disabled={busy}
            onClick={() => setConfirming(true)}>Delete API revision</button>}
        </div>
        {confirming && <section className="delete-api-confirm" aria-label="Confirm API deletion">
          <strong>Delete {current.record.title} · Revision {current.record.revision}?</strong>
          <p>This permanently removes this saved specification, its tools and their credentials.
            Other revisions, the original file and the external service stay unchanged.</p>
          <button className="button" disabled={busy} onClick={() => setConfirming(false)}>Cancel</button>
          <button className="button delete-api" disabled={busy} onClick={deleteRevision}>Confirm deletion</button>
        </section>}
        {notice && <p role="status">{notice}</p>}
        {error && <p role="alert">{error}</p>}
        {current?.record && <div inert={confirming}><Tools key={current.record.id} record={current.record} spec={current.spec} /></div>}
        {current ? <Preview spec={current.spec} /> : !error && !busy &&
          <div className="hub-empty">
            <svg aria-hidden="true" width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16"/></svg>
            <h3>{records.length ? "Select an API to explore" : "Preview your endpoints"}</h3>
            <p>{records.length ? "Open a saved revision to inspect requests, responses and available tools." : "Choose a file to inspect its requests and responses before saving. Previewing won’t call your API."}</p>
            {!!records.length && <button className="button button-primary" onClick={() => open(null, records[0])}>Open {records[0].title} →</button>}
          </div>}
      </article>
    </div>
  </section>;
}
