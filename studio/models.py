"""Workspace-owned catalog revisions."""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from data_connection.db import Base


class WhatsAppEvent(Base):
    __tablename__ = "whatsapp_events"
    __table_args__ = (
        ForeignKeyConstraint(["company_id", "connection_id"],
                             ["whatsapp_connections.company_id", "whatsapp_connections.id"], ondelete="CASCADE"),
        UniqueConstraint("connection_id", "provider_message_id"),
        Index("ix_whatsapp_replay_cleanup", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    company_id: Mapped[UUID]
    connection_id: Mapped[UUID]
    provider_message_id: Mapped[str] = mapped_column(String(255))
    sender_key: Mapped[str] = mapped_column(String(64))
    encrypted_request: Mapped[str | None]
    run_id: Mapped[UUID | None]
    state: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Conversation(Base):
    __tablename__ = "runtime_conversations"
    __table_args__ = (
        Index("uq_conversation_owner", "company_id", "id", unique=True),
        Index("uq_runtime_channel_key", "company_id", "channel", "channel_key", unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"))
    channel: Mapped[str] = mapped_column(String(32))
    channel_key: Mapped[str | None] = mapped_column(String(64), nullable=True)


class Run(Base):
    __tablename__ = "runtime_runs"
    __table_args__ = (
        ForeignKeyConstraint(["company_id", "conversation_id"],
                             ["runtime_conversations.company_id", "runtime_conversations.id"]),
        Index("ix_runtime_history", "company_id", "conversation_id", "started"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    company_id: Mapped[UUID]
    conversation_id: Mapped[UUID]
    started: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    status: Mapped[str] = mapped_column(String(32))
    elapsed_ms: Mapped[int]
    steps: Mapped[list] = mapped_column(JSON)
    encrypted_turn: Mapped[str | None]


class Handoff(Base):
    __tablename__ = "runtime_handoffs"
    __table_args__ = (UniqueConstraint("company_id", "producer", "field", "consumer", "argument"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"))
    producer: Mapped[str] = mapped_column(String(110))
    field: Mapped[str] = mapped_column(String(80))
    consumer: Mapped[str] = mapped_column(String(110))
    argument: Mapped[str] = mapped_column(String(90))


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


class WebsiteDeployment(Base):
    __tablename__ = "website_deployments"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), unique=True)
    revision: Mapped[int]
    enabled: Mapped[bool]
    settings: Mapped[dict] = mapped_column(JSON)
