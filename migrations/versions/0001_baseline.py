"""Freeze the seven original tables. Adoption is explicit and never rewrites rows."""
import warnings

from alembic import context, op
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
import sqlalchemy as sa

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def baseline():
    # This snapshot must remain independent of future ORM edits.
    schema = sa.MetaData()
    sa.Table(
        "companies", schema,
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    agents = sa.Table(
        "agents", schema,
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("tone", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("whatsapp_status", sa.String(length=40), server_default="not_connected", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    sa.Index("ix_agents_company_id", agents.c.company_id)
    drive_connections = sa.Table(
        "drive_connections", schema,
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("google_account_email", sa.String(length=255), nullable=False),
        sa.Column("refresh_token", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    sa.Index("ix_drive_connections_company_id", drive_connections.c.company_id)
    agent_drive_sources = sa.Table(
        "agent_drive_sources", schema,
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("drive_item_id", sa.String(length=255), nullable=False),
        sa.Column("root_folder_id", sa.String(length=255), nullable=True),
        sa.Column("root_folder_ids", sa.JSON(), nullable=False),
        sa.Column("name", sa.String(length=500), nullable=False),
        sa.Column("mime_type", sa.String(length=255), nullable=False),
        sa.Column("item_type", sa.String(length=20), nullable=False),
        sa.Column("is_selected", sa.Boolean(), nullable=False),
        sa.Column("modified_time", sa.String(length=80), nullable=True),
        sa.Column("fingerprint", sa.String(length=64), nullable=True),
        sa.Column("sync_status", sa.String(length=40), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("agent_id", "drive_item_id", name="uq_agent_drive_item"),
    )
    sa.Index("ix_agent_drive_source_parent", agent_drive_sources.c.agent_id, agent_drive_sources.c.root_folder_id)
    sa.Index("ix_agent_drive_sources_agent_id", agent_drive_sources.c.agent_id)
    connected_folders = sa.Table(
        "connected_folders", schema,
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("drive_folder_id", sa.String(length=255), nullable=False),
        sa.Column("folder_name", sa.String(length=255), nullable=False),
        sa.Column("sync_enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["connection_id"], ["drive_connections.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    sa.Index("ix_connected_folders_connection_id", connected_folders.c.connection_id)
    whatsapp_connections = sa.Table(
        "whatsapp_connections", schema,
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("phone_number_id", sa.String(length=255), nullable=False),
        sa.Column("encrypted_access_token", sa.Text(), nullable=False),
        sa.Column("encrypted_app_secret", sa.Text(), nullable=False),
        sa.Column("encrypted_verify_token", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("company_id", name="uq_whatsapp_connection_company"),
    )
    sa.Index("ix_whatsapp_connections_agent_id", whatsapp_connections.c.agent_id)
    sa.Index("ix_whatsapp_connections_company_id", whatsapp_connections.c.company_id)
    documents = sa.Table(
        "documents", schema,
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("folder_id", sa.Uuid(), nullable=False),
        sa.Column("drive_file_id", sa.String(length=255), nullable=False),
        sa.Column("file_name", sa.String(length=500), nullable=False),
        sa.Column("mime_type", sa.String(length=255), nullable=False),
        sa.Column("modified_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sync_status", sa.String(length=50), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.ForeignKeyConstraint(["folder_id"], ["connected_folders.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("company_id", "drive_file_id", name="uq_company_drive_file"),
    )
    sa.Index("ix_documents_company_id", documents.c.company_id)
    sa.Index("ix_documents_folder_id", documents.c.folder_id)
    return schema


def validate_existing(connection, schema):
    inspector = sa.inspect(connection)
    for name in schema.tables:
        if inspector.get_pk_constraint(name)["constrained_columns"] != ["id"]:
            raise RuntimeError(f"Unexpected primary key on {name}.")

    allowed = {"whatsapp_phone_number", "whatsapp_phone_number_id", "whatsapp_business_account_id"}
    # Retired WhatsApp tables are independent of the managed seven-table schema.
    # Leave them and their indexes untouched while checking all managed objects.
    def include_name(name, kind, parents):
        return kind != "table" or name not in {"agent_whatsapp_connections", "whatsapp_webhook_events"}

    migration = MigrationContext.configure(connection, opts={
        "compare_server_default": True, "include_name": include_name,
    })
    for diff in compare_metadata(migration, schema):
        if isinstance(diff, tuple) and diff[0] == "remove_column" and diff[2] == "agents":
            column = diff[3]
            if column.name in allowed and column.nullable:
                continue
        raise RuntimeError("Schema differs from the reviewed baseline. Inspect before adopting.")

    for label, query in (
        ("duplicate WhatsApp phone bindings", "SELECT 1 FROM whatsapp_connections "
         "GROUP BY phone_number_id HAVING count(*) > 1"),
        ("cross-workspace WhatsApp agents", "SELECT 1 FROM whatsapp_connections w "
         "JOIN agents a ON a.id = w.agent_id WHERE a.company_id <> w.company_id"),
        ("duplicate Drive connections", "SELECT 1 FROM drive_connections "
         "GROUP BY company_id HAVING count(*) > 1"),
        ("cross-workspace documents", "SELECT 1 FROM documents d "
         "JOIN connected_folders f ON f.id = d.folder_id "
         "JOIN drive_connections c ON c.id = f.connection_id WHERE d.company_id <> c.company_id"),
    ):
        if connection.scalar(sa.text(query + " LIMIT 1")):
            warnings.warn(f"Review {label} before adoption. No rows were changed.", stacklevel=2)
            raise RuntimeError("Resolve legacy binding conflicts before baseline adoption.")


def upgrade():
    schema = baseline()
    connection = op.get_bind()
    if not context.is_offline_mode():
        present = set(sa.inspect(connection).get_table_names()) - {"alembic_version"}
        if present:
            if not set(schema.tables).issubset(present):
                raise RuntimeError("Partial or unrelated schema. Refusing to initialize.")
            validate_existing(connection, schema)
            if context.get_x_argument(as_dictionary=True).get("adopt_existing") != "true":
                raise RuntimeError("Existing schema verified. Explicit adoption required.")
            return
    schema.create_all(connection, checkfirst=False)


def downgrade():
    raise RuntimeError("The baseline is permanent. Roll back the application without dropping data.")
