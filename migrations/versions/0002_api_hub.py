"""Add inert, immutable API specification revisions."""
import sqlalchemy as sa
from alembic import op

revision = "0002_api_hub"
down_revision = "0001_baseline"


def upgrade():
    op.create_table(
        "api_connections",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("title", sa.String(256), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.UniqueConstraint("company_id", "title", "revision"),
        sa.UniqueConstraint("company_id", "fingerprint"),
    )


def downgrade():
    raise RuntimeError("Roll back the application without dropping saved specifications.")
