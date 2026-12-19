"""Private operator command. No approval endpoint is exposed to the dashboard."""
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from data_connection.db import SessionLocal
from data_connection.db_models import Company
from studio.models import Tool
from .service import bind, owned


def main():
    tool_id = UUID(input("Tool ID from API Hub: ").strip())
    with SessionLocal() as db:
        row = db.execute(select(Tool.company_id, Tool.revision).join(
            Company, Company.id == Tool.company_id
        ).where(Tool.id == tool_id, Tool.deleted.is_(False))).one_or_none()
        if not row:
            raise ValueError
        _, _, op, _ = owned(db, row.company_id, tool_id, row.revision)
        print("Verify operation", op["method"], op["path"], "revision", row.revision)
        db.rollback()
        base = input("Approved HTTPS base URL without credentials, or blank to revoke: ").strip()
        print("This disables the tool and clears its saved credential.")
        if input("Type APPLY to confirm: ") == "APPLY":
            bind(db, row.company_id, tool_id, row.revision, base)
            print("Updated. Reopen the API revision.")


if __name__ == "__main__":
    try:
        main()
    except HTTPException as exc:
        raise SystemExit(exc.detail) from None
    except (ValueError, SQLAlchemyError):
        raise SystemExit("Invalid tool or unavailable catalog.") from None
