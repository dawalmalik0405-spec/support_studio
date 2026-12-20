"""B01, S01 and S03 for the existing dashboard, without provider traffic."""
from concurrent.futures import ThreadPoolExecutor
import secrets
import hmac
import json
from uuid import UUID
from types import SimpleNamespace
from unittest.mock import Mock, patch

from sqlalchemy import func, select
import pytest

import app as api
from data_connection.db_models import Agent, Company, DriveConnection, WhatsAppConnection
from data_connection.google_drive import decrypt_refresh_token, encrypt_refresh_token
from data_connection.secret_encryption import decrypt_secret
from rag.services.rag_service import RAGService

BOOT = "/workspace/bootstrap"


def count(sessions, model=Company):
    with sessions() as db:
        return db.scalar(select(func.count()).select_from(model))


def create_agent(client):
    assert client.post(BOOT).status_code == 200
    result = client.post("/agents", json={"name": "Demo"})
    assert result.status_code == 201
    return result.json()["agent"]["id"]


def test_lifespan_recovers_on_failed_model_start(client_factory, service):
    service.start.side_effect = [RuntimeError("unavailable"), None]
    with pytest.raises(RuntimeError, match="unavailable"), client_factory():
        pytest.fail("Startup must fail")
    service.stop.assert_called_once()
    assert api.app.state.rag_service is None
    with client_factory() as client:
        assert client.get("/ready").status_code == 200
        service.is_ready.return_value = False
        assert client.get("/ready").status_code == 503
    assert service.stop.call_count == 2
    assert api.app.state.rag_service is None


def test_partial_model_start_releases_owned_processes(monkeypatch, client_factory):
    real = RAGService()
    monkeypatch.setattr(api, "RAGService", lambda: real)
    child = Mock()
    child.poll.return_value = None
    with patch("subprocess.Popen", return_value=child), patch(
        "requests.get", return_value=SimpleNamespace(status_code=200)
    ), patch("rag.services.rag_service.VectorStoreManager", side_effect=RuntimeError("index unavailable")):
        with pytest.raises(RuntimeError, match="index unavailable"), client_factory():
            pytest.fail("Startup must fail")
    child.terminate.assert_called_once()
    child.wait.assert_called_once()
    assert real.embedding_manager.process is None


def test_health_requires_live_owned_models(monkeypatch):
    rag = RAGService()
    rag.rag_pipeline = object()
    for manager in (rag.embedding_manager, rag.llm_manager):
        manager.process = Mock()
        manager.process.poll.return_value = None
    monkeypatch.setattr("requests.get", lambda *a, **kw: SimpleNamespace(status_code=200))
    assert rag.is_ready()
    rag.llm_manager.process.poll.return_value = 1
    assert not rag.is_ready()


def test_concurrent_dashboard_reads_do_not_provision(client, sessions):
    paths = ["/agents", "/google/status", "/google/login", "/whatsapp/config"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(client.get, paths))
    assert [r.status_code for r in responses] == [401] * len(paths)
    assert count(sessions) == 0
    assert client.post(BOOT).status_code == 200
    assert client.post(BOOT).status_code == 200
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert all(r.status_code == 200 for r in pool.map(client.get, paths[:2] + paths[3:]))
    assert count(sessions) == 1


def test_scope_reuse_and_foreign_resources(client, client_factory, sessions, service):
    agent_id = create_agent(client)
    other = client_factory()
    assert other.post(BOOT + "?workspace_id=" + agent_id).status_code == 200
    assert other.get("/agents").json()["agents"] == []
    assert count(sessions) == 2
    path = f"/agents/{agent_id}"
    assert other.patch(path, json={"name": "changed"}).status_code == 404
    assert other.delete(path).status_code == 404
    assert other.get(path + "/sources").status_code == 404
    assert other.post(path + "/sources/sync").status_code == 404
    assert other.post(path + "/chat", json={"message": "hello"}).status_code == 404
    assert other.put("/whatsapp/config", json={"agent_id": agent_id, "phone_number_id": "1"}).status_code == 404
    assert client.get("/agents").json()["agents"][0]["name"] == "Demo"
    service.ask_agent.assert_not_called()
    service.delete_agent.assert_not_called()


def test_private_surface_and_origin(client, sessions):
    for header in ({"origin": "https://example.invalid"}, {"origin": "null"},
                   {"host": "public.invalid"}, {"x-forwarded-for": "192.0.2.1"}):
        assert client.post(BOOT, headers=header).status_code == 403
    client.headers.pop("origin")
    assert client.post(BOOT).status_code == 403
    assert client.get("/agents", headers={"host": "public.invalid"}).status_code == 403
    assert client.post("/whatsapp/webhook", headers={"host": "public.invalid"},
                       json={"entry": []}).status_code == 200
    assert count(sessions) == 0


def test_mismatched_parent_binding_cannot_cross_workspaces(client, client_factory, sessions, service):
    first = UUID(create_agent(client))
    second = UUID(create_agent(client_factory()))
    with sessions() as db:
        wrong = WhatsAppConnection(
            company_id=db.get(Agent, first).company_id, agent_id=second, phone_number_id="123",
            encrypted_access_token="fixture", encrypted_app_secret="fixture",
            encrypted_verify_token="fixture",
        )
        db.add(wrong)
        db.commit()
    assert client.get("/whatsapp/config").json()["configured"] is False
    api._reply_to_whatsapp_message(str(wrong.id), "fixture", "question")
    service.ask_agent.assert_not_called()


def test_missing_schema_readiness_is_sanitized(client, monkeypatch):
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import Session

    failure = OperationalError("private statement", {}, Exception("internal"))
    monkeypatch.setattr(Session, "execute", Mock(side_effect=failure))
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json() == {"detail": "Database or schema unavailable."}


def test_expired_or_invalid_cookie_cannot_read_existing_workspace(client, sessions, monkeypatch):
    from itsdangerous import TimestampSigner

    create_agent(client)
    cookie = client.cookies.get("session")
    with monkeypatch.context() as mp:
        mp.setattr(TimestampSigner, "get_timestamp", lambda self: 0)
        assert client.get("/agents").status_code == 401
    client.cookies.clear()
    client.cookies.set("session", cookie + "invalid")
    assert client.get("/agents").status_code == 401
    assert count(sessions) == 1


def test_oauth_wrong_session_replay_and_redacted_failure(client, client_factory, monkeypatch, caplog):
    create_agent(client)
    other = client_factory()
    other.post(BOOT)
    state = secrets.token_hex()
    flow = Mock()
    marker = secrets.token_hex()
    flow.fetch_token.side_effect = RuntimeError(marker)
    api.oauth_flows[state] = flow
    monkeypatch.setattr(api, "Oauth", lambda: ("https://example.invalid", state))
    assert client.get("/google/login").status_code == 307
    params = {"code": "fixture", "state": state}
    assert other.get("/google/callback", params=params).status_code == 400
    flow.fetch_token.assert_not_called()
    response = client.get("/google/callback", params=params)
    assert response.status_code == 400
    assert marker not in response.text and marker not in caplog.text
    assert client.get("/google/callback", params=params).status_code == 400
    flow.fetch_token.assert_called_once()


def test_picker_no_store_and_refresh_rotation(client, sessions, monkeypatch):
    client.post(BOOT)
    original, rotated = secrets.token_hex(), secrets.token_hex()
    with sessions() as db:
        db.add(DriveConnection(company_id=db.scalar(select(Company.id)),
                               google_account_email="test@example.invalid",
                               refresh_token=encrypt_refresh_token(original)))
        db.commit()
    creds = SimpleNamespace(valid=True, refresh_token=rotated, token=secrets.token_hex())
    monkeypatch.setattr(api, "Credentials", lambda **kwargs: creds)
    response = client.get("/google/picker-token")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert set(response.json()) == {"access_token"}
    assert original not in response.text and rotated not in response.text
    with sessions() as db:
        assert decrypt_refresh_token(db.scalar(select(DriveConnection.refresh_token))) == rotated


def test_legacy_config_is_imported_on_bootstrap_only(client, sessions, monkeypatch):
    agent_id = create_agent(client)
    monkeypatch.setenv("WHATSAPP_AGENT_ID", agent_id)
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "123")
    for key in ("WHATSAPP_ACCESS_TOKEN", "META_APP_SECRET", "WHATSAPP_WEBHOOK_VERIFY_TOKEN"):
        monkeypatch.setenv(key, secrets.token_hex())
    assert client.get("/whatsapp/config").json()["configured"] is False
    assert count(sessions, WhatsAppConnection) == 0
    assert client.post(BOOT).status_code == 200
    assert client.post(BOOT).status_code == 200
    assert count(sessions, WhatsAppConnection) == 1
    new_value = secrets.token_hex()
    payload = {"agent_id": agent_id, "phone_number_id": "123", "access_token": new_value}
    assert client.put("/whatsapp/config", json=payload).status_code == 200
    assert new_value not in client.get("/whatsapp/config").text
    with sessions() as db:
        stored = db.scalar(select(WhatsAppConnection.encrypted_access_token))
        assert stored != new_value and decrypt_secret(stored) == new_value


def phone_config(agent, phone="123"):
    return {"agent_id": agent, "phone_number_id": phone, "access_token": secrets.token_hex(),
            "app_secret": secrets.token_hex(), "verify_token": secrets.token_hex()}


def test_exclusive_phone_ownership(client, client_factory, sessions, monkeypatch):
    from sqlalchemy.exc import IntegrityError

    other = client_factory()
    first, second = create_agent(client), create_agent(other)
    url = "/whatsapp/config"
    assert client.put(url, json=phone_config(first)).status_code == 200
    with sessions() as db:
        original = db.scalar(select(WhatsAppConnection.id))
    assert client.put(url, json=phone_config(first, " 123 ")).status_code == 200
    assert other.put(url, json=phone_config(second)).status_code == 409
    monkeypatch.setenv("WHATSAPP_AGENT_ID", second)
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "123")
    for key in ("WHATSAPP_ACCESS_TOKEN", "META_APP_SECRET", "WHATSAPP_WEBHOOK_VERIFY_TOKEN"):
        monkeypatch.setenv(key, secrets.token_hex())
    assert other.post(BOOT).status_code == 200
    assert not other.get(url).json()["configured"]
    assert other.put(url, json=phone_config(second, "456")).status_code == 200
    assert other.put(url, json=phone_config(second)).status_code == 409
    assert other.get(url).json()["phone_number_id"] == "456"
    with sessions() as db:
        assert db.get(WhatsAppConnection, original).phone_number_id == "123"
        row = db.scalar(select(WhatsAppConnection).where(WhatsAppConnection.id != original))
        row.phone_number_id = "123"
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    assert client.put(url, json=phone_config(first, "789")).status_code == 200
    with sessions() as db:
        assert db.get(WhatsAppConnection, original).phone_number_id == "789"
        assert count(sessions, WhatsAppConnection) == 2


def test_webhook_isolates_phone(client, client_factory, monkeypatch):
    other = client_factory()
    config = phone_config(create_agent(client))
    assert client.put("/whatsapp/config", json=config).status_code == 200
    second = phone_config(create_agent(other), "456")
    assert other.put("/whatsapp/config", json=second).status_code == 200
    for row in (config, second):
        response = client.get("/whatsapp/webhook", params={"hub.mode": "subscribe",
            "hub.verify_token": row["verify_token"], "hub.challenge": "challenge"})
        assert response.text == "challenge"
    dispatch = Mock()
    monkeypatch.setattr(api, "_reply_to_whatsapp_message", dispatch)

    def post(phones, key):
        changes = [{"value": {"metadata": {"phone_number_id": p},
                              "messages": [{"id": "wamid.synthetic", "type": "text", "from": "fixture", "text": {"body": "hello"}}]}}
                   for p in phones]
        raw = json.dumps({"entry": [{"changes": changes}]}).encode()
        sig = hmac.new(key.encode(), raw, "sha256").hexdigest()
        return client.post("/whatsapp/webhook", content=raw, headers={"X-Hub-Signature-256": "sha256=" + sig})

    secret = config["app_secret"]
    assert post(["123", "456"], secret).status_code == 400
    assert post(["123", None], secret).status_code == 400
    assert post(["456"], secret).status_code == 401
    assert post(["999"], secret).status_code == 200
    dispatch.assert_not_called()
    assert post(["123"], secret).status_code == 200
    assert post(["123"], secret).status_code == 200
    dispatch.assert_called_once()
    assert dispatch.call_args.kwargs["event_id"]


def test_terminal_routes_hide_values(client, caplog):
    caplog.set_level("INFO", logger="uvicorn.error.studio")
    marker = "private-fixture-marker"
    client.get("/whatsapp/webhook", params={"hub.verify_token": marker})
    client.get("/agents/" + marker + "/sources")
    client.post("/whatsapp/webhook", json={"entry": [], "ignored": marker})
    client.get("/" + marker)
    logs = [r.getMessage() for r in caplog.records if r.name == "uvicorn.error.studio"]
    assert len(logs) == 4
    assert "GET /whatsapp/webhook 503" in logs[0]
    assert "GET /agents/{agent_id}/sources" in logs[1]
    assert "POST /whatsapp/webhook 200" in logs[2]
    assert "GET <unmatched> 404" in logs[3]
    assert all(marker not in line for line in logs)
