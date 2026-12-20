"""A01 and S01. No real models, provider credentials or outbound requests."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
from sqlalchemy import select

import app as api
from data_connection.db_models import Agent, AgentDriveSource, WhatsAppConnection
from rag.retriever import Retriever
from studio.agents.service import published_agents
from studio.models import AgentRevision
from studio.tools import transport


ROOT = "/agent-studio"
DRAFT = dict(name="Helper", revision=0, responsibilities="Find information", instructions="Ask for details.")


@pytest.mark.parametrize("base", ["https://library.invalid", "http://127.0.0.1:8001"])
def test_agent_lifecycle(client, client_factory, sessions, monkeypatch, base):
    other = client_factory()
    for c in (client, other):
        assert c.post("/workspace/bootstrap").status_code == 200
    for name in ("library.json", "rooms.yaml"):
        result = client.post("/api-hub/imports", content=(Path("examples") / name).read_bytes(),
                             headers={"Content-Type": "application/" + name.split(".")[1]})
        assert result.status_code == 200
    studio = client.get(ROOT).json()
    assert not studio["agents"] and len(studio["suggestions"]) == 2
    assert len({s["name"] for s in studio["suggestions"]}) == 2
    assert len(studio["tools"]) == 3
    suggestion = next(s for s in studio["suggestions"] if "Library" in s["name"])
    suggestion.pop("api_revision")
    draft = dict(suggestion, revision=0, name="Desk")
    assert other.post(ROOT, json=draft).status_code == 422
    assert other.get(ROOT).json()["agents"] == []
    assert client.post(ROOT, json=dict(draft, status="published")).status_code == 422
    result = client.post(ROOT, json=draft)
    assert result.status_code == 201
    row = result.json()
    route = ROOT + "/" + row["id"]
    with sessions() as db:
        owner = db.get(Agent, UUID(row["id"])).company_id

    def active():
        with sessions() as db:
            return published_agents(db, owner)

    def status(revision, action="publish"):
        return client.post(route + "/status", json={"revision": revision, "action": action})

    assert row["status"] == "draft" and not active()
    assert other.put(route, json=dict(draft, revision=1)).status_code == 404
    assert other.post(route + "/status", json={"revision": 1, "action": "publish"}).status_code == 404
    assert status(1).status_code == 409
    tool = next(t for t in studio["tools"] if t["name"] == "getBook")
    monkeypatch.setattr(transport, "resolve", AsyncMock(return_value="8.8.8.8"))
    result = client.put("/tools/catalog/" + tool["connection_id"] + "/connection",
                        json={"base": base, "revisions": {
                            t["id"]: t["revision"] for t in studio["tools"]
                            if t["connection_id"] == tool["connection_id"]},
                              "credentials": {"reader": "synthetic"}})
    assert result.status_code == 200
    tool_route = "/tools/" + tool["id"]
    def block_reason():
        return next(t["blocked"] for t in client.get(ROOT).json()["tools"] if t["id"] == tool["id"])

    assert block_reason() == "Off in API Hub"
    assert client.patch(tool_route, json={"enabled": True, "revision": 2}).status_code == 200
    assert not block_reason()
    assert status(1).status_code == 409
    draft.update(revision=1, tool_versions={tool["id"]: 3}, tone="precise")
    assert client.put(route, json=draft).json()["revision"] == 2
    assert client.put(route, json=draft).status_code == 409
    assert status(2).json()["status"] == "published"
    assert active()[0]["tool_versions"] == draft["tool_versions"]
    assert client.patch("/agents/" + row["id"], json={"name": "Bypass"}).status_code == 409
    assert status(3, "pause").json()["status"] == "paused" and not active()
    assert status(4).json()["revision"] == 5
    assert client.patch(tool_route, json={"enabled": False, "revision": 3}).status_code == 200
    assert active()[0]["tool_versions"] == {}
    assert client.patch(tool_route, json={"enabled": True, "revision": 4}).status_code == 200
    assert active()[0]["tool_versions"] == {}
    assert client.put(route, json=dict(draft, revision=5, tool_versions={})).json()["status"] == "draft"
    assert not active()
    assert status(6).status_code == 200 and active()[0]["tool_versions"] == {}
    assert client.post(ROOT, json=DRAFT).status_code == 201
    agents = client.get(ROOT).json()["agents"]
    assert agents[1]["name"] == "Helper" and agents[0]["tone"] == "precise"
    with sessions() as db:
        assert db.get(AgentRevision, (UUID(row["id"]), 3)).snapshot["tool_versions"] == draft["tool_versions"]
    assert other.get(ROOT).json()["tools"] == []


def test_source_scope_and_channel(client, client_factory, sessions, service, monkeypatch):
    other = client_factory()
    for c in (client, other):
        c.post("/workspace/bootstrap")
    first, second, foreign = [UUID(c.post(ROOT, json=DRAFT).json()["id"]) for c in (client, client, other)]
    route = ROOT + "/" + str(first)
    with sessions() as db:
        docs = [AgentDriveSource(agent_id=a, name="Notes", item_type="file", drive_item_id=str(i),
                mime_type="text/plain", sync_status="indexed") for i, a in enumerate((first, second, foreign))]
        db.add_all(docs)
        connection = WhatsAppConnection(company_id=db.get(Agent, first).company_id, agent_id=first,
            phone_number_id="synthetic", encrypted_access_token="fixture", encrypted_app_secret="fixture",
            encrypted_verify_token="fixture")
        db.add(connection)
        db.commit()
    assert len(client.get(ROOT).json()["sources"]) == 2
    for source in docs[1:]:
        assert client.put(route, json=dict(DRAFT, revision=1, source_ids=[str(source.id)])).status_code == 422
    assert client.put(route, json=dict(DRAFT, revision=1, source_ids=[str(docs[0].id)])).status_code == 200
    service.ask_agent.return_value = {"answer": [], "sources": []}
    send = Mock()
    monkeypatch.setattr(api, "_send_whatsapp_text", send)

    def reply():
        api._reply_to_whatsapp_message(str(connection.id), "fixture", "question")

    reply()
    service.ask_agent.assert_not_called()
    assert client.post(route + "/status", json={"revision": 2, "action": "publish"}).status_code == 200
    reply()
    assert service.ask_agent.call_args.kwargs["document_ids"] == [f"{first}:gdrive:0"]
    with sessions() as db:
        db.get(AgentDriveSource, docs[0].id).sync_status = "unavailable"
        db.commit()
    reply()
    assert service.ask_agent.call_args.kwargs["document_ids"] == []
    assert client.post(route + "/status", json={"revision": 3, "action": "pause"}).status_code == 200
    reply()
    assert service.ask_agent.call_count == 2
    send.assert_not_called()


def test_both_retrieval_paths_filter_documents():
    docs = [SimpleNamespace(page_content="example " + doc, metadata={"agent_id": agent, "document_id": doc})
            for agent, doc in (("a", "yes"), ("a", "no"), ("b", "yes"))]
    vector = Mock()
    vector.similarity_search_by_vector.return_value = docs
    retriever = Retriever(vector, Mock(), docs, agent_id="a", document_ids=["yes"])
    assert retriever.documents == retriever.retrieve("example") == docs[:1]
    assert vector.similarity_search_by_vector.call_args.kwargs["filter"]["$and"][1] == {"document_id": {"$in": ["yes"]}}
    assert Retriever(vector, Mock(), docs, agent_id="a", document_ids=[]).retrieve("example") == []
    vector.similarity_search_by_vector.assert_called_once()


def test_legacy_draft(client):
    client.post("/workspace/bootstrap")
    result = client.post("/agents", json={"name": "Existing"})
    agent_id = result.json()["agent"]["id"]
    assert client.patch("/agents/" + agent_id, json={"name": None}).status_code == 422
    assert client.post(ROOT + "/" + agent_id + "/status", json={"revision": 1, "action": "publish"}).status_code == 422
    assert client.put(ROOT + "/" + agent_id, json=dict(DRAFT, revision=1)).status_code == 200


def test_existing_channel_until_first_studio_save(client, sessions, service, monkeypatch):
    from data_connection.db_models import Company
    client.post("/workspace/bootstrap")
    with sessions() as db:
        agent = Agent(company_id=db.scalar(select(Company.id)), name="Original")
        db.add(agent)
        db.flush()
        link = WhatsAppConnection(company_id=agent.company_id, agent_id=agent.id, phone_number_id="123",
            encrypted_access_token="fixture", encrypted_app_secret="fixture", encrypted_verify_token="fixture")
        db.add(link)
        db.commit()
        assert not published_agents(db, agent.company_id)
    service.ask_agent.return_value = {"answer": [], "sources": []}
    monkeypatch.setattr(api, "_send_whatsapp_text", Mock())
    api._reply_to_whatsapp_message(str(link.id), "fixture", "question")
    assert service.ask_agent.call_count == 1
    assert client.put(ROOT + "/" + str(agent.id), json=DRAFT).status_code == 200
    api._reply_to_whatsapp_message(str(link.id), "fixture", "question")
    assert service.ask_agent.call_count == 1


def test_tag_grouping(client):
    client.post("/workspace/bootstrap")
    op = {"tags": ["Reporting"], "responses": {"200": {"description": "ok"}}}
    spec = {"openapi": "3.0.3", "info": {"title": "Test", "version": "1"},
            "paths": {"/a": {"get": op}, "/b": {"get": op}}}
    assert client.post("/api-hub/imports", json=spec).status_code == 200
    drafts = client.get(ROOT).json()["suggestions"]
    assert len(drafts) == 1 and "Reporting" in drafts[0]["name"] and len(drafts[0]["tool_versions"]) == 2
