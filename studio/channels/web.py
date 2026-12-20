"""Private website configuration and anonymous, deployment-bound chat."""
import hashlib
import html
import json
import re
import secrets
from collections import deque
from pathlib import Path
from threading import BoundedSemaphore, Lock
from time import monotonic, time
from types import SimpleNamespace
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from data_connection.secret_encryption import decrypt_secret, encrypt_secret
from studio.agents.service import published_agents
from studio.api_hub.routes import storage, workspace
from studio.models import Conversation, Run, WebsiteDeployment
from studio.runtime import coordinator
from studio.tools.routes import body

router = APIRouter()
assets = Path(__file__).parent / "widget"
private_headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
slots = BoundedSemaphore(3)
recent = deque()
quota_lock = Lock()


def origin(value):
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    if (not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host)
            or ".." in host or parsed.username is not None or parsed.password is not None
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment
            or parsed.scheme not in ("http", "https")
            or (parsed.scheme == "http" and host not in ("localhost", "127.0.0.1"))):
        raise ValueError
    port = parsed.port
    suffix = "" if port in (None, 443 if parsed.scheme == "https" else 80) else f":{port}"
    return f"{parsed.scheme}://{host}{suffix}"


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    revision: int = Field(ge=0)
    enabled: bool
    title: str = Field(min_length=1, max_length=60)
    welcome: str = Field(min_length=1, max_length=300)
    accent: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    position: Literal["left", "right"]
    logo: str = Field(default="", max_length=500)
    origins: list[str] = Field(max_length=12)
    mode: Literal["single", "supervisor"]
    agents: dict[str, int] = Field(max_length=32)

    @field_validator("origins")
    @classmethod
    def validate_origins(cls, values):
        return sorted({origin(value) for value in values})

    @field_validator("logo")
    @classmethod
    def validate_logo(cls, value):
        if value:
            parsed = urlsplit(value)
            if parsed.scheme != "https" or parsed.query or parsed.fragment:
                raise ValueError
            origin(f"https://{parsed.netloc}")
        return value


def choices(db, company):
    return [dict(id=a["id"], name=a["name"], revision=a["revision"],
                 documents=len(a["source_ids"]), tools=len(a["tool_versions"]))
            for a in published_agents(db, company) if a["source_ids"] or a["tool_versions"]]


def view(row, available):
    return dict(id=row.id if row else None, available=available,
                settings=dict(**row.settings, enabled=row.enabled, revision=row.revision) if row else None)


@router.get("/website")
def read(company: UUID = Depends(workspace), db: Session = Depends(storage)):
    row = db.scalar(select(WebsiteDeployment).where(WebsiteDeployment.company_id == company))
    return view(row, choices(db, company))


@router.put("/website")
def save(data: Settings = Depends(body(Settings, "Website")), company: UUID = Depends(workspace),
         db: Session = Depends(storage)):
    row = db.scalar(select(WebsiteDeployment).where(WebsiteDeployment.company_id == company).with_for_update())
    if data.revision != (row.revision if row else 0):
        raise HTTPException(409, "Settings changed. Reload before saving.")
    available = choices(db, company)
    revisions = {a["id"]: a["revision"] for a in available}
    if data.enabled and (not data.origins or not data.agents or
                         (data.mode == "single" and len(data.agents) != 1)):
        raise HTTPException(422, "Choose a website and the agents visitors can use.")
    if any(revisions.get(key) != rev for key, rev in data.agents.items()):
        raise HTTPException(409, "Review changed or unpublished agents before saving.")
    if not row:
        row = WebsiteDeployment(company_id=company)
        db.add(row)
    row.settings = data.model_dump(exclude={"enabled", "revision"})
    row.enabled = data.enabled
    row.revision = data.revision + 1
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Reload website settings.") from None
    return view(row, available)


@router.get("/widget/{asset}", include_in_schema=False)
def static_file(asset: str):
    if asset not in {"widget.js", "chat.js", "chat.css"}:
        raise HTTPException(404)
    return FileResponse(assets / asset, headers={"X-Content-Type-Options": "nosniff",
                        "Access-Control-Allow-Origin": "*", "Cache-Control": "no-cache"})


def deployment(db, key):
    row = db.scalar(select(WebsiteDeployment).where(WebsiteDeployment.id == key,
                                                     WebsiteDeployment.enabled.is_(True)))
    if not row:
        raise HTTPException(404, "Chat unavailable.")
    return row


@router.get("/widget/{key}/frame", include_in_schema=False)
def frame(key: UUID, request: Request, db: Session = Depends(storage)):
    row = deployment(db, key)
    try:
        ref = urlsplit(request.headers.get("referer", ""))
        site = origin(f"{ref.scheme}://{ref.netloc}")
    except ValueError:
        raise HTTPException(403) from None
    if site not in row.settings["origins"]:
        raise HTTPException(403)
    ticket = encrypt_secret(json.dumps(dict(widget=str(key), site=site, expires=int(time()) + 86400,
                                            nonce=secrets.token_hex(24))))
    headers = {**private_headers, "Content-Security-Policy":
               f"default-src 'none'; frame-ancestors {site}; script-src 'self'; style-src 'self' 'unsafe-inline'; "
               "img-src https:; connect-src 'self'; base-uri 'none'; form-action 'none'"}
    markup = (assets / "chat.html").read_text(encoding="utf-8")
    return HTMLResponse(markup.replace("{{site}}", html.escape(site)).replace("{{ticket}}", ticket), headers=headers)


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    ticket: str = Field(max_length=2048, min_length=1, repr=False)
    message: str | None = Field(None, min_length=1, max_length=1600)


def visitor(request, row, ticket):
    # The iframe sends same-origin requests. Its encrypted ticket binds the approved parent.
    try:
        api = origin(request.headers.get("origin", ""))
        if urlsplit(api).netloc != request.headers.get("host", "").lower():
            raise ValueError
        data = json.loads(decrypt_secret(ticket))
        if (data["widget"] != str(row.id) or data["site"] not in row.settings["origins"]
                or data["expires"] <= time()):
            raise ValueError
    except (InvalidToken, ValueError, KeyError, TypeError):
        raise HTTPException(403, "Session expired.") from None
    return hashlib.sha256(ticket.encode()).hexdigest()


def limit(key, visitor_key):
    with quota_lock:
        now = monotonic()
        while recent and recent[0][0] <= now - 60:
            recent.popleft()
        if (len(recent) >= 300 or sum(item[1] == key for item in recent) >= 60
                or sum(item[2] == visitor_key for item in recent) >= 10):
            raise HTTPException(429, "Please wait before sending another message.")
        recent.append((now, key, visitor_key))


def history(db, company, sender):
    runs = db.scalars(select(Run).join(Conversation).where(
        Run.company_id == company, Conversation.company_id == company, Conversation.channel == "website",
        Conversation.channel_key == sender, Run.encrypted_turn.is_not(None)
    ).order_by(Run.started.desc()).limit(10)).all()
    turns = []
    for run in reversed(runs):
        data = json.loads(decrypt_secret(run.encrypted_turn))
        turns.append(dict(question=data["question"], answer=data["answer"]))
    return turns


@router.post("/widget/{key}/chat", include_in_schema=False)
def chat(key: UUID, request: Request, response: Response, turn: Turn = Depends(body(Turn, "Chat")),
         db: Session = Depends(storage)):
    response.headers.update(private_headers)
    row = deployment(db, key)
    sender = visitor(request, row, turn.ticket)
    settings = row.settings
    if turn.message is None:
        theme = {k: settings[k] for k in ("title", "welcome", "accent", "position", "logo")}
        return dict(theme=theme, history=history(db, row.company_id, sender))
    limit(key, sender)
    service = getattr(request.app.state, "rag_service", None)
    if not service or not service.is_ready() or not slots.acquire(blocking=False):
        raise HTTPException(503, "Chat unavailable.")
    try:
        binding = coordinator.WebsiteBinding(row.id, row.revision)
        result = coordinator.run(db, row.company_id, service.llm_manager,
            SimpleNamespace(message=turn.message, conversation_id=None), channel="website",
            allowed_agents=settings["agents"], sender_key=sender, binding=binding, rag=service)
        coordinator.check_binding(db, row.company_id, binding)
        return dict(answer=result["answer"])
    except coordinator.Stop:
        raise HTTPException(409, "Chat settings changed.") from None
    finally:
        slots.release()


class WidgetCookies:
    """Never load or refresh dashboard sessions for public widget requests."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/widget/"):
            scope["headers"] = [(k, v) for k, v in scope["headers"] if k.lower() != b"cookie"]
        await self.app(scope, receive, send)
