"""Exercise the real loader on a separate origin, with isolated browser storage."""
import os
import shutil
import socket
import subprocess
from threading import Thread
import time

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

import app as api
from studio.channels import web
from test_runtime import pair, applications, plan
from test_website import setup


@pytest.mark.skipif(not os.getenv("STUDIO_TEST_CHROME"), reason="Requires local Chrome")
def test_embed_browser(client, pair, tmp_path, monkeypatch):
    a, b, link = pair
    assert client.post("/runtime/handoffs", json=link).status_code == 201
    plan(monkeypatch, **{"query.title": "Dune"})
    assets = tmp_path / "widget"
    shutil.copytree(web.assets, assets)
    monkeypatch.setattr(web, "assets", assets)
    # Test driver runs in the frame. Only a pass signal crosses to the test page.
    with (assets / "chat.js").open("a", encoding="utf-8") as script:
        script.write("""
const check = new MutationObserver(() => {
  const feed = document.querySelector("section");
  if (!feed.textContent.includes("Welcome <b>reader</b>") || feed.querySelector("b")) return;
  document.getElementById("launcher").click();
  if (feed.textContent.includes("available: True")) {
    check.disconnect();
    const restored = sessionStorage.getItem("checked");
    sessionStorage.setItem("checked","1");
    parent.postMessage(restored ? "restored" : "answered", document.body.dataset.site);
  } else if (!sessionStorage.getItem("checked") && !feed.querySelector(".visitor")) {
    document.querySelector("input").value = "Is Dune available?";
    document.querySelector("form").requestSubmit();
  }
});
check.observe(document.querySelector("section"), {childList:true});
""")
    site = FastAPI()
    servers = []
    with socket.socket() as backend, socket.socket() as frontend:
        for sock in (backend, frontend):
            sock.bind(("127.0.0.1", 0))
        root = f"http://127.0.0.1:{backend.getsockname()[1]}"
        host = f"http://127.0.0.1:{frontend.getsockname()[1]}"
        path, _ = setup(client, host)
        key = path.split("/")[-1]

        @site.get("/")
        def page():
            return HTMLResponse(f"""<!doctype html><body>
<script src="{root}/widget/widget.js" data-deployment-id="{key}" referrerpolicy="origin" defer></script>
<script>
window.addEventListener("message", e => {{
 const frame = document.querySelector("iframe");
 if (e.origin !== "{root}" || e.source !== frame.contentWindow) return;
 if (e.data === "answered") frame.src = frame.src;
 if (e.data === "restored" && frame.style.left === "12px") {{
   for (const [origin, source, open] of [["https://wrong.invalid",frame.contentWindow,true],
       ["{root}",window,true],["{root}",frame.contentWindow,"bad"]]) {{
     window.dispatchEvent(new MessageEvent("message", {{origin, source,
       data: {{type:"studio-chat", side:"right", open}} }}));
   }}
   if (frame.style.left === "12px") document.title = "history-ok";
 }}
}});
</script></body>""")

        try:
            for app, sock in ((api.app, backend), (site, frontend)):
                server = uvicorn.Server(uvicorn.Config(app, lifespan="off", log_config=None, access_log=False, ws="none"))
                thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
                thread.start()
                servers.append((server, thread))
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(.03)
                assert server.started
            result = subprocess.run([os.environ["STUDIO_TEST_CHROME"], "--headless", "--no-first-run",
                f"--user-data-dir={tmp_path / 'profile'}", "--disable-background-networking",
                "--disable-sync", "--no-default-browser-check", "--disable-extensions",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                "--disable-gpu", "--virtual-time-budget=30000", "--dump-dom", host],
                capture_output=True, check=True, timeout=45)
            assert b"<title>history-ok</title>" in result.stdout, (len(a.hits), len(b.hits))
            assert len(a.hits) == len(b.hits) == 1
        finally:
            for server, thread in servers:
                server.should_exit = True
                thread.join(5)
