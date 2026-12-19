"""Private dashboard operations for agent composition."""
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from studio.api_hub.routes import storage, workspace
from studio.tools.routes import body
from . import service

router = APIRouter(prefix="/agent-studio")
Version = Annotated[int, Field(strict=True, ge=1)]


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    revision: int = Field(strict=True, ge=0)
    name: str = Field(min_length=1, max_length=255)
    description: str = Field("", max_length=1500)
    instructions: str = Field("", max_length=6000)
    responsibilities: str = Field("", max_length=1500)
    tone: str = Field("helpful", min_length=1, max_length=80)
    tool_versions: dict[UUID, Version] = Field(default_factory=dict, max_length=100)
    source_ids: list[UUID] = Field(default_factory=list, max_length=100)


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: Version
    action: Literal["publish", "pause"]


@router.get("")
def catalog(company: UUID = Depends(workspace), db: Session = Depends(storage)):
    return service.catalog(db, company)


@router.post("", status_code=201)
def create(draft: Draft = Depends(body(Draft)), company: UUID = Depends(workspace), db: Session = Depends(storage)):
    return service.save(db, company, draft)


@router.put("/{agent_id}")
def edit(agent_id: UUID, draft: Draft = Depends(body(Draft)), company: UUID = Depends(workspace),
         db: Session = Depends(storage)):
    return service.save(db, company, draft, agent_id)


@router.post("/{agent_id}/status")
def status(agent_id: UUID, action: Action = Depends(body(Action)), company: UUID = Depends(workspace),
           db: Session = Depends(storage)):
    return service.transition(db, company, agent_id, action)
