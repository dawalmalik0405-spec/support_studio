"""WhatsApp routing through the shared supervisor after signed binding resolution."""
import hmac
from types import SimpleNamespace

from fastapi import HTTPException

from studio.agents.service import published_agents
from studio.runtime.coordinator import run


def settings(db, company, row=None):
    agents = [dict(id=a["id"], name=a["name"], tool_count=len(a["tool_versions"]))
              for a in published_agents(db, company) if a["tool_versions"]]
    return dict(routing_mode=row.routing_mode if row else "single",
                allowed_agents=row.allowed_agents if row else [], agents=agents)


def save(db, company, row, mode, allowed):
    if mode not in ("single", "supervisor"):
        raise HTTPException(422, "Choose one agent or the AI Supervisor.")
    if mode == "supervisor":
        active = {a["id"] for a in published_agents(db, company) if a["tool_versions"]}
        if not allowed or set(allowed) - active:
            raise HTTPException(422, "Select at least one currently published agent.")
        row.allowed_agents = sorted(set(allowed))
    else:
        row.allowed_agents = []
    row.routing_mode = mode


def sender_key(config, sender, secret):
    binding = f"{config.id}:{config.phone_number_id}:{sender}"
    return hmac.digest(secret.encode(), binding.encode(), "sha256").hex()


def run_supervisor(db, service, config, message, key):
    request = SimpleNamespace(message=message, conversation_id=None)
    return run(db, config.company_id, service.llm_manager, request,
               allowed_agents=set(config.allowed_agents), channel="whatsapp", sender_key=key,
               binding=(config.id, config.updated_at))
