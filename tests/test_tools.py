"""T03. Loopback TLS exists only in test-owned socket wiring."""
import asyncio
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import ssl
from threading import Thread
from unittest.mock import AsyncMock
from uuid import UUID

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from fastapi import HTTPException
import pytest
from sqlalchemy import select

from data_connection.db_models import Company
from studio.models import ApiConnection, Tool, ToolCredential
from studio.api_hub.importer import normalize
from sqlalchemy.orm import Session
from studio.policy.reads import destination, public_address
from studio.tools import transport
from studio.tools.detection import suggest
from studio.tools.service import bind

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def health_catalog(client):
    client.post("/workspace/bootstrap")
    doc = {"openapi": "3.1.0", "info": {"title": "Health", "version": "1"},
           "paths": {"/api/health": {"get": {"responses": {"200": {"description": "Health", "content": {
               "application/json": {"schema": {}}}}}}}}}
    response = client.post("/api-hub/imports", json=doc)
    assert response.status_code == 200
    return "/tools/catalog/" + response.json()["id"]


def test_local_test_mode(client, monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            hits.append((self.path, self.headers.get("Authorization"), self.headers.get("X-API-Key")))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"ok","access_token":"ignored"}')

    hits = []
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            catalog = health_catalog(client)
            route = catalog + "/connection"
            row = read(client, catalog)
            assert row["needs_schema"]
            base = f"http://127.0.0.1:{server.server_port}"
            payload = {"base": base, "auth": "public", "revisions": {row["id"]: 1}}
            for invalid in ("http://127.0.0.1:8000", base + "/api", base.replace("127.0.0.1", "example.invalid"),
                            base.replace("http://", "https://")):
                assert client.put(route, json={**payload, "base": invalid}).status_code == 403
            connected_response = client.put(route, json=dict(
                payload, auth="api_key", header="X-API-Key", key="fixture"))
            assert connected_response.status_code == 200 and "fixture" not in connected_response.text
            connected = client.get(catalog).json()[0]
            assert connected["destination"] == base and connected["local_only"]
            assert invoke(client, connected, {}).status_code == 403
            for bad in ("{}", "not JSON", '{"type":"string","type":"number"}', '{"$ref":"https://example.invalid"}'):
                assert patch(client, connected, response_schema=bad).status_code == 422
            assert hits == []
            detected = detect(client, connected)
            assert detected.status_code == 200 and "ignored" not in detected.text and "access_token" not in detected.text
            definition = detected.json()["suggestion"]
            assert definition == {"type": "object", "required": ["status"], "properties": {"status": {"type": "string"}}}
            assert read(client, catalog) == connected
            assert invoke(client, connected, {}).status_code == 403
            tool = patch(client, connected, response_schema=json.dumps(definition)).json()
            assert not tool["enabled"] and not tool["can_detect"]
            assert detect(client, connected).status_code == detect(client, tool).status_code == 409
            tool = patch(client, tool, enabled=True).json()
            assert tool["enabled"]
            assert len(hits) == 1
            assert invoke(client, tool, {}).json()["result"] == {"status": "ok"}
            assert hits == [("/api/health", None, "fixture")] * 2
        finally:
            server.shutdown()


@pytest.mark.parametrize(("scheme_name", "security_scheme", "token", "expected_header"), [
    ("apiKeyAuth", {"type": "apiKey", "in": "header", "name": "X-API-Key"},
     "synthetic-local-key", ("X-API-Key", "synthetic-local-key")),
    ("bearerAuth", {"type": "http", "scheme": "bearer"},
     "synthetic-local-token", ("Authorization", "Bearer synthetic-local-token")),
])
def test_local_declared_credentials(client, scheme_name, security_scheme, token, expected_header):
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            authorization = self.headers.get("Authorization")
            hits.append(("Authorization", authorization) if authorization else
                        ("X-API-Key", self.headers.get("X-API-Key")))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            client.post("/workspace/bootstrap")
            doc = {"openapi": "3.1.0", "info": {"title": "Credential", "version": "1"},
                   "paths": {"/api/health": {"get": {"security": [{scheme_name: []}],
                     "responses": {"200": {"description": "Health", "content": {
                       "application/json": {"schema": {"type": "object", "required": ["status"],
                         "properties": {"status": {"type": "string"}}}}}}}}}},
                   "components": {"securitySchemes": {scheme_name: security_scheme}}}
            imported = client.post("/api-hub/imports", json=doc)
            assert imported.status_code == 200
            catalog = "/tools/catalog/" + imported.json()["id"]
            row = read(client, catalog)
            response = client.put(catalog + "/connection", json={
                "base": f"http://127.0.0.1:{server.server_port}",
                "revisions": {row["id"]: row["revision"]},
                "credentials": {scheme_name: token},
            })
            assert response.status_code == 200 and token not in response.text
            connected = read(client, catalog)
            result = invoke(client, connected, {})
            assert result.status_code == 200 and result.json()["result"] == {"status": "ok"}
            assert hits == [expected_header]
        finally:
            server.shutdown()


@pytest.mark.parametrize("reply", ["slow", "error", "stream"])
def test_local_dashboard_chat(client, reply):
    from time import sleep

    hits = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            hits.append(self.path)
            if reply == "slow":
                sleep(8.5)
            self.send_response(422 if reply == "error" else 200)
            self.send_header("Content-Type", "text/event-stream" if reply == "stream" else "application/json")
            self.end_headers()
            self.wfile.write(b'{"answer":"private-fixture"}')

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            client.post("/workspace/bootstrap")
            op = {"responses": {"200": {"description": "chat", "content": {"application/json": {"schema": {}}}}}}
            doc = {"openapi": "3.1.0", "info": {"title": "Chat", "version": "1"},
                   "paths": {"/api/chat": {"post": op}}}
            catalog = "/tools/catalog/" + client.post("/api-hub/imports", json=doc).json()["id"]
            row, = client.get(catalog).json()
            tool, = client.put(catalog + "/connection", json={
                "base": f"http://127.0.0.1:{server.server_port}", "auth": "public",
                "revisions": {row["id"]: row["revision"]}}).json()
            result = invoke(client, tool, {})
            assert hits == ["/api/chat"]
            assert "private-fixture" not in result.text
            if reply == "slow":
                assert result.status_code == 200 and result.json()["elapsed_ms"] >= 8000
            else:
                assert result.status_code == 502
                assert ("HTTP 422" if reply == "error" else "event stream") in result.json()["detail"]
        finally:
            server.shutdown()


def test_local_all_declared_methods_execute_with_credential(client):
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def handle_method(self):
            size = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(size) if size else b""
            hits.append((self.command, self.path, self.headers.get("X-API-Key"), body))
            if self.command == "DELETE":
                self.send_response(204)
                self.end_headers()
                return
            self.send_response(201 if self.command == "POST" else 200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": self.command.lower()}).encode())

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = handle_method

    status_schema = {"type": "object", "required": ["status"],
                     "properties": {"status": {"type": "string"}}}
    body_schema = {"type": "object", "required": ["name"],
                   "properties": {"name": {"type": "string"}}}
    responses = lambda code: {str(code): {"description": "ok", "content": {
        "application/json": {"schema": status_schema}}}}
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            client.post("/workspace/bootstrap")
            item_path = {"parameters": [{"name": "item_id", "in": "path", "required": True,
                                        "schema": {"type": "string"}}]}
            body = {"required": True, "content": {"application/json": {"schema": body_schema}}}
            doc = {"openapi": "3.1.0", "info": {"title": "Local CRUD", "version": "1"},
                   "components": {"securitySchemes": {"apiKeyAuth": {
                       "type": "apiKey", "in": "header", "name": "X-API-Key"}}},
                   "security": [{"apiKeyAuth": []}],
                   "paths": {
                       "/items": {
                           "get": {"responses": responses(200)},
                           "post": {"requestBody": body, "responses": responses(201)},
                       },
                       "/items/{item_id}": {
                           "parameters": item_path["parameters"],
                           "put": {"requestBody": body, "responses": responses(200)},
                           "patch": {"requestBody": body, "responses": responses(200)},
                           "delete": {"responses": {"204": {"description": "deleted"}}},
                       },
                   }}
            imported = client.post("/api-hub/imports", json=doc)
            assert imported.status_code == 200
            catalog = "/tools/catalog/" + imported.json()["id"]
            rows = client.get(catalog).json()
            revisions = {row["id"]: row["revision"] for row in rows}
            connected = client.put(catalog + "/connection", json={
                "base": f"http://127.0.0.1:{server.server_port}",
                "revisions": revisions,
                "credentials": {"apiKeyAuth": "synthetic-local-key"},
            })
            assert connected.status_code == 200
            by_method = {row["operation_id"].split(" ", 1)[0]: row for row in connected.json()}
            cases = [
                ("GET", {}, None, 200, {"status": "get"}),
                ("POST", {}, {"name": "created"}, 201, {"status": "post"}),
                ("PUT", {"path.item_id": "one"}, {"name": "updated"}, 200, {"status": "put"}),
                ("PATCH", {"path.item_id": "one"}, {"name": "patched"}, 200, {"status": "patch"}),
                ("DELETE", {"path.item_id": "one"}, None, 204,
                 {"status_code": 204, "response": "Request completed; no response schema was declared."}),
            ]
            for method, arguments, body_value, status, expected in cases:
                row = by_method[method]
                response = client.post(url(row) + "/test", json={
                    "revision": row["revision"], "arguments": arguments, "body": body_value,
                })
                assert response.status_code == 200, response.text
                assert response.json()["status_code"] == status
                assert response.json()["result"] == expected
            assert [item[0] for item in hits] == ["GET", "POST", "PUT", "PATCH", "DELETE"]
            assert all(item[2] == "synthetic-local-key" for item in hits)
            assert [json.loads(item[3]) for item in hits[1:4]] == [
                {"name": "created"}, {"name": "updated"}, {"name": "patched"}]
            assert all(not row["enabled"] and row["local_only"] for row in connected.json())
        finally:
            server.shutdown()


def test_custom_auth(client, applications):
    catalog = health_catalog(client)
    route = catalog + "/connection"
    tool = read(client, catalog)
    tool = patch(client, tool, response_schema='{"type":"string"}').json()
    def connect(**kwargs):
        revisions = {r["id"]: r["revision"] for r in client.get(catalog).json()}
        return client.put(route, json={"base": "https://library.invalid", "revisions": revisions, **kwargs})

    key = secrets.token_hex()
    for header in ("Host", "X-Forwarded-Key", "Authorization", "X-Api-Key\r\nInjected", "Cookie"):
        result = connect(auth="api_key", header=header, key=key)
        assert result.status_code == 422 and key not in result.text
    assert connect(auth="public", key=key).status_code == 422
    response = connect(auth="api_key", header="X-Project-Key", key=key)
    assert response.status_code == 200 and key not in response.text
    server = applications["library.invalid"]
    server.header, server.expected, server.body = "X-Project-Key", key, b'"ok"'
    assert invoke(client, read(client, catalog), {}).json()["result"] == "ok"
    assert connect(auth="api_key", header="X-New-Key").status_code == 422
    assert connect(auth="public").status_code == 200
    assert not read(client, catalog)["credential_saved"]
    assert connect(auth="bearer", key=key).status_code == 200
    server.header, server.expected = "Authorization", "Bearer " + key
    assert invoke(client, read(client, catalog), {}).status_code == 200
    assert connect(auth="public").status_code == 200
    server.expected = None
    assert invoke(client, read(client, catalog), {}).status_code == 200
    assert server.hits == [("/api/health", True)] * 3


def save(client, filename="library.json"):
    client.post("/workspace/bootstrap")
    response = client.post("/api-hub/imports", content=(EXAMPLES / filename).read_bytes(),
                           headers={"Content-Type": "application/" + filename.rsplit(".", 1)[1]})
    assert response.status_code == 200
    return "/tools/catalog/" + response.json()["id"]


def test_existing_import_backfill(empty_engine, upgrade):
    upgrade(target="0003_whatsapp_phone")
    definition = normalize((EXAMPLES / "library.json").read_bytes(), "application/json")
    with Session(empty_engine) as db:
        company = Company(company="Fixture")
        db.add(company)
        db.flush()
        db.add(ApiConnection(company_id=company.id, title="Library", revision=1,
                             fingerprint="fixture", definition=definition))
        db.commit()
    upgrade()
    upgrade()
    with Session(empty_engine) as db:
        assert db.scalar(select(ApiConnection.definition)) == definition
        rows = db.scalars(select(Tool)).all()
        assert len(rows) == 2 and all(not t.enabled and not t.approved_base for t in rows)


def read(client, catalog):
    return next(t for t in client.get(catalog).json() if t["operation_id"] != "editBook")


def url(row):
    return "/tools/" + row["id"]


def patch(client, row, **fields):
    return client.patch(url(row), json={"revision": row["revision"], **fields})


def test_controls(client, client_factory, sessions):
    catalog = save(client)
    other = client_factory()
    other.post("/workspace/bootstrap")
    row = read(client, catalog)
    write = next(t for t in client.get(catalog).json() if t["operation_id"] == "editBook")
    assert not row["enabled"] and not write["enabled"]
    assert patch(client, write, enabled=True).status_code == 403
    assert patch(client, row, enabled=True).status_code == 403
    assert patch(client, row, enabled=True, name="Changed").status_code == 422
    invalid = patch(client, row, credential="private-value\n")
    assert invalid.status_code == 422 and "private-value" not in invalid.text
    assert patch(client, row, destination="https://example.invalid").status_code == 422
    assert other.get(catalog).status_code == patch(other, row, enabled=True).status_code == 404
    assert other.request("DELETE", url(row), json={"revision": 1}).status_code == 404
    assert client.post(url(row) + "/test", json={"revision": 1, "arguments": {}}).status_code == 403
    updated = patch(client, row, name="Find book", description="Look up by ID").json()
    assert updated["name"] == "Find book" and updated["revision"] == 2
    assert patch(client, row, name="stale").status_code == 409
    assert client.request("DELETE", url(row), json={"revision": 2}).status_code == 200
    assert client.get(save(client)).json() == [write]
    assert patch(client, updated, enabled=True).status_code == 404


def enable(client, sessions, filename, host):
    catalog = save(client, filename)
    row = read(client, catalog)
    with sessions() as db:
        bind(db, db.scalar(select(Company.id)), UUID(row["id"]), 1, "https://" + host + "/v1")
    row = read(client, catalog)
    assert patch(client, row, enabled=True).status_code == 403
    secret = secrets.token_hex(16)
    response = patch(client, row, credential=secret)
    assert response.status_code == 200 and secret not in response.text
    row = patch(client, response.json(), enabled=True).json()
    assert row["enabled"] and secret not in client.get(catalog).text
    with sessions() as db:
        assert secret not in db.get(ToolCredential, UUID(row["id"])).ciphertext
    return row, secret


def invoke(client, row, args):
    return client.post(url(row) + "/test", json={"revision": row["revision"], "arguments": args})


def detect(client, row, **args):
    return client.post(url(row) + "/detect", json={"revision": row["revision"], "arguments": args})


def test_detection_scoped_authenticated_get(client, client_factory, applications):
    client.post("/workspace/bootstrap")
    doc = json.loads((EXAMPLES / "library.json").read_bytes())
    doc["paths"]["/books/{id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"] = {}
    catalog = "/tools/catalog/" + client.post("/api-hub/imports", json=doc).json()["id"]
    row = read(client, catalog)
    args = {"path.id": 12, "query.language": "en"}
    assert detect(client, row, **args).status_code == 403
    other = client_factory()
    other.post("/workspace/bootstrap")
    assert detect(other, row, **args).status_code == 404
    payload = {"base": "https://library.invalid", "revisions": {
        item["id"]: item["revision"] for item in client.get(catalog).json()}}
    assert client.put(catalog + "/connection", json=payload).status_code == 200
    row = read(client, catalog)
    assert detect(client, row, **args).status_code == 403
    secret = secrets.token_hex()
    row = patch(client, row, credential=secret).json()
    assert row["can_detect"]
    assert detect(client, row).status_code == 422
    assert detect(client, row, **args, url="https://other.invalid").status_code == 422
    write = next(t for t in client.get(catalog).json() if t["operation_id"] == "editBook")
    assert detect(client, write, **args).status_code == 422
    server = applications["library.invalid"]
    assert server.hits == []
    server.header, server.expected = "Authorization", "Bearer " + secret
    server.body = json.dumps({"title": "private text", "apiKey": secret}).encode()
    response = detect(client, row, **args)
    assert response.status_code == 200 and "private text" not in response.text and secret not in response.text
    assert response.json()["suggestion"]["properties"] == {"title": {"type": "string"}}
    assert server.hits == [("/books/12?language=en", True)]
    for sample in (b"[]", b"invalid JSON", b'[1,"text"]', b'{"password":"hidden"}', b"null",
                   b'{"x":1,"x":2}', b'{"x":NaN}', b"[" * 15 + b"1" + b"]" * 15):
        server.body = sample
        assert detect(client, row, **args).status_code == 502
    assert read(client, catalog) == row


def test_nested_suggestion():
    sample = {"items": [{"id": 1, "rating": 2, "label": None}, {"id": 2, "rating": 1.5,
               "label": "private", "optional": True, "secret": "hidden"}]}
    item = suggest(sample)["properties"]["items"]["items"]
    assert item["required"] == ["id", "label", "rating"]
    assert item["properties"] == {"id": {"type": "integer"}, "rating": {"type": "number"},
                                  "label": {"type": "string", "nullable": True}, "optional": {"type": "boolean"}}
    for invalid in (list(range(101)), {f"k{i}": i for i in range(65)}, {"missing": None}):
        with pytest.raises(ValueError):
            suggest(invalid)


def test_delete_saved_revision(client, client_factory, sessions):
    row, _ = enable(client, sessions, "library.json", "library.invalid")
    catalog = save(client)
    target = "/api-hub/imports/" + catalog.split("/")[-1]
    write = next(t for t in client.get(catalog).json() if t["operation_id"] == "editBook")
    assert client.request("DELETE", url(write), json={"revision": 1}).status_code == 200
    second = json.loads((EXAMPLES / "library.json").read_bytes())
    second["info"]["version"] = "2.0"
    retained = client.post("/api-hub/imports", json=second).json()
    other = client_factory()
    assert other.delete(target).status_code == 401
    foreign = save(other)
    assert other.delete(target).status_code == 404
    assert client.delete(target, headers={"Origin": "https://other.invalid"}).status_code == 403
    assert read(client, catalog)["credential_saved"]
    assert client.delete(target).status_code == 200
    assert client.delete(target).status_code == client.get(target).status_code == 404
    assert client.get(catalog).status_code == invoke(client, row, {"path.id": 1}).status_code == 404
    assert client.get("/api-hub/imports").json() == [retained]
    assert len(other.get(foreign).json()) == 2
    with sessions() as db:
        assert db.get(ToolCredential, UUID(row["id"])) is None
        assert db.get(Tool, UUID(write["id"])) is None
        assert db.get(Tool, UUID(row["id"])) is None
    fresh = read(client, save(client))
    assert fresh["id"] != row["id"] and not fresh["enabled"] and not fresh["credential_saved"]


def test_argument_denials_and_output(client, sessions, monkeypatch):
    row, secret = enable(client, sessions, "library.json", "library.invalid")
    fetch = AsyncMock()
    monkeypatch.setattr(transport, "fetch", fetch)
    for args in ({}, {"path.id": True}, {"path.id": "1"}, {"path.id": 1, "headers": "x"},
                 {"path.id": 1, "query.language": "other"}, {"path.id": 1, "url": "https://host.invalid"}):
        assert invoke(client, row, args).status_code == 422
    assert invoke(client, dict(row, revision=1), {"path.id": 2}).status_code == 409
    fetch.assert_not_called()
    for data in (b"not JSON", b"{}", b'{"title": 4}', json.dumps({"title": secret}).encode()):
        fetch.return_value = data
        result = invoke(client, row, {"path.id": 2})
        assert result.status_code == 502 and secret not in result.text
    disabled = patch(client, row, enabled=False).json()
    fetch.return_value = b'{"title":"Preview"}'
    assert invoke(client, disabled, {"path.id": 2}).status_code == 200
    assert not read(client, save(client))["enabled"]
    assert client.request("DELETE", url(row), json={"revision": disabled["revision"]}).status_code == 200
    with sessions() as db:
        assert db.get(ToolCredential, UUID(row["id"])) is None


@pytest.mark.parametrize("base", ["http://public.invalid", "https://localhost", "https://a.invalid:8080",
                                  "https://127.0.0.1", "https://a.invalid/../x", "https://user@a.invalid"])
def test_bad_origins(base):
    with pytest.raises(HTTPException):
        destination(base)


def test_address_policy(monkeypatch):
    for address in ("127.0.0.1", "10.0.0.1", "169.254.1.1", "::1", "::ffff:127.0.0.1", "224.0.0.1", "192.0.2.1"):
        with pytest.raises(HTTPException):
            public_address(address)

    async def check():
        public = (None, None, None, None, ("8.8.8.8", 443))
        local = (None, None, None, None, ("127.0.0.1", 443))
        resolver = AsyncMock(side_effect=[[public], [public, local], [local]])
        monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolver)
        connect = AsyncMock(side_effect=TimeoutError)
        monkeypatch.setattr(transport, "connect", connect)
        for status in (504, 403, 403):
            with pytest.raises(HTTPException) as error:
                await transport.fetch("test.invalid", "/", "", "")
            assert error.value.status_code == status
        connect.assert_awaited_once_with("8.8.8.8", "test.invalid")
    asyncio.run(check())


@pytest.fixture
def applications(tmp_path, monkeypatch):
    servers = {}
    trusted = ssl.create_default_context()
    hosts = ("library.invalid", "rooms.invalid", "api.tavily.com")
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hosts[0])])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(hours=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(h) for h in hosts]), critical=False)
            .sign(key, hashes.SHA256()))
    pem = tmp_path / "server.pem"
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM) + key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    trusted.load_verify_locations(cadata=cert.public_bytes(serialization.Encoding.PEM).decode())
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(pem)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.server.payloads.append((self.headers["Content-Type"], json.loads(
                self.rfile.read(int(self.headers["Content-Length"])))))
            self.do_GET()

        do_PUT = do_PATCH = do_POST

        def do_DELETE(self):
            self.do_GET()

        def do_GET(self):
            app = self.server
            app.hits.append((self.path, self.headers.get(app.header) == app.expected))
            app.methods.append(self.command)
            self.send_response(app.status)
            self.send_header("Content-Type", "application/json")
            if app.status == 302:
                self.send_header("Location", "https://redirect.invalid")
            self.end_headers()
            self.wfile.write(app.body)

    async def local_connect(address, host):
        assert address == "8.8.8.8"
        return await asyncio.open_connection("127.0.0.1", servers[host].server_port,
                                             ssl=trusted, server_hostname=host)

    monkeypatch.setattr(transport, "connect", local_connect)
    monkeypatch.setattr(transport, "resolve", AsyncMock(return_value="8.8.8.8"))
    try:
        for host in hosts:
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            server.socket = ctx.wrap_socket(server.socket, server_side=True)
            server.hits = []
            server.methods = []
            server.payloads = []
            server.status = 200
            servers[host] = server
            Thread(target=server.serve_forever, daemon=True).start()
        yield servers
    finally:
        for server in servers.values():
            server.shutdown()
            server.server_close()


def test_search_https(client, applications, client_factory):
    catalog = save(client, "tavily-search.openapi.json")
    row = read(client, catalog)
    assert row["eligible"] and row["declared_header"] == "Authorization"
    server = applications["api.tavily.com"]
    secret = secrets.token_hex()
    server.header, server.expected = "Authorization", "Bearer " + secret
    server.body = b'{"results":[{"title":"Synthetic","private":"hidden"}]}'
    config = {"revisions": {row["id"]: 1}, "credentials": {"bearerAuth": secret}}
    result = client.put(catalog + "/connection", json=dict(config, base="https://api.tavily.com/"))
    assert result.status_code == 200 and secret not in result.text
    row = result.json()[0]
    assert not row["enabled"] and not row["blocked"] and row["credential_saved"]
    route = url(row) + "/test"
    request = {"revision": row["revision"], "arguments": {}, "body": {"query": "sample", "max_results": 2}}
    other = client_factory()
    other.post("/workspace/bootstrap")
    assert other.post(route, json=request).status_code == 404
    for payload in (None, {}, {"query": 1}, {"query": "sample", "max_results": 6},
                    {"query": "sample", "url": "other"}):
        assert client.post(route, json=dict(request, body=payload)).status_code == 422
    assert server.hits == []
    result = client.post(route, json=request)
    assert result.json()["result"] == {"results": [{"title": "Synthetic"}]}
    assert server.hits == [("/search", True)]
    assert server.payloads == [("application/json", request["body"])]
    assert patch(client, row, enabled=True).json()["enabled"]
    assert client.post(route, json=request).status_code == 409
    assert len(server.hits) == 1


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_live_write_dispatch(client, applications, method):
    doc = json.loads((EXAMPLES / "library.json").read_bytes())
    path = doc["paths"]["/books/{id}"]
    del path["get"]
    operation = path.pop("put")
    path[method] = operation
    payload = {"book": {"title": "Fixture"}}
    if method == "delete":
        del operation["requestBody"]
        payload = None
    client.post("/workspace/bootstrap")
    saved = client.post("/api-hub/imports", json=doc).json()
    catalog = "/tools/catalog/" + saved["id"]
    row = client.get(catalog).json()[0]
    server = applications["library.invalid"]
    secret = secrets.token_hex()
    server.header, server.expected = "Authorization", "Bearer " + secret
    server.status, server.body = 204, b""
    configured = client.put(catalog + "/connection", json={
        "base": "https://library.invalid/v1", "credentials": {"reader": secret},
        "revisions": {row["id"]: row["revision"]},
    })
    assert configured.status_code == 200 and secret not in configured.text
    row = configured.json()[0]
    assert row["eligible"] and not row["previewable"] and not row["enabled"]
    data = {"revision": row["revision"], "arguments": {"path.id": 2}, "body": payload}
    result = client.post(url(row) + "/test", json=data)
    assert result.status_code == 200 and result.json()["status_code"] == 204, result.text
    assert result.json()["result"]["status_code"] == 204
    assert server.methods == [method.upper()]
    enabled = patch(client, row, enabled=True)
    assert enabled.status_code == 200 and enabled.json()["enabled"]


def test_real_https_reads(client, sessions, applications):
    library = applications["library.invalid"]
    catalog = save(client)
    secret = secrets.token_hex(16)
    book = read(client, catalog)
    response = client.put(catalog + "/connection", json={
        "base": "https://library.invalid/v1", "credentials": {"reader": secret},
        "revisions": {row["id"]: row["revision"] for row in client.get(catalog).json()},
    })
    assert response.status_code == 200 and secret not in response.text
    book = read(client, catalog)
    assert not book["enabled"] and not book["blocked"]
    library.header, library.expected = "Authorization", "Bearer " + secret
    library.body = b'{"title":"Fiction","internal":"hidden"}'
    result = invoke(client, book, {"path.id": 7, "query.language": "en"})
    assert result.status_code == 200 and result.json()["result"] == {"title": "Fiction"}
    assert library.hits == [("/v1/books/7?language=en", True)]
    assert read(client, catalog) == book
    rooms = applications["rooms.invalid"]
    room, key = enable(client, sessions, "rooms.yaml", "rooms.invalid")
    rooms.header, rooms.expected = "X-Building-Key", key
    rooms.body = b'["A","B"]'
    assert invoke(client, room, {"query.day": "2026-01-01"}).json()["result"] == ["A", "B"]
    assert rooms.hits == [("/v1/availability?day=2026-01-01", True)]
    for status in (302, 401, 429, 500, 200):
        library.status = status
        library.body = b"x" * 65537 if status == 200 else b""
        result = invoke(client, book, {"path.id": 7})
        assert result.status_code == (429 if status == 429 else 502)
    assert len(library.hits) == 6


def test_connect_once(client, client_factory, monkeypatch, sessions):
    resolver = AsyncMock(return_value="8.8.8.8")
    monkeypatch.setattr(transport, "resolve", resolver)
    doc = json.loads((EXAMPLES / "library.json").read_bytes())
    doc["paths"]["/second/{id}"] = json.loads(json.dumps(doc["paths"]["/books/{id}"]))
    second = doc["paths"]["/second/{id}"]
    del second["put"]
    second["get"]["operationId"] = "second"
    client.post("/workspace/bootstrap")
    saved = client.post("/api-hub/imports", json=doc).json()
    catalog = "/tools/catalog/" + saved["id"]
    route = catalog + "/connection"
    rows = client.get(catalog).json()
    secret = secrets.token_hex(16)
    payload = {"revisions": {r["id"]: 1 for r in rows if r["eligible"]},
               "base": "https://library.invalid/v1", "credentials": {"reader": secret}}
    assert len(payload["revisions"]) == 3
    other = client_factory()
    other.post("/workspace/bootstrap")
    assert other.put(route, json=payload).status_code == 404
    assert client.put(route, json=payload, headers={"Origin": "https://evil.invalid"}).status_code == 403
    assert client.put(route, json=dict(payload, base="http://localhost")).status_code == 403
    resolver.assert_not_called()
    resolver.side_effect = HTTPException(403, "Denied")
    assert client.put(route, json=payload).status_code == 403
    resolver.side_effect = None
    assert client.get(catalog).json() == rows
    result = client.put(route, json=payload)
    assert result.status_code == 200 and secret not in result.text
    assert client.put(route, json=payload).status_code == 409
    reads = result.json()
    assert all(r["eligible"] and r["credential_saved"] and not r["blocked"] and not r["enabled"]
               for r in reads)
    assert patch(client, reads[0], enabled=True).status_code == 200
    current = client.get(catalog).json()
    payload = {"base": "https://other.invalid", "revisions": {current[0]["id"]: current[0]["revision"]}}
    assert client.put(route, json=payload).status_code == 409
    payload["revisions"] = {r["id"]: r["revision"] for r in current}
    result = client.put(route, json=payload)
    assert result.status_code == 200
    assert all(not r["enabled"] and not r["credential_saved"] for r in result.json())
    with sessions() as db:
        assert db.scalar(select(ToolCredential)) is None
    result = client.put(route, json={"base": None, "revisions": {
        r["id"]: r["revision"] for r in result.json() if r["eligible"]}})
    assert result.status_code == 200 and all(not r["destination"] for r in result.json())
