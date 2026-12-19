"""Workspace-owned catalog revisions."""
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from data_connection.db import Base


class ApiConnection(Base):
    __tablename__ = "api_connections"
    __table_args__ = (
        UniqueConstraint("company_id", "title", "revision"),
        UniqueConstraint("company_id", "fingerprint"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"))
    title: Mapped[str] = mapped_column(String(256))
    revision: Mapped[int]
    fingerprint: Mapped[str] = mapped_column(String(64))
    definition: Mapped[dict] = mapped_column(JSON)
