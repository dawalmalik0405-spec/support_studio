"""Load the same database configuration as the API without executing DDL on import."""
from alembic import context

from data_connection.db import engine
from data_connection.db_models import Base
import studio.models  # Register the API catalog with Base.metadata.


def include_object(obj, name, kind, reflected, compare_to):
    # Never generate DROP statements for unmanaged legacy tables or columns.
    return not (reflected and compare_to is None and kind in {"table", "column"})


def migrate(connection):
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        compare_type=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(
        dialect_name=engine.dialect.name,
        target_metadata=Base.metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()
elif context.config.attributes.get("connection") is not None:
    migrate(context.config.attributes["connection"])
else:
    with engine.connect() as connection:
        migrate(connection)
