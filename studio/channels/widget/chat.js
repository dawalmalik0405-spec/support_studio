(() => {
  if (window.parent === window) return;
  const { site, ticket: fresh } = document.body.dataset;
  const storage = "studio-chat:" + site + location.pathname;
  const find = selector => document.querySelector(selector);
  const launcher = find("#launcher"), panel = find("main"), input = find("input");
  const form = find("form"), notice = find("#notice"), feed = find("section");
  let ticket = fresh, side = "right";
  try { ticket = sessionStorage.getItem(storage) || fresh; } catch { /* tab storage unavailable */ }

  function resize(open) {
    launcher.hidden = open;
    panel.hidden = !open;
    parent.postMessage({ type: "studio-chat", open, side }, site);
    if (open) { input.focus(); feed.scrollTop = feed.scrollHeight; }
  }

  async function request(message) {
    const response = await fetch("chat", { method: "POST", credentials: "omit", redirect: "error",
      headers: { "Content-Type": "application/json" }, signal: AbortSignal.timeout(115000),
      body: JSON.stringify({ ticket, message }) });
    if (!response.ok) throw new Error(String(response.status));
    return response.json();
  }

  function bubble(text, visitor = false) {
    const p = document.createElement("p");
    p.textContent = text;
    if (visitor) p.className = "visitor";
    feed.append(p);
    feed.scrollTop = feed.scrollHeight;
    return p;
  }

  async function start() {
    let data;
    try { data = await request(); }
    catch (error) {
      if (error.message !== "403" || ticket === fresh) throw error;
      ticket = fresh;
      data = await request();
    }
    try { sessionStorage.setItem(storage, ticket); } catch { /* keep in memory */ }
    const { theme, history } = data;
    side = theme.position;
    find("strong").textContent = theme.title;
    if (theme.logo) {
      const logo = find("img");
      logo.onload = () => { logo.hidden = false; };
      logo.src = theme.logo;
    }
    const [r,g,b] = theme.accent.slice(1).match(/../g).map(x => parseInt(x, 16));
    document.body.style.setProperty("--accent", theme.accent);
    document.body.style.setProperty("--ink", r*299 + g*587 + b*114 > 145000 ? "#101914" : "#fff");
    bubble(theme.welcome);
    for (const turn of history) { bubble(turn.question, true); bubble(turn.answer); }
    resize(false);
  }

  launcher.onclick = () => resize(true);
  find("#close").onclick = () => resize(false);
  document.addEventListener("keydown", e => { if (e.key === "Escape") resize(false); });
  form.onsubmit = async e => {
    e.preventDefault();
    const question = input.value.trim();
    if (!question || input.disabled) return;
    const pending = bubble(question, true);
    input.value = "";
    input.disabled = form.querySelector("button").disabled = true;
    notice.textContent = "Typing…";
    try {
      const data = await request(question);
      bubble(data.answer);
      notice.textContent = "";
    } catch (error) {
      pending.remove();
      input.value = question;
      notice.textContent = error.message === "429" ? "Please wait a minute before sending another message."
        : error.message === "422" ? "Check your message and remove any credentials."
        : "Chat unavailable. Refresh the page or try again later.";
    } finally {
      input.disabled = form.querySelector("button").disabled = false;
      input.focus();
    }
  };
  start().catch(() => {
    document.body.style.setProperty("--accent", "#205c48");
    document.body.style.setProperty("--ink", "white");
    find("strong").textContent = "Support";
    bubble("Chat unavailable. Refresh the page to try again.");
    form.hidden = true;
    resize(false);
  });
})();
