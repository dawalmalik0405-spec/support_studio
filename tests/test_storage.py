"""Storage cutover rehearsal on synthetic records and disposable files only."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4

import pytest
from sqlalchemy import create_engine

from rag.storage import check_local_removals, storage_root
from studio.storage_check import database_inventory


def test_volume_guards(tmp_path, monkeypatch):
    monkeypatch.delenv("STUDIO_RAG_ROOT", raising=False)
    assert storage_root() == Path(__file__).resolve().parents[1] / "rag"
    check_local_removals(["old.txt"])
    monkeypatch.setenv("STUDIO_RAG_ROOT", "relative")
    with pytest.raises(RuntimeError, match="absolute"):
        storage_root()
    monkeypatch.setenv("STUDIO_RAG_ROOT", str(tmp_path))
    with pytest.raises(RuntimeError, match="Incomplete"):
        storage_root()
    assert not list(tmp_path.iterdir())
    with pytest.raises(RuntimeError, match="missing"):
        check_local_removals(["old.txt"])


def test_copy_rag_and_restart(tmp_path):
    # Exit the writing process before copying the entire volume, including vector segments.
    source = tmp_path / "source"
    restored = tmp_path / "restored"
    (source / "uploads").mkdir(parents=True)
    bootstrap = """
import sys
from pathlib import Path
from types import SimpleNamespace
from langchain_core.documents import Document
from rag.managers.document_registry import DocumentRegistry
from rag.managers.vector_store import VectorStoreManager
from rag.retriever import Retriever
from studio.storage_check import rag_inventory
class Embeddings:
    def embed_documents(self, texts):
        return [[1., 0.] for text in texts]
    def embed_query(self, text):
        return [1., 0.]
manager = SimpleNamespace(embeddings=Embeddings(), embed_query=Embeddings().embed_query)
"""
    write = """
import rag.managers.vector_store as vector
root = Path(sys.argv[1])
vector.storage_root = lambda: root
registry = DocumentRegistry(root / "data/documents.sqlite3")
store = VectorStoreManager(manager)
for agent in ["one", "two"]:
    key = agent + ":gdrive:sample"
    registry.save_document(key, "google-drive://sample", "fixture", "today")
    store.sync_document([Document(page_content="alpha " + agent,
        metadata={"agent_id": agent, "document_id": key, "source_file": "sample.txt"})])
"""
    read = """
registry = DocumentRegistry()
store = VectorStoreManager(manager)
assert rag_inventory()["registry_documents"] == 2
docs = store.vector_store.similarity_search("alpha", k=2)
assert len(docs) == 2
key = "one:gdrive:sample"
retriever = Retriever(store.vector_store, manager, docs, "one", [key])
assert [d.page_content for d in retriever.documents] == ["alpha one"]
assert retriever.bm25 is not None
assert [d.page_content for d in retriever.retrieve("alpha")] == ["alpha one"]
store.delete_document(key)
registry.delete_document(key)
assert not store.has_document(key) and store.has_document("two:gdrive:sample")
assert rag_inventory()["registry_documents"] == 1
"""
    env = dict(os.environ, STUDIO_RAG_ROOT=str(restored), ANONYMIZED_TELEMETRY="False")
    subprocess.run([sys.executable, "-c", bootstrap + write, str(source)], check=True, env=env, timeout=60)
    shutil.copytree(source, restored)
    subprocess.run([sys.executable, "-c", bootstrap + read], check=True, env=env, timeout=60)


def test_postgres_backup_restore(postgres, client, empty_engine, tmp_path, monkeypatch):
    from cryptography.fernet import Fernet, InvalidToken
    assert client.post("/workspace/bootstrap").status_code == 200
    agent = client.post("/agents", json={"name": "Fixture"}).json()["agent"]["id"]
    assert client.put("/whatsapp/config", json=dict(agent_id=agent, phone_number_id="123",
        access_token="fixture", app_secret="fixture", verify_token="fixture")).status_code == 200
    before = database_inventory(empty_engine)
    assert before["credentials_readable"] == 3
    name = "restore_" + uuid4().hex
    admin = create_engine(postgres, isolation_level="AUTOCOMMIT")
    with admin.connect() as db:
        db.exec_driver_sql(f'CREATE DATABASE "{name}"')
    admin.dispose()
    binary = Path(os.getenv("STUDIO_PG_BIN") or Path(shutil.which("initdb")).parent)
    env = dict(os.environ, PGHOST=postgres.host, PGPORT=str(postgres.port), PGUSER=postgres.username,
               PGPASSWORD=postgres.password)
    archive = tmp_path / "synthetic.dump"
    subprocess.run([binary / "pg_dump", "-Fc", "-f", archive, empty_engine.url.database],
                   check=True, env=env, timeout=45)
    subprocess.run([binary / "pg_restore", "--exit-on-error", "--no-owner", "--no-acl", "-d", name, archive],
                   check=True, env=env, timeout=45)
    restored = create_engine(postgres.set(database=name))
    try:
        assert database_inventory(restored) == before
        monkeypatch.setenv("GOOGLE_TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
        with pytest.raises(InvalidToken):
            database_inventory(restored)
    finally:
        restored.dispose()
