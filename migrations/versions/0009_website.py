"""One website deployment per workspace. Conversations reuse the scoped runtime."""
from alembic import op
import sqlalchemy as sa

revision = "0009_website"
down_revision = "0008_whatsapp_supervisor"


def upgrade():
    op.create_table("website_deployments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), unique=True, nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("settings", sa.JSON(), nullable=False))


def downgrade():
    raise RuntimeError("Preserve website settings on rollback.")
