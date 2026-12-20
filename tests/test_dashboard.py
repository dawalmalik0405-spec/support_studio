"""Opt-in browser smoke test using installed Chrome with an ephemeral profile."""
import asyncio
import json
import os
from pathlib import Path
import socket
import subprocess
from threading import Thread
import time

import pytest
from sqlalchemy import select, func
from starlette.staticfiles import StaticFiles
import uvicorn

import app as api
from data_connection.db_models import Company
from studio.models import Tool
from unittest.mock import AsyncMock
from studio.tools import transport
from studio.runtime import model


@pytest.mark.skipif(not os.getenv("STUDIO_TEST_CHROME"), reason="Set STUDIO_TEST_CHROME to run the browser smoke test")
def test_dashboard_bootstraps_before_first_reads(sessions, service, tmp_path, monkeypatch):
    monkeypatch.setattr(transport, "resolve", AsyncMock(return_value="8.8.8.8"))
    fetch = AsyncMock(return_value=b'{"title":"Browser fixture"}')
    monkeypatch.setattr(transport, "fetch", fetch)
    # No real .env inputs, public files, Google scripts or non-loopback API.
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    output = tmp_path / "build"
    subprocess.run(
        ["node", "--input-type=module", "-", str(output)],
        input="""
import { build } from 'vite'
await build({
  envDir: false, configLoader: 'runner', publicDir: false,
  define: { 'import.meta.env.VITE_API_BASE_URL': JSON.stringify('') },
  build: { outDir: process.argv[2], emptyOutDir: false },
})
""",
        cwd=frontend, check=True, timeout=45, text=True,
        env={key: val for key, val in os.environ.items() if not key.startswith("VITE_")},
    )
    page = output / "index.html"
    html = page.read_text(encoding="utf-8")
    page.write_text(html.replace("/favicon.svg", "data:,").replace(
        "<head>", """<head><meta http-equiv="Content-Security-Policy" content="default-src 'self'">"""
    ).replace("</head>", '<script src="/assets/start.js"></script></head>'), encoding="utf-8")
    # Chrome's virtual clock can expire before the browser grants the initial Web Lock.
    # Hold a network request open until the real bootstrap response arrives.
    (output / "assets/start.js").write_text('fetch("/await-bootstrap");', encoding="utf-8")
    sample = (frontend.parent / "examples/library.json").read_text()
    (output / "assets/check.js").write_text("""
let step = 0;
function fill(input, value) {
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, value);
  input.dispatchEvent(new Event('input', { bubbles: true }));
}
const observer = new MutationObserver(() => {
  const nav = [...document.querySelectorAll('nav button')].find(b => b.textContent === 'API Hub');
  const input = document.querySelector('.api-hub input');
  const save = document.querySelector('.api-hub .button-primary');
  const row = document.querySelector('.hub-record');
  const toggle = document.querySelector('[aria-label="Enable getBook"]');
  if (!step && nav) {
    step++;
    nav.click();
  } else if (step === 1 && input && row) {
    step = sessionStorage.getItem('removeRevision') ? 20 : 4;
    row.click();
  } else if (step === 20 && document.querySelector('.delete-api')) {
    step++;
    document.querySelector('.delete-api').click();
  } else if (step === 21 && document.querySelector('.delete-api-confirm')) {
    step++;
    document.querySelector('.delete-api-confirm button').click();
  } else if (step === 22 && document.querySelector('.hub-heading .delete-api')) {
    step++;
    document.querySelector('.hub-heading .delete-api').click();
  } else if (step === 23 && document.querySelector('.delete-api-confirm .delete-api')) {
    step++;
    document.querySelector('.delete-api-confirm .delete-api').click();
  } else if (step === 1 && input && !sessionStorage.getItem('uploaded')) {
    step++;
    const transfer = new DataTransfer();
    transfer.items.add(new File([SAMPLE], 'library.json'));
    input.files = transfer.files;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  } else if (step === 2 && save && !save.disabled) {
    step++;
    save.click();
  } else if (step === 4 && document.querySelector('.connect-api')) {
    step = 10;
    fill(document.querySelector('.api-connection input[type=password]'), 'synthetic-browser-credential');
    queueMicrotask(() => document.querySelector('.connect-api').click());
  } else if (step === 10 && toggle && !toggle.disabled && toggle.getAttribute('aria-checked') === 'false') {
    step = 11;
    toggle.closest('.tool-row').querySelector('.tool-actions button:nth-child(2)').click();
  } else if (step === 11 && document.querySelector('.tool-row input[type=number]')) {
    step = 12;
    const field = document.querySelector('.tool-row input[type=number]');
    fill(field, '7');
    queueMicrotask(() => field.form.requestSubmit());
  } else if (step === 12 && document.querySelector('.tool-row pre')?.textContent.includes('Browser fixture')
             && toggle.getAttribute('aria-checked') === 'false' && !toggle.disabled) {
    step = 5;
    toggle.click();
  } else if (step === 5 && toggle?.getAttribute('aria-checked') === 'true' && !toggle.disabled) {
    step++;
    toggle.click();
  } else if (step === 6 && toggle?.getAttribute('aria-checked') === 'false' && !toggle.disabled) {
    step++;
    toggle.closest('.tool-row').querySelector('.remove-tool').click();
  } else if (step === 7 && toggle) {
    const confirm = toggle.closest('.tool-row').querySelectorAll('.remove-tool')[1];
    if (confirm) {
      step++;
      confirm.click();
    }
  }
});
observer.observe(document, {childList: true, subtree: true, attributes: true});
""".replace("SAMPLE", json.dumps(sample)), encoding="utf-8")
    files = StaticFiles(directory=output, html=True)
    seen = []

    async def combined(scope, receive, send):
        if scope["type"] != "http":
            return await api.app(scope, receive, send)
        if scope["path"] == "/await-bootstrap":
            for _ in range(400):
                if seen:
                    break
                await asyncio.sleep(0.01)
            await send({"type": "http.response.start", "status": 204, "headers": []})
            return await send({"type": "http.response.body", "body": b""})
        if scope["path"].startswith(("/assets/", "/index.html", "/favicon")):
            return await files(scope, receive, send)

        async def record(message):
            if message["type"] == "http.response.start":
                seen.append((scope["path"], message["status"]))
            await send(message)

        await api.app(scope, receive, record)

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        monkeypatch.setattr(api, "DASHBOARD_ORIGIN", origin)
        server = uvicorn.Server(uvicorn.Config(
            combined, log_config=None, access_log=False, ws="none", interface="asgi3",
        ))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            profile = tmp_path / "browser"
            for run in range(10):
                if run == 1:
                    page.write_text(page.read_text(encoding="utf-8").replace(
                        "</body>", '<script src="/assets/check.js"></script></body>'), encoding="utf-8")
                if run == 2:
                    script = output / "assets/check.js"
                    script.write_text("sessionStorage.setItem('uploaded','1');\n" + script.read_text(), encoding="utf-8")
                if run == 3:
                    script.write_text("sessionStorage.setItem('removeRevision','1');\n" + script.read_text(), encoding="utf-8")
                if run == 4:
                    fetch.return_value = b'{"status":"ok"}'
                    script.write_text("""
let stage = 0;
const doc = {openapi:'3.1.0', info:{title:'Health',version:'1'}, paths:{
  '/api/health':{get:{responses:{200:{description:'ok',content:{'application/json':{schema:{}}}}}}}
}};
new MutationObserver(() => {
  const find = text => [...document.querySelectorAll('button')].find(b => b.textContent === text && !b.disabled);
  const input = document.querySelector('.api-hub input[type=file]');
  const textarea = document.querySelector('.tool-row textarea[rows]');
  if (stage === 0 && find('API Hub')) {
    stage++; find('API Hub').click();
  } else if (stage === 1 && input) {
    stage++;
    const transfer = new DataTransfer();
    transfer.items.add(new File([JSON.stringify(doc)], 'health.json'));
    input.files = transfer.files;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  } else if (stage === 2 && find('Save API')) {
    stage++; find('Save API').click();
  } else if (stage === 3 && document.querySelector('.api-connection input[type=url]')) {
    stage++;
    const input = document.querySelector('.api-connection input[type=url]');
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    setter.call(input, 'http://127.0.0.1:8001');
    input.dispatchEvent(new Event('input', {bubbles:true}));
  } else if (stage === 4 && document.querySelector('.api-connection input').value.includes('8001')) {
    stage++; find('Connect API').click();
  } else if (stage === 5 && find('Detect response')) {
    stage++; find('Detect response').click();
  } else if (stage === 6 && textarea && find('Cancel')) {
    stage++; find('Cancel').click();
  } else if (stage === 7 && find('Detect response') && !find('Test')) {
    stage++; find('Detect response').click();
  } else if (stage === 8 && textarea && find('Confirm schema') && JSON.parse(textarea.value).properties.status.type === 'string') {
    stage++; find('Confirm schema').click();
  } else if (stage === 9 && find('Test connection')) {
    stage++; find('Test connection').click();
  }
}).observe(document, {childList:true,subtree:true,attributes:true});
""", encoding="utf-8")
                if run == 5:
                    fetch.reset_mock()
                    fetch.return_value = b'{"results":[{"title":"Search fixture"}]}'
                    doc = json.loads((frontend.parent / "examples/tavily-search.openapi.json").read_text())
                    doc["paths"]["/items"] = {"delete": {"responses": {"204": {"description": "Deleted"}}}}
                    script.write_text("""
let stage = 0;
function fill(input, value) {
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, value);
  input.dispatchEvent(new Event('input', { bubbles: true }));
}
new MutationObserver(() => {
  const find = text => [...document.querySelectorAll('button')].find(b => b.textContent === text && !b.disabled);
  const input = document.querySelector('.api-hub input[type=file]');
  const token = document.querySelector('.api-connection input[type=password]');
  if (!stage && find('API Hub')) {
    stage++; find('API Hub').click();
  } else if (stage === 1 && input) {
    stage++;
    const transfer = new DataTransfer();
    transfer.items.add(new File([SAMPLE], 'search.json'));
    input.files = transfer.files;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  } else if (stage === 2 && find('Save API')) {
    stage++; find('Save API').click();
  } else if (stage === 3 && token && token.placeholder.includes('Bearer')) {
    stage++; fill(token, 'synthetic-search-credential');
    queueMicrotask(() => find('Connect API').click());
  } else if (stage === 4 && find('Test')) {
    stage++; find('Test').click();
  } else if (stage === 5 && find('Run test')) {
    stage++;
    fill(document.querySelector('.tool-row input[type=text]'), 'fixture');
    fill(document.querySelector('.tool-row input[type=number]'), '2');
    queueMicrotask(() => find('Run test').click());
  } else if (stage === 6 && document.body.textContent.includes('Search fixture')) {
    stage++; find('Preview request').click();
  } else if (stage === 7 && find('Validate request')) {
    stage++; find('Validate request').click();
  } else if (stage === 8 && document.body.textContent.includes("Nothing sent")) {
    stage++; document.querySelector('[aria-label="Enable tavilySearch"]').click();
  }
}).observe(document, {childList:true,subtree:true,attributes:true});
""".replace("SAMPLE", json.dumps(json.dumps(doc))), encoding="utf-8")
                if run in (6, 7):
                    script.write_text("""
let stage = 0;
new MutationObserver(() => {
  const find = text => [...document.querySelectorAll('button')].find(b => b.textContent === text && !b.disabled);
  const suggestion = [...document.querySelectorAll('.studio-suggestion')].find(b => b.textContent.includes('Tavily'));
  const toggle = document.querySelector('.studio [aria-label="Assign tavilySearch"]');
  if (!stage && find('Agent Studio')) {
    stage++; find('Agent Studio').click();
  } else if (stage === 1 && suggestion && CREATE) {
    stage++; suggestion.click();
  } else if (stage === 2 && toggle?.getAttribute('aria-checked') === 'true') {
    stage++; toggle.click();
  } else if (stage === 3 && toggle?.getAttribute('aria-checked') === 'false') {
    stage++; toggle.click();
  } else if (stage === 4 && toggle?.getAttribute('aria-checked') === 'true' && find('Save draft')) {
    stage++; find('Save draft').click();
  } else if (stage === 5 && find('Publish')) {
    stage++; find('Publish').click();
  } else if (stage === 6 && find('Pause')) {
    stage++; find('Pause').click();
  } else if (stage === 7 && find('Republish')) {
    stage++; find('Republish').click();
  }
}).observe(document, {childList:true,subtree:true,attributes:true});
""".replace("CREATE", json.dumps(run == 6)), encoding="utf-8")
                if run == 8:
                    service.llm_manager = object()
                    monkeypatch.setattr(model, "propose", AsyncMock(return_value=model.Choice(
                        route=1, arguments=[{"name": "body.query", "value": "flowers"}])))
                    fetch.reset_mock()
                    script.write_text("""
let stage = 0;
new MutationObserver(() => {
  const find = text => [...document.querySelectorAll('button')].find(b => b.textContent.includes(text));
  const input = document.querySelector('.chat-composer textarea');
  if (!stage && find('Test chat')) {
    stage++; find('Test chat').click();
  } else if (stage === 1 && find('AI Supervisor')) {
    stage++; find('AI Supervisor').click();
  } else if (stage === 2 && input?.placeholder.includes('Supervisor')) {
    stage++;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(input, 'Find flowers');
    input.dispatchEvent(new Event('input', { bubbles: true }));
    queueMicrotask(() => input.form.requestSubmit());
  }
}).observe(document, {childList:true,subtree:true,attributes:true});
""", encoding="utf-8")
                if run == 9:
                    script.write_text("""
let stage = 0;
new MutationObserver(() => {
  const find = text => [...document.querySelectorAll('button')].find(b => b.textContent.includes(text));
  const sites = document.querySelector('.web-grid textarea');
  const switches = document.querySelectorAll('.web-grid input[role=switch]');
  if (!stage && find('Website Chat')) {
    stage++; find('Website Chat').click();
  } else if (stage === 1 && switches.length > 1 && !sites.matches(':disabled')) {
    stage++;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(sites, 'https://example.invalid');
    sites.dispatchEvent(new Event('input', { bubbles: true }));
    switches[0].click();
    switches[1].click();
    queueMicrotask(() => find('Save website settings').click());
  }
}).observe(document, {childList:true,subtree:true,attributes:true});
""", encoding="utf-8")
                result = subprocess.run([
                    os.environ["STUDIO_TEST_CHROME"], "--headless", "--no-first-run",
                    f"--user-data-dir={profile}", "--disable-background-networking",
                    "--disable-sync", "--no-default-browser-check", "--disable-extensions",
                    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                    "--disable-gpu", "--virtual-time-budget=10000", "--dump-dom", origin + "/index.html",
                ], capture_output=True, check=True, timeout=40)
                if run == 0:
                    assert b"Your support workspace" in result.stdout
                elif run == 9:
                    assert b"Copy embed code" in result.stdout and b"data-deployment-id" in result.stdout, seen
                    assert seen.count(("/website", 200)) == 2
                elif run == 8:
                    assert b"Search fixture" in result.stdout and b"runtime-step" in result.stdout, [s for _, s in seen]
                    fetch.assert_awaited_once()
                elif run in (6, 7):
                    assert b"published" in result.stdout and b"v4" in result.stdout, (
                        run, [s for path, s in seen if path.startswith("/agent-studio")],
                        b"Off in API Hub" in result.stdout, b"Unavailable" in result.stdout, b"role=\"alert\"" in result.stdout)
                    assert sum(path.endswith("/status") and code == 200 for path, code in seen if path.startswith("/agent-studio/")) == (3 if run == 6 else 0)
                elif run == 5:
                    assert b"Nothing sent" in result.stdout, [code for _, code in seen]
                    assert b'aria-checked="true"' in result.stdout, [s for path, s in seen if path.startswith("/tools/")]
                    fetch.assert_awaited_once()
                    assert fetch.await_args.args[-1] == {"query": "fixture", "max_results": 2}
                elif run == 4:
                    assert b"Validated GET response" in result.stdout, [code for _, code in seen]
                    fetch.assert_awaited_with("http://127.0.0.1:8001", "/api/health", "", "")
                elif run == 3:
                    assert b"Deleted Library" in result.stdout and b"No saved APIs" in result.stdout
                    assert b"getBook" not in result.stdout
                    assert sum(path.startswith("/api-hub/imports/") and code == 200 for path, code in seen) == 2
                else:
                    assert b"Saved " in result.stdout and b"Revision 1" in result.stdout, (run, [s for _, s in seen])
                    assert b"getBook" in result.stdout and b"editBook" in result.stdout
                    assert seen.count(("/api-hub/imports", 200)) == (2 if run == 1 else 1)
                    if run == 1:
                        assert ("/api-hub/preview", 200) in seen
                        assert result.stdout.count(b'role="switch"') == 2
                    else:
                        assert any(path.startswith("/api-hub/imports/") and code == 200 for path, code in seen)
                        assert result.stdout.count(b'role="switch"') == 1, (
                            [status for path, status in seen if path.startswith("/tools/")],
                            fetch.await_count, b'API connected' in result.stdout, b'Run test' in result.stdout,
                            b'Browser fixture' in result.stdout)
                        with sessions() as db:
                            removed = db.scalar(select(Tool).where(Tool.operation_id == "getBook"))
                            assert removed.deleted and not removed.enabled and removed.revision == 5
                            fetch.assert_awaited_once()
                assert seen[0] == ("/workspace/bootstrap", 200)
                assert seen.count(seen[0]) == 1
                assert {("/agents", 200), ("/google/status", 200), ("/whatsapp/config", 200)} <= set(seen)
                with sessions() as db:
                    assert db.scalar(select(func.count()).select_from(Company)) == 1
                seen.clear()
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive()
