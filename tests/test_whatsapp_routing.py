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


def test_signed_supervisor(client, client_factory, pair, sessions, monkeypatch):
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
