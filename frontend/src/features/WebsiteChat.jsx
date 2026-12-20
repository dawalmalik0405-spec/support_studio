import { useEffect, useState } from "react";
import "./WebsiteChat.css";

const api = import.meta.env.VITE_API_BASE_URL;
const defaults = { revision: 0, enabled: false, title: "Support", welcome: "Hi! How can we help?",
  logo: "", accent: "#19644d", position: "right", mode: "supervisor", agents: {}, origins: [] };

function scriptOrigin(value) {
  try {
    const url = new URL(value);
    if (url.username || url.password || url.pathname !== "/" || url.search || url.hash) return "";
    if (url.protocol === "https:" || (url.protocol === "http:" && ["localhost", "127.0.0.1"].includes(url.hostname))) return url.origin;
  } catch { return ""; }
  return "";
}

export default function WebsiteChat() {
  const [form, setForm] = useState(defaults);
  const [sites, setSites] = useState("");
  const [host, setHost] = useState(api || window.location.origin);
  const [agents, setAgents] = useState([]);
  const [id, setId] = useState(null);
  const [busy, setBusy] = useState(true);
  const [ready, setReady] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [review, setReview] = useState(false);
  const base = scriptOrigin(host);
  const snippet = id && base ? '<script src="' + base + '/widget/widget.js" data-deployment-id="' + id + '" referrerpolicy="origin" defer></script>' : "";
  const [r, g, b] = form.accent.slice(1).match(/../g).map(x => parseInt(x, 16));
  const ink = r * 299 + g * 587 + b * 114 > 145000 ? "#101914" : "#fff";
  const count = Object.keys(form.agents).length;
  const valid = !form.enabled || (count > 0 && sites.trim() && (form.mode !== "single" || count === 1));

  function load(data) {
    const saved = data.settings || defaults;
    const current = Object.fromEntries(data.available.filter(a => saved.agents[a.id] === a.revision)
      .map(a => [a.id, a.revision]));
    setForm({ ...saved, agents: current });
    setSites(saved.origins.join("\n"));
    setAgents(data.available);
    setId(data.id);
    setReady(true);
    setDirty(false);
    setReview(Object.keys(saved.agents).length !== Object.keys(current).length);
  }

  useEffect(() => {
    const controller = new AbortController();
    fetch(api + "/website", { credentials: "include", signal: controller.signal })
      .then(r => { if (!r.ok) throw new Error(); return r.json(); })
      .then(load).catch(() => { if (!controller.signal.aborted) setError("Could not load website settings. Refresh to retry."); })
      .finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, []);

  function change(update) {
    setForm(old => ({ ...old, ...update }));
    setDirty(true);
    setMessage("");
    setError("");
  }

  function toggle(agent, on) {
    const selected = form.mode === "single" ? {} : { ...form.agents };
    if (on) selected[agent.id] = agent.revision;
    else delete selected[agent.id];
    change({ agents: selected });
  }

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const origins = sites.split(/[\n,]/).map(v => v.trim()).filter(Boolean);
      if (origins.some(site => !scriptOrigin(site))) throw new Error("Enter full HTTPS origins without paths. HTTP is available for localhost and 127.0.0.1.");
      const response = await fetch(api + "/website", { method: "PUT", credentials: "include",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...form, origins }) });
      const data = await response.json();
      if (!response.ok) throw new Error(response.status === 422 ? "Check your website origins and HTTPS logo URL." : data.detail);
      load(data);
      setMessage(data.settings.enabled ? "Website chat enabled. Refresh the embedded page to see changes." : "Settings saved. Chat is disabled.");
    } catch (err) { setError(err.message || "Could not save settings."); }
    finally { setBusy(false); }
  }

  async function copy() {
    try { await navigator.clipboard.writeText(snippet); setMessage("Embed code copied."); }
    catch { setError("Select the code below and copy it manually."); }
  }

  return <div className="web-setup">
    <section className="page-heading"><div><div className="eyebrow">CHANNEL SETUP</div>
      <h1>Website Chat</h1><p>Choose who answers visitors and match the chat window to your site.</p></div>
      <span className="connection-pill">{dirty ? "Unsaved changes" : !ready ? "Loading" : form.enabled ? "Enabled" : "Disabled"}</span>
    </section>
    <div className="web-grid">
      <form onSubmit={save} className="setup-card agent-form">
        <fieldset disabled={busy || !ready}>
          <label className="web-row"><strong>Enable website chat</strong>
            <input type="checkbox" role="switch" checked={form.enabled} onChange={e => change({ enabled: e.target.checked })} /></label>
          <label>Allowed website origins<textarea rows={3} value={sites} placeholder={"https://example.com\nhttp://localhost:3000"}
            onChange={e => { setSites(e.target.value); change({}); }} /></label>
          <small>One exact origin per line, including the port for local sites. Add www separately if needed.</small>
          <label>Routing<select value={form.mode} onChange={e => change({ mode: e.target.value, agents: {} })}>
            <option value="supervisor">AI Supervisor</option><option value="single">One agent</option></select></label>
          <div><h3>Visitor access</h3><p>Only enable agents whose documents and API results are safe for anyone to see.</p>
            {review && <p className="review-notice" role="alert">Some agents changed or were paused. Review the switches below and save website settings to update visitor access.</p>}
            {agents.map(agent => <label key={agent.id} className="web-row">
              <span>{agent.name}<small>{agent.documents} documents · {agent.tools} tools</small></span>
              <input type="checkbox" role="switch" checked={!!form.agents[agent.id]} onChange={e => toggle(agent, e.target.checked)} />
            </label>)}
            {!agents.length && <p>Publish an agent with indexed files or enabled tools in Agent Studio.</p>}
          </div>
          <h3>Appearance</h3>
          <label>Chat name<input required maxLength={60} value={form.title} onChange={e => change({ title: e.target.value })} /></label>
          <label>Welcome message<textarea required maxLength={300} value={form.welcome} onChange={e => change({ welcome: e.target.value })} /></label>
          <label>Logo URL (optional)<input type="url" placeholder="https://example.com/logo.png" value={form.logo} onChange={e => change({ logo: e.target.value })} /></label>
          <div className="web-controls">
            <label>Accent<input type="color" value={form.accent} onChange={e => change({ accent: e.target.value })} /></label>
            <label>Position<select value={form.position} onChange={e => change({ position: e.target.value })}>
              <option value="right">Bottom right</option><option value="left">Bottom left</option></select></label>
          </div>
          {!valid && <small>Add a website and select at least one agent to enable chat.</small>}
          <button className="button button-primary" disabled={!valid}>{busy ? "Loading…" : "Save website settings"}</button>
        </fieldset>
      </form>
      <aside>
        <div className="setup-card"><div className="eyebrow">LIVE PREVIEW</div>
          <div className="web-preview" style={{ "--accent": form.accent, "--preview-ink": ink, alignItems: form.position === "right" ? "flex-end" : "flex-start" }}>
            <div><strong>{/^https:\/\/[^?#]+$/i.test(form.logo) && <img alt="" referrerPolicy="no-referrer" src={form.logo} />}{form.title}</strong>
              <p>{form.welcome}</p><footer>Type a message…</footer></div>
            <span aria-hidden="true">•••</span>
          </div>
        </div>
        <div className="setup-card"><h3>Embed on your website</h3>
          <p>Save your settings, then paste this script before the closing body tag and redeploy your site.</p>
          <label>Chat service origin<input value={host} onChange={e => setHost(e.target.value)} /></label>
          {!base ? <p>Enter a valid HTTPS origin.</p> : <p>{new URL(base).protocol === "http:" ? "Local testing only. Use your public HTTPS chat service for a live website." : "Serve the widget routes at this address."}</p>}
          {snippet && <><textarea aria-label="Embed code" readOnly value={snippet} rows={5} onFocus={e => e.target.select()} />
            <button className="button button-secondary" disabled={dirty} onClick={copy}>Copy embed code</button></>}
        </div>
        {error && <p role="alert">{error}</p>}{message && <p role="status">{message}</p>}
      </aside>
    </div>
  </div>;
}
