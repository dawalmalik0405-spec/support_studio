"""Offline-ready aggregate storage inventory. Does not start the API or models."""
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from dotenv import load_dotenv
from sqlalchemy import create_engine

from data_connection.secret_encryption import decrypt_secret
from rag.storage import storage_root


def database_inventory(engine):
    scripts = ScriptDirectory.from_config(Config(str(Path(__file__).resolve().parents[1] / "alembic.ini")))
    with engine.begin() as db:
        db.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        db.exec_driver_sql("SET LOCAL statement_timeout = '5s'")
        if db.exec_driver_sql("SELECT version_num FROM alembic_version").scalars().all() != [scripts.get_current_head()]:
            raise RuntimeError("Unexpected database revision")
        counts = {}
        for table in ("companies", "agents", "agent_revisions", "agent_drive_sources", "api_connections",
                      "tools", "website_deployments", "whatsapp_connections", "runtime_runs"):
            counts[table] = db.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one()
        verified = 0
        for row in db.exec_driver_sql("""
            SELECT refresh_token FROM drive_connections WHERE status = 'connected'
            UNION ALL SELECT ciphertext FROM tool_credentials
            UNION ALL SELECT encrypted_access_token FROM whatsapp_connections WHERE routing_mode <> 'disconnected'
            UNION ALL SELECT encrypted_app_secret FROM whatsapp_connections WHERE routing_mode <> 'disconnected'
            UNION ALL SELECT encrypted_verify_token FROM whatsapp_connections WHERE routing_mode <> 'disconnected'
        """):
            if not decrypt_secret(row[0]):
                raise ValueError("Empty saved credential")
            verified += 1
        return {**counts, "credentials_readable": verified, "schema_current": True}


def rag_inventory():
    root = storage_root()
    if not (root / "uploads").is_dir():
        raise RuntimeError("Missing uploads")
    counts = {"upload_files": sum(p.is_file() for p in (root / "uploads").rglob("*"))}
    for key, filename, query in (
        ("registry_documents", "documents.sqlite3", "SELECT count(*) FROM documents"),
        ("chroma_metadata_rows", "chroma/chroma.sqlite3", "SELECT count(*) FROM embeddings"),
    ):
        uri = (root / "data" / filename).as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise RuntimeError("Storage integrity check failed")
            counts[key] = db.execute(query).fetchone()[0]
    return counts


def main():
    load_dotenv()
    failed = False
    for name, check in (("RAG", rag_inventory), ("PostgreSQL", check_database)):
        try:
            print(name, json.dumps(check(), sort_keys=True))
        except Exception:
            failed = True
            print(name, "check failed. Verify storage, database access, revision and keys.")
    return int(failed)


def check_database():
    engine = create_engine(os.environ["DATABASE_URI"], connect_args={"connect_timeout": 5})
    try:
        return database_inventory(engine)
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
