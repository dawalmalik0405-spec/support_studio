"""Workspace-owned catalog revisions."""
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from data_connection.db import Base


class AgentRevision(Base):
    __tablename__ = "agent_revisions"
    __table_args__ = (
        ForeignKeyConstraint(["company_id", "agent_id"], ["agents.company_id", "agents.id"], ondelete="CASCADE"),
    )

    agent_id: Mapped[UUID] = mapped_column(primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[UUID]
    snapshot: Mapped[dict] = mapped_column(JSON)


class ApiConnection(Base):
    __tablename__ = "api_connections"
    __table_args__ = (
        UniqueConstraint("company_id", "title", "revision"),
        UniqueConstraint("company_id", "fingerprint"),
        Index("uq_api_owner", "company_id", "id", unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"))
    title: Mapped[str] = mapped_column(String(256))
    revision: Mapped[int]
    fingerprint: Mapped[str] = mapped_column(String(64))
    definition: Mapped[dict] = mapped_column(JSON)


class Tool(Base):
    __tablename__ = "tools"
    __table_args__ = (
        ForeignKeyConstraint(["company_id", "connection_id"], ["api_connections.company_id", "api_connections.id"]),
        UniqueConstraint("company_id", "id"),
        UniqueConstraint("company_id", "connection_id", "operation_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    company_id: Mapped[UUID]
    connection_id: Mapped[UUID]
    operation_id: Mapped[str] = mapped_column(String(256))
    name: Mapped[str] = mapped_column(String(256))
    description: Mapped[str] = mapped_column(String(500))
    revision: Mapped[int]
    enabled: Mapped[bool]
    deleted: Mapped[bool]
    approved_base: Mapped[str | None]
    api_key_header: Mapped[str | None] = mapped_column(String(64))
    response_schema: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class ToolCredential(Base):
    __tablename__ = "tool_credentials"
    __table_args__ = (
        ForeignKeyConstraint(["company_id", "tool_id"], ["tools.company_id", "tools.id"]),
    )

    tool_id: Mapped[UUID] = mapped_column(primary_key=True)
    company_id: Mapped[UUID]
    ciphertext: Mapped[str]
    key_version: Mapped[int]
