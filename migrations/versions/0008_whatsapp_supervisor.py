"""Bind WhatsApp to approved published agents and retain durable inbound IDs."""
import sqlalchemy as sa
from alembic import op

revision = "0008_whatsapp_supervisor"
down_revision = "0007_runtime"


def upgrade():
    op.add_column("runtime_conversations", sa.Column("channel_key", sa.String(64), nullable=True))
    op.create_index("uq_runtime_channel_key", "runtime_conversations",
                    ["company_id", "channel", "channel_key"], unique=True)
    op.add_column("whatsapp_connections", sa.Column("routing_mode", sa.String(32),
                  server_default="single", nullable=False))
    op.add_column("whatsapp_connections", sa.Column("allowed_agents", sa.JSON(),
                  server_default="[]", nullable=False))
    op.create_index("uq_whatsapp_owner", "whatsapp_connections", ["company_id", "id"], unique=True)
    op.create_table("whatsapp_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("provider_message_id", sa.String(255), nullable=False),
        sa.Column("sender_key", sa.String(64), nullable=False),
        sa.Column("encrypted_request", sa.String()),
        sa.Column("run_id", sa.Uuid()),
        sa.Column("state", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id", "connection_id"],
                                ["whatsapp_connections.company_id", "whatsapp_connections.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("connection_id", "provider_message_id"),
    )
    op.create_index("ix_whatsapp_replay_cleanup", "whatsapp_events", ["created_at"])


def downgrade():
    raise RuntimeError("Preserve WhatsApp routing history on rollback.")
