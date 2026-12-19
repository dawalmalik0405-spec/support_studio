import json
from pathlib import Path

import pytest
import yaml

from studio.api_hub.importer import normalize
from studio.api_hub.reader import InvalidSpec, MAX_BYTES

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
BOOKS = (EXAMPLES / "library.json").read_bytes()
ROOMS = (EXAMPLES / "rooms.yaml").read_bytes()
JSON = "application/json"
YAML = "application/yaml"
SAVE = "/api-hub/imports"
PREVIEW = "/api-hub/preview"


def send(client, body=BOOKS, media=JSON, path=SAVE):
    return client.post(path, content=body, headers={"Content-Type": media})


def test_openapi31_fastapi_shapes():
    spec = json.loads(BOOKS)
    spec["openapi"] = "3.1.0"
    props = spec["components"]["schemas"]["Book"]["properties"]
    props["title"] = {"anyOf": [{"type": "string"}, {"type": "null"}]}
    props["pages"]["type"] = ["integer", "null"]
    spec["paths"]["/upload"] = {"post": {
        "requestBody": {"content": {"multipart/form-data": {"schema": {"type": "object"}}}},
        "responses": {"200": {"description": "ok", "content": {JSON: {}}}}}}
    data = normalize(json.dumps(spec).encode(), JSON)
    assert data == normalize(yaml.safe_dump(spec).encode(), YAML)
    fields = data["operations"][0]["responses"]["200"]["content"][JSON]["schema"]["properties"]
    assert fields["pages"]["nullable"] and fields["title"]["nullable"]
    assert data["operations"][-1]["requestBody"]["content"]["multipart/form-data"]["unsupported"]


def test_round_trip(client):
    client.post("/workspace/bootstrap")
    spec = json.loads(BOOKS)
    spec["components"]["schemas"]["Book"]["properties"]["title"].update(
        default="private-value", example="private-value", description="private-value")
    spec["x-extra"] = "private-value"
    preview = send(client, json.dumps(spec).encode(), path=PREVIEW)
    assert preview.status_code == 200 and "private-value" not in preview.text
    assert client.get(SAVE).json() == []
    normalized = preview.json()
    read, edit = normalized["operations"]
    assert read["method"] == "GET" and edit["method"] == "PUT"
    assert read["path"] == "/books/{id}" and read["servers"] == ["https://library.invalid/v1"]
    assert read["security"] == [{"reader": []}]
    assert normalized["securitySchemes"]["reader"]["scheme"] == "bearer"
    assert read["parameters"][0]["required"] and read["parameters"][1]["schema"]["enum"] == ["en", "fr"]
    assert set(read["responses"]) == {"200", "404"}
    book = read["responses"]["200"]["content"][JSON]["schema"]
    body = edit["requestBody"]
    assert body["required"] and body["content"][JSON]["schema"]["properties"]["book"] == book
    assert book["required"] == ["title"]
    saved = send(client, yaml.safe_dump(spec).encode(), YAML).json()
    assert saved == send(client).json() and saved["revision"] == 1
    assert client.get(SAVE + "/" + saved["id"]).json() == normalized
    spec["info"]["version"] = "2.0"
    assert send(client, json.dumps(spec).encode()).json()["revision"] == 2
    assert client.get(SAVE + "/" + saved["id"]).json() == normalized
    rooms = send(client, ROOMS, YAML).json()
    second = client.get(SAVE + "/" + rooms["id"]).json()
    assert second["operations"][0]["operationId"] == "GET /availability"
    assert second["securitySchemes"]["building"]["in"] == "header"
    assert len(client.get(SAVE).json()) == 3


def test_workspace_boundary(client, client_factory):
    assert send(client).status_code == send(client, path=PREVIEW).status_code == client.get(SAVE).status_code == 401
    client.post("/workspace/bootstrap")
    saved = send(client).json()
    other = client_factory()
    other.post("/workspace/bootstrap")
    assert other.get(SAVE).json() == []
    assert other.get(SAVE + "/" + saved["id"]).status_code == 404
    assert send(other).json()["id"] != saved["id"]
    assert client.get(SAVE).json() == [saved]


@pytest.mark.parametrize("raw,media", [
    (b"", JSON), (b"\xff", YAML), (b"\xef\xbb\xbf{}", JSON), (b"openapi: [", YAML),
    (b"x: !!python/object:invalid {}", YAML), (b"x: &x [*x]", YAML),
    (b"x: a\nx: b", YAML), (b'{"x":1,"x":2}', JSON),
    (b"[" * 50 + b"]" * 50, YAML), (b"[" * 50 + b"]" * 50, JSON),
    (b'{"a":NaN}', JSON), (b'{"a":"\\ud800"}', JSON),
])
def test_invalid_encoding_and_structure(raw, media):
    with pytest.raises(InvalidSpec):
        normalize(raw, media)


@pytest.mark.parametrize("before,after,reason", [
    (b"3.0.3", b"3.2.0", "openapi"),
    (b"getBook", b"editBook", "operationId"),
    (b"{id}", b"{other}", "parameters"),
    (b"application/json", b"text/plain", "content"),
    (b"#/components/schemas/Book", b"https://external.invalid", "local"),
    (b"#/components/schemas/Book", b"#/components/schemas/Missing", "unresolved"),
    (b'"type": "string"', b'"$ref": "#/components/schemas/Book"', "cyclic"),
    (b"library.invalid", b"user:password@library.invalid", "url"),
    (b'"minimum": 1', b'"oneOf": []', "oneOf"),
])
def test_unsupported(before, after, reason):
    with pytest.raises(InvalidSpec, match=reason):
        normalize(BOOKS.replace(before, after), JSON)


def test_rejected_imports_leave_no_rows(client):
    client.post("/workspace/bootstrap")
    assert send(client, b"x" * (1 + MAX_BYTES)).status_code == 413
    assert send(client, BOOKS, "text/plain").status_code == 415
    assert send(client, BOOKS.replace(b"editBook", b"getBook")).status_code == 422
    assert client.get(SAVE).json() == []


def test_inheritance_budget(client):
    client.post("/workspace/bootstrap")
    spec = json.loads(BOOKS)
    spec["servers"] = [{"url": "https://library.invalid/" + "a" * 200} for _ in range(60)]
    spec["paths"] = {f"/books{i}": {"get": {"responses": {"200": {"description": "OK"}}}}
                     for i in range(100)}
    result = send(client, json.dumps(spec).encode())
    assert result.status_code == 422 and "1 MiB" in result.text
    assert client.get(SAVE).json() == []


def test_preview_before_migration(client, monkeypatch):
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import Session

    client.post("/workspace/bootstrap")
    execute = Session.execute

    def unavailable(db, statement, *args, **kwargs):
        if "api_connections" in str(statement):
            raise OperationalError("private-query", {}, Exception())
        return execute(db, statement, *args, **kwargs)

    monkeypatch.setattr(Session, "execute", unavailable)
    response = client.get(SAVE)
    assert response.status_code == 503 and "private-query" not in response.text
    assert send(client, path=PREVIEW).status_code == 200
