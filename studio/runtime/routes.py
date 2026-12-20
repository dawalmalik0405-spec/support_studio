"""Private dashboard only. The deployment context is fixed on the server."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from studio.api_hub.routes import storage, workspace
from studio.models import Handoff
from studio.tools.routes import body
from . import coordinator
from .catalog import catalog, capabilities, allowed_link

router = APIRouter(prefix="/runtime")


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=1600)
    conversation_id: UUID | None = None
    agent_id: UUID | None = None


class Mapping(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    producer: str = Field(max_length=110)
    consumer: str = Field(max_length=110)
    field: str = Field(max_length=80)
    argument: str = Field(max_length=90)


@router.get("/options")
def options(company: UUID = Depends(workspace), db: Session = Depends(storage)):
    return catalog(db, company)[1]


@router.post("/handoffs", status_code=201)
def create(mapping: Mapping = Depends(body(Mapping)), company: UUID = Depends(workspace),
           db: Session = Depends(storage)):
    pool = capabilities(db, company)
    if not allowed_link(pool, mapping):
        raise HTTPException(422, "Choose distinct published operations with compatible fields.")
    row = Handoff(company_id=company, **mapping.model_dump())
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "This handoff already exists.") from None
    identity = row.id
    db.commit()
    return {"id": identity}


@router.delete("/handoffs/{link_id}")
def remove(link_id: UUID, company: UUID = Depends(workspace), db: Session = Depends(storage)):
    row = db.scalar(select(Handoff).where(Handoff.id == link_id, Handoff.company_id == company).with_for_update())
    if not row:
        raise HTTPException(404, "Handoff not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True}


@router.post("/chat")
def chat(request: Request, message: Message = Depends(body(Message)), company: UUID = Depends(workspace),
         db: Session = Depends(storage)):
    service = getattr(request.app.state, "rag_service", None)
    if not service or not service.is_ready():
        raise HTTPException(503, "Local model service unavailable.")
    return coordinator.run(db, company, service.llm_manager, message, rag=service,
                           selected_agent=message.agent_id)
