"""WhatsApp routing through the shared supervisor after signed binding resolution."""
import hmac
from types import SimpleNamespace

from fastapi import HTTPException

from studio.agents.service import published_agents
from studio.runtime.coordinator import run


def grants(row):
    # Pre-knowledge entries are plain IDs and only authorize API reads.
    return {item: None for item in row.allowed_agents if isinstance(item, str)} | {
        item["id"]: item["revision"] for item in row.allowed_agents if isinstance(item, dict)
    }


def settings(db, company, row=None):
    saved = grants(row) if row else {}
    agents = []
    selected = []
    for agent in published_agents(db, company):
        tools, files = len(agent["tool_versions"]), len(agent["source_ids"])
        if not (tools or files):
            continue
        key = agent["id"]
        kind = "Hybrid" if tools and files else "Knowledge" if files else "API"
        agents.append(dict(id=key, name=agent["name"], kind=kind, revision=agent["revision"],
                           api_only=bool(files and tools and key in saved and saved[key] is None),
                           tool_count=tools, source_count=files))
        if key in saved and (saved[key] == agent["revision"] or (saved[key] is None and tools)):
            selected.append(key)
    return dict(routing_mode=row.routing_mode if row else "single", allowed_agents=selected, agents=agents)


def save(db, company, row, mode, allowed, document_revisions=None):
    if mode not in ("single", "supervisor"):
        raise HTTPException(422, "Choose one agent or the AI Supervisor.")
    if mode == "supervisor":
        active = {a["id"]: a for a in published_agents(db, company)
                  if a["tool_versions"] or a["source_ids"]}
        if not allowed or set(allowed) - active.keys():
            raise HTTPException(422, "Select at least one currently published agent.")
        expected = {key: active[key]["revision"] for key in allowed if active[key]["source_ids"]}
        if expected != (document_revisions or {}):
            raise HTTPException(409, "Agent documents changed. Reload WhatsApp and review the selection.")
        row.allowed_agents = [
            dict(id=key, revision=active[key]["revision"]) if active[key]["source_ids"] else key
            for key in sorted(set(allowed))
        ]
    else:
        expected = {key: active[key]["revision"] for key in allowed if active[key]["source_ids"]}
        if expected != (document_revisions or {}):
            raise HTTPException(409, "Agent documents changed. Reload WhatsApp and review the selection.")
        row.allowed_agents = []
    row.routing_mode = mode


def sender_key(config, sender, secret):
    binding = f"{config.id}:{config.phone_number_id}:{sender}"
    return hmac.digest(secret.encode(), binding.encode(), "sha256").hex()


def run_supervisor(db, service, config, message, key):
    request = SimpleNamespace(message=message, conversation_id=None)
    return run(db, config.company_id, service.llm_manager, request,
               allowed_agents=grants(config), rag=service, channel="whatsapp", sender_key=key,
               binding=(config.id, config.updated_at))
