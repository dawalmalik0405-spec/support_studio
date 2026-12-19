"""One active workspace per WhatsApp phone. Never choose a winner during migration."""
from alembic import op

revision = "0003_whatsapp_phone"
down_revision = "0002_api_hub"


def upgrade():
    op.create_index("uq_whatsapp_phone", "whatsapp_connections", ["phone_number_id"], unique=True)


def downgrade():
    raise RuntimeError("Keep exclusive WhatsApp ownership when rolling back application code.")
