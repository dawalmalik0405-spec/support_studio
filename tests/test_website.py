"""Website visitors use an isolated deployment, never the operator session."""
import re

from test_runtime import pair, plan, applications, policy_agent
from studio.channels import web

SITE = "https://example.invalid"
FRAME = {"referer": SITE + "/"}
API = {"origin": "http://localhost"}


def setup(client, site=SITE):
    available = client.get("/website").json()["available"]
    assert len(available) == 2
    data = dict(title="Book desk", welcome="Welcome <b>reader</b>", position="left", accent="#185632",
                mode="supervisor", agents={a["id"]: a["revision"] for a in available},
                origins=[site], revision=0, enabled=True)
    response = client.put("/website", json=data)
    assert response.status_code == 200
    return "/widget/" + response.json()["id"], response.json()["settings"]


def open_frame(client, path):
    frame = client.get(path + "/frame", headers=FRAME)
    assert frame.status_code == 200 and "set-cookie" not in frame.headers
    assert "frame-ancestors " + SITE in frame.headers["content-security-policy"]
    return re.search('data-ticket="([^"]+)"', frame.text)[1]


def test_embed(client, client_factory, pair, monkeypatch):
    a, b, link = pair
    assert client.post("/runtime/handoffs", json=link).status_code == 201
    path, data = setup(client)
    ticket = open_frame(client, path)
    chat = path + "/chat"
    visitor = client_factory()

    def post(message=None, token=ticket):
        return visitor.post(chat, json=dict(ticket=token, message=message), headers=API)

    assert post().json()["history"] == []
    plan(monkeypatch, **{"query.title": "Dune"})
    assert post("Is Dune available?").json() == {"answer": "available: True"}
    assert len(a.hits) == len(b.hits) == 1
    assert post().json()["history"] == [dict(question="Is Dune available?", answer="available: True")]
    assert post(token=open_frame(client, path)).json()["history"] == []
    visitor.post("/workspace/bootstrap")
    assert visitor.get("/website").json()["id"] is None
    assert visitor.put("/website", json=dict(data, revision=0)).status_code == 409
    assert client.put("/website", json=dict(data, title="New title", accent="#123456")).status_code == 200
    assert post().json()["theme"]["title"] == "New title"
    assert post().json()["theme"]["accent"] == "#123456"
    assert client.put("/website", json=dict(data, enabled=False)).status_code == 409
    assert client.put("/website", json=dict(data, revision=2, enabled=False)).status_code == 200
    assert post("Is Dune available?").status_code == 404
    assert client.get(path + "/frame", headers=FRAME).status_code == 404
    assert len(a.hits) == len(b.hits) == 1


def test_widget_denials(client, pair, monkeypatch):
    path, data = setup(client)
    for site in ("https://example.invalid.attacker.invalid", "http://example.invalid", "", "https://example.invalid:8443"):
        assert client.get(path + "/frame", headers={"referer": site}).status_code == 403
    for site in ("*", "http://example.invalid", "https://example.invalid/path", "https://*.example.invalid"):
        assert client.put("/website", json=dict(data, origins=[site])).status_code == 422
    assert client.get("/website", headers={"host": "public.invalid"}).status_code == 403
    ticket = open_frame(client, path)
    chat = path + "/chat"
    assert client.post(chat, json=dict(ticket=ticket), headers={"origin": SITE}).status_code == 403
    for name in ("company_id", "conversation_id", "agent_id", "approve", "tool_id"):
        assert client.post(chat, json={"ticket": ticket, name: "forged"}, headers=API).status_code == 422
    assert client.post(chat, json={"ticket": "bad"}, headers=API).status_code == 403
    with monkeypatch.context() as patch:
        patch.setattr(web, "time", lambda: 10**12)
        assert client.post(chat, json=dict(ticket=ticket), headers=API).status_code == 403
    monkeypatch.setattr(web, "recent", web.deque())
    plan(monkeypatch, number=0)
    for _ in range(10):
        assert client.post(chat, json=dict(ticket=ticket, message="delete"), headers=API).status_code == 200
    assert client.post(chat, json=dict(ticket=ticket, message="hello"), headers=API).status_code == 429
    assert not pair[0].hits and not pair[1].hits


def test_single_and_pause(client, pair, monkeypatch):
    path, data = setup(client)
    key = next(iter(data["agents"]))
    assert client.put("/website", json=dict(data, mode="single", agents={key: 2})).status_code == 200
    ticket = open_frame(client, path)
    proposal = plan(monkeypatch, number=0)
    def ask():
        return client.post(path + "/chat", json=dict(ticket=ticket, message="hello"), headers=API)
    assert ask().status_code == 200
    assert len(proposal.await_args.args[3]["routes"]) == 1
    assert client.post("/agent-studio/" + key + "/status", json=dict(action="pause", revision=2)).status_code == 200
    assert "No matching lookup" in ask().json()["answer"]
    assert proposal.await_count == 1
    assert not pair[0].hits and not pair[1].hits

def test_website_knowledge(client, pair, policy_agent, service, monkeypatch):
    client.post("/workspace/bootstrap")
    data = dict(title="Help", welcome="Hello", accent="#112233", position="right",
                origins=[SITE], mode="single", agents={policy_agent: 3}, enabled=True, revision=0)
    result = client.put("/website", json=data)
    assert result.status_code == 200
    path = "/widget/" + result.json()["id"]
    ticket = open_frame(client, path)
    plan(monkeypatch, number=1)
    result = client.post(path + "/chat", headers=API, json=dict(ticket=ticket, message="Return policy?"))
    assert result.json() == {"answer": "Within 14 days."}
    assert service.ask_agent.call_args.kwargs["document_ids"] == [policy_agent + ":gdrive:policy"]
    assert not pair[0].hits and not pair[1].hits
