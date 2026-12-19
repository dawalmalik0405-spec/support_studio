"""Add disabled operation tools including previous catalog revisions."""
import sqlalchemy as sa
from alembic import context, op

from studio.tools.compile_v1 import definitions

revision = "0004_tools"
down_revision = "0003_whatsapp_phone"


def upgrade():
    if context.is_offline_mode():
        raise RuntimeError("Tool backfill requires online migration against a reviewed database.")
    op.create_index("uq_api_owner", "api_connections", ["company_id", "id"], unique=True)
    tools = op.create_table(
        "tools",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("company_id", sa.Uuid, nullable=False),
        sa.Column("connection_id", sa.Uuid, nullable=False),
        sa.Column("operation_id", sa.String(256), nullable=False),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("deleted", sa.Boolean, nullable=False),
        sa.Column("approved_base", sa.String),
        sa.ForeignKeyConstraint(["company_id", "connection_id"], ["api_connections.company_id", "api_connections.id"]),
        sa.UniqueConstraint("company_id", "id"),
        sa.UniqueConstraint("company_id", "connection_id", "operation_id"),
    )
    op.create_table(
        "tool_credentials",
        sa.Column("tool_id", sa.Uuid, primary_key=True),
        sa.Column("company_id", sa.Uuid, nullable=False),
        sa.Column("ciphertext", sa.String, nullable=False),
        sa.Column("key_version", sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(["company_id", "tool_id"], ["tools.company_id", "tools.id"]),
    )
    api = sa.table("api_connections", sa.column("company_id", sa.Uuid), sa.column("id", sa.Uuid),
                   sa.column("definition", sa.JSON))
    db = op.get_bind()
    for row in db.execute(sa.select(api)):
        db.execute(tools.insert(), list(definitions(row.company_id, row.id, row.definition)))


def downgrade():
    raise RuntimeError("Preserve tool and credential data on application rollback.")
