"""Frozen initial compiler shared by imports and migration 0004."""
from uuid import uuid5


def definitions(company_id, connection_id, definition):
    for op in definition["operations"]:
        yield dict(
            id=uuid5(connection_id, op["method"] + " " + op["path"]),
            company_id=company_id, connection_id=connection_id, operation_id=op["operationId"],
            name=op["operationId"], description="", enabled=False, deleted=False, revision=1,
        )
