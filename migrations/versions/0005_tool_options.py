"""Store reviewed response contracts and API key header names per tool."""
import sqlalchemy as sa
from alembic import op

revision = "0005_tool_options"
down_revision = "0004_tools"


def upgrade():
    op.add_column("tools", sa.Column("api_key_header", sa.String(64)))
    op.add_column("tools", sa.Column("response_schema", sa.JSON()))


def downgrade():
    raise RuntimeError("Preserve tool settings on rollback.")
