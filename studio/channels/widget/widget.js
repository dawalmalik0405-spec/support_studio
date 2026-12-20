(() => {
  const script = document.currentScript;
  const id = script.dataset.deploymentId;
  if (!/^[a-f0-9-]{36}$/.test(id) || document.getElementById("studio-chat-" + id)) return;
  const host = new URL(script.src).origin;
  const frame = document.createElement("iframe");
  frame.id = "studio-chat-" + id;
  frame.title = "Support chat";
  frame.referrerPolicy = "origin";
  frame.src = host + "/widget/" + id + "/frame";
  Object.assign(frame.style, { position: "fixed", zIndex: "2147483646", bottom: "12px",
    border: "0", display: "none", background: "transparent" });
  window.addEventListener("message", event => {
    const data = event.data;
    if (event.origin !== host || event.source !== frame.contentWindow ||
        data?.type !== "studio-chat" || !["left", "right"].includes(data.side) ||
        typeof data.open !== "boolean" || Object.keys(data).length !== 3) return;
    Object.assign(frame.style, { display: "block", left: "auto", right: "auto",
      [data.side]: "12px", width: data.open ? "min(390px, calc(100vw - 24px))" : "68px",
      height: data.open ? "min(580px, calc(100dvh - 24px))" : "68px" });
  });
  document.body.append(frame);
})();
