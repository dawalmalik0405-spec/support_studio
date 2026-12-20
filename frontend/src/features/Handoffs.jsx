import { useEffect, useState } from "react";

const base = import.meta.env.VITE_API_BASE_URL + "/runtime/";

async function request(path, method = "GET", data) {
  const result = await fetch(base + path, { method, credentials: "include",
    headers: data && { "Content-Type": "application/json" }, body: data && JSON.stringify(data) });
  const payload = await result.json().catch(() => null);
  if (!result.ok || !payload) throw new Error(typeof payload?.detail === "string" ?
    payload.detail : "Could not load supervisor settings.");
  return payload;
}

function label(tool) {
  return tool ? [tool.agent, tool.api, tool.tool, tool.operation].join(" · ") : "Unavailable operation";
}

export default function Handoffs() {
  const [options, setOptions] = useState({ tools: [], links: [] });
  const [producer, setProducer] = useState("");
  const [consumer, setConsumer] = useState("");
  const [field, setField] = useState("");
  const [argument, setArgument] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const find = key => options.tools.find(t => t.key === key);

  useEffect(() => {
    request("options").then(setOptions).catch(err => setError(err.message));
  }, []);

  async function save(id) {
    setError("");
    setBusy(true);
    try {
      if (id) await request("handoffs/" + id, "DELETE");
      else await request("handoffs", "POST", { producer, field, consumer, argument });
      setOptions(await request("options"));
      setField("");
      setArgument("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return <details className="dashboard-panel runtime-links">
    <summary>Approved handoffs · {options.links.filter(link => link.active).length}</summary>
    <p>Allow one result field to be sent to a second API. Review both tools and their destinations in API Hub before sharing data.</p>
    {options.links.map(link => <div className="studio-line" key={link.id}>
      <span>{label(find(link.producer))} / {link.field} → {label(find(link.consumer))} / {link.argument} {!link.active && "(inactive)"}</span>
      <button className="text-button" disabled={busy} onClick={() => save(link.id)}>Revoke</button>
    </div>)}
    {options.tools.length < 2 ? <p>Publish two different read tools to configure a handoff.</p> :
      <form className="agent-form" onSubmit={e => { e.preventDefault(); save(); }}>
        <label>First tool<select required value={producer} onChange={e => {
          setProducer(e.target.value); setField(""); setConsumer(""); setArgument("");
        }}>
          <option value="">Select a tool</option>
          {options.tools.map(t => <option key={t.key} value={t.key}>{label(t)}</option>)}
        </select></label>
        <label>Output field<select required value={field} onChange={e => setField(e.target.value)}>
          <option value="">Select a field</option>
          {Object.entries(find(producer)?.outputs || {}).map(([k,v]) => <option key={k} value={k}>{k} · {v}</option>)}
        </select></label>
        <label>Second tool<select required value={consumer} onChange={e => { setConsumer(e.target.value); setArgument(""); }}>
          <option value="">Select a tool</option>
          {options.tools.filter(t => t.key !== producer).map(t => <option key={t.key} value={t.key}>{label(t)}</option>)}
        </select></label>
        <label>Destination input<select required value={argument} onChange={e => setArgument(e.target.value)}>
          <option value="">Select an input</option>
          {Object.entries(find(consumer)?.inputs || {}).map(([k,v]) => <option key={k} value={k}>{k} · {v}</option>)}
        </select></label>
        <button className="button button-secondary" disabled={busy}>Approve handoff</button>
      </form>}
    {error && <p role="alert">{error}</p>}
  </details>;
}
