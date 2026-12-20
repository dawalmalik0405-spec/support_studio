"""Add private conversations, scoped run traces and explicit handoffs."""
import sqlalchemy as sa
from alembic import op

revision = "0007_runtime"
down_revision = "0006_agent_revisions"


def identity():
    return sa.Column("id", sa.Uuid(), primary_key=True)


def owner():
    return sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False)


def upgrade():
    op.create_table("runtime_conversations", identity(), owner(),
                    sa.Column("channel", sa.String(32), nullable=False))
    op.create_index("uq_conversation_owner", "runtime_conversations", ["company_id", "id"], unique=True)
    op.create_table("runtime_runs", identity(),
                    sa.Column("company_id", sa.Uuid(), nullable=False),
                    sa.Column("conversation_id", sa.Uuid(), nullable=False),
                    sa.Column("started", sa.DateTime(timezone=True), nullable=False),
                    sa.Column("status", sa.String(32), nullable=False),
                    sa.Column("elapsed_ms", sa.Integer(), nullable=False),
                    sa.Column("steps", sa.JSON(), nullable=False),
                    sa.Column("encrypted_turn", sa.String()),
                    sa.ForeignKeyConstraint(["company_id", "conversation_id"],
                                            ["runtime_conversations.company_id", "runtime_conversations.id"]))
    op.create_index("ix_runtime_history", "runtime_runs", ["company_id", "conversation_id", "started"])
    op.create_table("runtime_handoffs", identity(), owner(),
                    sa.Column("producer", sa.String(110), nullable=False),
                    sa.Column("field", sa.String(80), nullable=False),
                    sa.Column("consumer", sa.String(110), nullable=False),
                    sa.Column("argument", sa.String(90), nullable=False),
                    sa.UniqueConstraint("company_id", "producer", "field", "consumer", "argument"))


def downgrade():
    raise RuntimeError("Preserve private run history on rollback.")
