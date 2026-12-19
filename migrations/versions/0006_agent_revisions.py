"""Keep the existing agent identity and append workspace-owned snapshots."""
import sqlalchemy as sa
from alembic import op

revision = "0006_agent_revisions"
down_revision = "0005_tool_options"


def upgrade():
    op.create_index("uq_agent_owner", "agents", ["company_id", "id"], unique=True)
    op.create_table(
        "agent_revisions",
        sa.Column("agent_id", sa.Uuid(), primary_key=True),
        sa.Column("revision", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["company_id", "agent_id"], ["agents.company_id", "agents.id"], ondelete="CASCADE"),
    )


def downgrade():
    raise RuntimeError("Preserve agent history on rollback.")
