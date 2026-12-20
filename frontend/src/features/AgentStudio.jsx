import { useEffect, useState } from "react";
import "./AgentStudio.css";

const base = import.meta.env.VITE_API_BASE_URL + "/agent-studio";
const blank = { name: "", description: "", responsibilities: "", instructions: "", tone: "helpful",
  revision: 0, tool_versions: {}, source_ids: [], status: "draft" };

async function request(path = "", method = "GET", data, signal) {
  const response = await fetch(base + path, { method, signal, credentials: "include",
    headers: data ? { "Content-Type": "application/json" } : {}, body: data && JSON.stringify(data) });
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) throw new Error(typeof result?.detail === "string" ?
    result.detail : "Could not load Agent Studio. Check the backend and database migration.");
  return result;
}

export default function AgentStudio({ selectedId, onSaved, onDelete, navigate }) {
  const [catalog, setCatalog] = useState(null);
  const [draft, setDraft] = useState(blank);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [deletion, setDeletion] = useState(null);
  const [initialId] = useState(selectedId);

  useEffect(() => {
    const controller = new AbortController();
    request("", "GET", undefined, controller.signal).then(data => {
      if (controller.signal.aborted) return;
      setCatalog(data);
      setDraft(data.agents.find(a => a.id === initialId) || data.agents[0] || blank);
    }).catch(err => { if (!controller.signal.aborted) setError(err.message); });
    return () => controller.abort();
  }, [initialId]);

  function select(next) {
    if (dirty && !window.confirm("Discard unsaved changes?")) return;
    setDeletion(null);
    setDraft(next);
    setDirty(!next.id && !!next.name);
    setError("");
    setNotice("");
  }

  function change(values) {
    setDeletion(null);
    setDraft({ ...draft, ...values });
    setDirty(true);
    setNotice("");
    setError("");
  }

  async function removeAgent() {
    const saved = catalog.agents.find(a => a.id === draft.id);
    if (!saved || busy) return;
    setBusy(true);
    try {
      const result = await onDelete(saved);
      if (!result) return;
      setError("");
      setNotice("");
      if (result.error) {
        setDeletion({ error: result.error });
        return;
      }
      const agents = catalog.agents.filter(a => a.id !== saved.id);
      setCatalog({ ...catalog, agents, sources: catalog.sources.filter(s => s.agent_id !== saved.id) });
      setDraft(agents.find(a => a.id === selectedId) || agents[0] || blank);
      setDirty(false);
      setDeletion({ message: `Deleted ${saved.name}.` });
    } finally {
      setBusy(false);
    }
  }

  async function submit(action) {
    setDeletion(null);
    const { id, revision, name, description, tone, instructions, responsibilities, tool_versions, source_ids } = draft;
    if (action === "save" && draft.status === "published" &&
        !window.confirm("Saving returns this agent to draft and stops new replies until you publish again. Continue?")) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const saved = action === "save" ?
        await request(id ? "/" + id : "", id ? "PUT" : "POST",
          { revision, name, description, tone, instructions, responsibilities, tool_versions, source_ids }) :
        await request("/" + id + "/status", "POST", { revision, action });
      const agents = id ? catalog.agents.map(a => a.id === id ? saved : a) : [...catalog.agents, saved];
      setCatalog({ ...catalog, agents });
      setDraft(saved);
      setDirty(false);
      setNotice(action === "save" ? "Draft saved" : action === "pause" ? "Agent paused" : "Agent published");
      onSaved(saved);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!catalog) return error ? <p role="alert">{error}</p> : <p>Loading Agent Studio…</p>;
  const files = catalog.sources.filter(s => s.agent_id === draft.id);
  const versions = draft.tool_versions;
  const missing = Object.keys(versions).filter(id => !catalog.tools.some(t => t.id === id));
  const removed = draft.source_ids.filter(id => !files.some(s => s.id === id));
  const blocked = missing.length || removed.length || catalog.tools.some(t =>
    versions[t.id] && (t.blocked || versions[t.id] !== t.revision));
  const published = draft.status === "published";
  const ready = !!draft.revision && !dirty && !blocked && draft.instructions.trim() && draft.responsibilities.trim();

  return <section className="studio">
    <div className="page-heading">
      <div><div className="eyebrow">AGENTS</div><h1>Agent Studio</h1>
        <p>Define each specialist’s role, tools and knowledge. Review a saved draft before publishing.</p></div>
      <button className="button button-primary" disabled={busy} onClick={() => select(blank)}>+ New agent</button>
    </div>
    <div className="studio-grid">
      <aside className="dashboard-panel">
        <h2>Your agents · {catalog.agents.length}</h2>
        {!catalog.agents.length && <p>Save a draft to add your first agent.</p>}
        {catalog.agents.map(a => <button className="hub-record" key={a.id} disabled={busy}
          aria-pressed={draft.id === a.id} onClick={() => select(a)}>
          {a.name}<small>{a.status} · {a.revision ? "v" + a.revision : "Existing agent"}</small></button>)}
        <h2>Suggested agents</h2>
        <p>Start from a group of API tools. Review the selected operations before saving.</p>
        {catalog.suggestions.map((s, i) => <button className="studio-suggestion" key={i}
          disabled={busy} onClick={() => select({ ...blank, ...s })}>
          {s.name}<small>API revision {s.api_revision} · {Object.keys(s.tool_versions).length} tools</small>
        </button>)}
        {!catalog.suggestions.length && <button className="text-button" onClick={() => navigate("hub")}>Open API Hub →</button>}
      </aside>
      <form className="dashboard-panel agent-form" onSubmit={e => { e.preventDefault(); submit("save"); }}>
        <div className="studio-line"><h2>{draft.id ? "Edit agent" : "New agent"}</h2>
          <div className="studio-actions">
            <span className="studio-state">{dirty ? "Unsaved changes" : draft.status}{draft.revision > 0 && " · v" + draft.revision}</span>
            {draft.id && <button type="button" className="button studio-delete" disabled={busy} onClick={removeAgent}>
              <svg aria-hidden="true" width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/></svg>
              Delete agent
            </button>}
          </div>
        </div>
        {deletion && <p role={deletion.error ? "alert" : "status"} className={`agent-form-feedback ${deletion.error ? "error" : "success"}`}>{deletion.error || deletion.message}</p>}
        <fieldset disabled={busy}>
          <div className="studio-pair">
            <label>Agent name<input name="name" required maxLength={255} value={draft.name} onChange={e => change({ name: e.target.value })} /></label>
            <label>Tone<input name="tone" required maxLength={80} value={draft.tone} onChange={e => change({ tone: e.target.value })} /></label>
          </div>
          <label>Description<input name="description" maxLength={1500} value={draft.description} onChange={e => change({ description: e.target.value })} /></label>
          <label>Responsibilities<textarea name="responsibilities" rows={2} maxLength={1500} value={draft.responsibilities}
            onChange={e => change({ responsibilities: e.target.value })} /></label>
          <label>Instructions<textarea name="instructions" rows={4} maxLength={6000} value={draft.instructions}
            onChange={e => change({ instructions: e.target.value })} /></label>
          <section>
            <h2>Assigned tools · {Object.keys(versions).length}</h2>
            <p>These switches apply only to this agent. Enable tools in API Hub before publishing.</p>
            {catalog.tools.map(t => {
              const assigned = !!versions[t.id];
              const stale = assigned && versions[t.id] !== t.revision;
              return <div className="tool-row studio-line" key={t.id}>
                <div><strong>{t.name}</strong><code><span className="method-tag" data-method={t.method}>{t.method}</span> {t.path}</code>
                  <small>{t.api} · Revision {t.api_revision} · Tool v{t.revision}</small>
                  {t.blocked && <small className="tool-note">{t.blocked}</small>}
                  {stale && <small className="tool-note">Tool changed. Switch off and on to accept this version.</small>}
                </div>
                <button type="button" role="switch" aria-label={"Assign " + t.name} aria-checked={assigned}
                  onClick={() => {
                    const next = { ...versions };
                    if (assigned) delete next[t.id];
                    else next[t.id] = t.revision;
                    change({ tool_versions: next });
                  }}><span />{assigned ? "On" : "Off"}</button>
              </div>;
            })}
            {!catalog.tools.length && <p>No supported tools. Import an API in API Hub.</p>}
            {!!missing.length && <button type="button" className="text-button" onClick={() => change({
              tool_versions: Object.fromEntries(Object.entries(versions).filter(([id]) => !missing.includes(id)))
            })}>Remove {missing.length} unavailable tools</button>}
          </section>
          <section>
            <div className="studio-line"><h2>Knowledge · {draft.source_ids.length} files</h2>
              {draft.id && <button type="button" className="text-button" disabled={dirty}
                onClick={() => navigate("knowledge", draft.id)}>Manage Drive files →</button>}</div>
            <p>{draft.id ? "Only selected, indexed files linked to this agent can be used after saving." :
              "Save a draft first, then link files in Knowledge and return here to select them."}</p>
            {files.map(s => <label className="studio-file" key={s.id}><input type="checkbox"
              checked={draft.source_ids.includes(s.id)} onChange={e => change({ source_ids: e.target.checked ?
                [...draft.source_ids, s.id] : draft.source_ids.filter(id => id !== s.id) })} />{s.name}</label>)}
            {!!removed.length && <button type="button" className="text-button" onClick={() => change({
              source_ids: draft.source_ids.filter(id => !removed.includes(id))
            })}>Remove {removed.length} unavailable files</button>}
          </section>
        </fieldset>
        {error && <p role="alert" className="agent-form-feedback error">{error}</p>}
        {notice && <p role="status" className="agent-form-feedback success">{notice}</p>}
        {blocked ? <p>Review unavailable assignments before publishing.</p> : !ready &&
          <p>Save a draft with instructions and responsibilities to publish. Saving stops any active WhatsApp replies until publication.</p>}
        <div className="studio-actions">
          <button className="button button-primary" disabled={busy || !draft.name.trim() || (!dirty && !!draft.revision)}>Save draft</button>
          {published ? <button className="button button-secondary" type="button" disabled={busy || dirty}
            onClick={() => submit("pause")}>Pause</button> :
            <button className="button button-secondary" type="button" disabled={busy || !ready}
              onClick={() => submit("publish")}>{draft.status === "paused" ? "Republish" : "Publish"}</button>}
          {draft.id && <button type="button" disabled={busy || dirty} className="text-button"
            onClick={() => navigate("agents", draft.id)}>{published ? "Test agent" : "Test knowledge"} →</button>}
        </div>
      </form>
    </div>
  </section>;
}
