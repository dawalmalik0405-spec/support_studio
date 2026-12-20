import hmac
import json
from sqlalchemy import select
import app as backend
from studio.models import WhatsAppEvent, Run
from test_runtime import pair, applications, plan
from test_workspace import phone_config

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from studio.channels import whatsapp


def test_supervisor_requires_published_workspace_agent(monkeypatch):
    monkeypatch.setattr(whatsapp, "published_agents", lambda db, company: [])
    row = SimpleNamespace(routing_mode="single", allowed_agents=[])
    with pytest.raises(HTTPException) as error:
        whatsapp.save(None, "workspace-a", row, "supervisor", ["agent-a"])
    assert error.value.status_code == 422
    assert row.routing_mode == "single"


def test_signed_supervisor(client, client_factory, pair, sessions, monkeypatch, caplog):
    caplog.set_level("INFO", logger="uvicorn.error.studio")
    first, second, link = pair
    assert client.post("/runtime/handoffs", json=link).status_code == 201
    path = "/whatsapp/config"
    agents = client.get(path).json()["agents"]
    assert len(agents) == 2
    ids = [a["id"] for a in agents]
    config = dict(phone_config(""), routing_mode="supervisor", allowed_agents=ids)
    assert client.put(path, json=config).status_code == 200
    send = Mock(return_value=True)
    monkeypatch.setattr(backend, "_send_whatsapp_text", send)

    def deliver(mid, sender="100"):
        value = dict(metadata=dict(phone_number_id="123"), messages=[
            {"id": mid, "from": sender, "type": "text", "text": {"body": "Is Dune available?"}}])
        raw = json.dumps(dict(entry=[dict(changes=[dict(value=value)])])).encode()
        signature = hmac.digest(config["app_secret"].encode(), raw, "sha256").hex()
        assert client.post("/whatsapp/webhook", content=raw,
                           headers={"X-Hub-Signature-256": "sha256=" + signature}).status_code == 200

    plan(monkeypatch, **{"query.title": "Dune"})
    deliver("first")
    deliver("first")
    assert send.call_count == 1 and send.call_args.args[1] == "available: True"
    assert len(first.hits) == len(second.hits) == 1
    logs = [r.getMessage() for r in caplog.records if r.name == "uvicorn.error.studio"]
    for marker in ("POST /whatsapp/webhook 200", "Signature verified", "duplicates=1",
                   "[Supervisor] API agent=", "[Tool] GET", "Reply accepted by Meta"):
        assert any(marker in line for line in logs)
    assert all("Dune" not in line and config["app_secret"] not in line for line in logs)
    with sessions() as db:
        event = db.scalar(select(WhatsAppEvent))
        assert event.state == "accepted" and event.encrypted_request is None
        assert len(db.get(Run, event.run_id).steps) == 2
    assert client.put(path, json=dict(config, allowed_agents=ids[:1])).status_code == 200
    proposal = plan(monkeypatch)
    send.return_value = False
    deliver("second")
    assert len(proposal.await_args.args[3]["routes"]) == 1
    assert len(first.hits) == len(second.hits) == 1
    backend._resume_whatsapp()
    deliver("second")
    assert send.call_count == 2
    with sessions() as db:
        assert db.scalar(select(WhatsAppEvent.state).where(
            WhatsAppEvent.provider_message_id == "second")) == "send_unknown"
        assert len(set(db.scalars(select(Run.conversation_id)))) == 1

    from concurrent.futures import ThreadPoolExecutor
    with monkeypatch.context() as patch:
        patch.setattr(backend, "_reply_to_whatsapp_message", Mock())
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _: deliver("third", "200"), range(2)))
    with sessions() as db:
        queued = db.scalar(select(WhatsAppEvent).where(WhatsAppEvent.state == "queued"))
        assert queued and "Dune" not in queued.encrypted_request
    for _ in range(2):
        with client_factory() as restarted:
            assert restarted.get("/ready").status_code == 200
    assert send.call_count == 3
    with sessions() as db:
        assert len(set(db.scalars(select(Run.conversation_id)))) == 2


def test_document_and_hybrid_switches(client, pair, sessions, service, monkeypatch):
    from uuid import UUID
    from data_connection.db_models import AgentDriveSource
    from test_agents import DRAFT

    path = "/whatsapp/config"
    studio = "/agent-studio"
    tools = client.get(studio).json()["agents"][0]["tool_versions"]
    ids = []
    for name, versions in [("Policies", {}), ("Help desk", tools)]:
        draft = dict(DRAFT, name=name, tool_versions=versions)
        key = client.post(studio, json=draft).json()["id"]
        ids.append(key)
        with sessions() as db:
            doc = AgentDriveSource(agent_id=UUID(key), name="requirements.txt", item_type="file", drive_item_id="notes",
                                   mime_type="text/plain", sync_status="indexed")
            db.add(doc)
            db.commit()
        route = studio + "/" + key
        assert client.put(route, json=dict(draft, revision=1, source_ids=[str(doc.id)])).status_code == 200
        assert client.post(route + "/status", json=dict(action="publish", revision=2)).status_code == 200
    agents = client.get(path).json()["agents"]
    assert {a["kind"] for a in agents} == {"API", "Hybrid", "Knowledge"}
    send = Mock(return_value=True)
    monkeypatch.setattr(backend, "_send_whatsapp_text", send)
    config = dict(phone_config(""), routing_mode="supervisor")

    def deliver(value):
        raw = json.dumps(dict(entry=[dict(changes=[dict(value=value)])])).encode()
        signature = hmac.digest(config["app_secret"].encode(), raw, "sha256").hex()
        assert client.post("/whatsapp/webhook", content=raw,
                           headers={"X-Hub-Signature-256": "sha256=" + signature}).status_code == 200

    for index, key in enumerate(ids):
        config.update(allowed_agents=[key], document_revisions={key: 2})
        assert client.put(path, json=config).status_code == 409
        config["document_revisions"][key] = 3
        assert client.put(path, json=config).status_code == 200
        assert client.get(path).json()["allowed_agents"] == [key]
        document = key + ":gdrive:notes"
        service.ask_agent.return_value = dict(answer=["Fixture answer"], sources=[dict(document_id=document)])
        proposal = plan(monkeypatch, number=index + 1)
        value = dict(metadata=dict(phone_number_id="123"), messages=[
            {"id": key, "from": "100", "type": "text", "text": {"body": "What is the policy?"}}])
        deliver(value)
        options = proposal.await_args.args[3]["routes"]
        assert len(options) == index + 1
        selected = next(a["name"] for a in agents if a["id"] == key)
        assert {o["agent"] for o in options} == {selected}
        assert service.ask_agent.call_args.kwargs["document_ids"] == [document]
        assert send.call_count == index + 1 and send.call_args.args[1] == "Fixture answer"
    assert not pair[0].hits and not pair[1].hits

    # A result from another agent cannot become a WhatsApp answer.
    service.ask_agent.return_value = dict(answer=["Wrong agent"], sources=[dict(document_id=ids[0] + ":gdrive:notes")])
    value["messages"][0]["id"] = "foreign-result"
    deliver(value)
    assert send.call_count == 3 and "Wrong agent" not in send.call_args.args[1]

    # An old API-only grant cannot silently gain access to a newly assigned source.
    from data_connection.db_models import WhatsAppConnection
    with sessions() as db:
        db.scalar(select(WhatsAppConnection)).allowed_agents = [key]
        db.commit()
    assert next(a for a in client.get(path).json()["agents"] if a["id"] == key)["api_only"]
    proposal = plan(monkeypatch, number=0)
    value["messages"][0]["id"] = "existing-grant"
    deliver(value)
    assert len(proposal.await_args.args[3]["routes"]) == 1
    assert service.ask_agent.call_count == 3

    # A filename typo must never send this document question to a web API.
    question = "What package are listed in my requirement.txt files"
    def ask_file(mid, text=question):
        value["messages"][0].update(id=mid, text={"body": text})
        deliver(value)
        return send.call_args.args[1]

    proposal = plan(monkeypatch, number=1)
    assert "filename" in ask_file("ungranted-file")
    assert service.ask_agent.call_count == 3
    assert client.put(path, json=config).status_code == 200
    service.ask_agent.return_value = dict(answer=["Fixture packages"], sources=[dict(document_id=document)])
    assert ask_file("singular") == "Fixture packages"
    assert service.ask_agent.call_args.kwargs["document_ids"] == [document]
    assert "filename" in ask_file("unknown", "What is in my private.txt?")
    config.update(allowed_agents=ids, document_revisions={k: 3 for k in ids})
    assert client.put(path, json=config).status_code == 200
    assert "Multiple" in ask_file("ambiguous")
    assert service.ask_agent.call_count == 4
    proposal.assert_not_awaited()
    assert not pair[0].hits and not pair[1].hits
