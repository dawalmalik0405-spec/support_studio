"""Never import the application with the developer's database or provider credentials."""
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import tempfile
import uuid
from argparse import Namespace
from unittest.mock import Mock

import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import sessionmaker

os.environ.update(
    PYTHON_DOTENV_DISABLED="1",
    DATABASE_URI="sqlite://",
    SESSION_SECRET=secrets.token_urlsafe(32),
    GOOGLE_TOKEN_ENCRYPTION_KEY=Fernet.generate_key().decode(),
    Client_ID="fixture",
    Client_secret="fixture",
    ANONYMIZED_TELEMETRY="False",
)
for key in list(os.environ):
    if key.startswith(("WHATSAPP_", "META_", "PG")):
        os.environ.pop(key)

from app import app
import app as api
from data_connection.db import get_db
from studio.scope import DASHBOARD_ORIGIN


def pytest_addoption(parser):
    parser.addoption("--postgres", action="store_true", help="Create a private temporary PostgreSQL cluster")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    original = socket.socket.connect

    def local_only(sock, address):
        if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "::1"):
            raise AssertionError("External networking is disabled in these tests.")
        return original(sock, address)

    monkeypatch.setattr(socket.socket, "connect", local_only)


@pytest.fixture(scope="session")
def postgres(request):
    if not request.config.getoption("--postgres"):
        pytest.skip("Pass --postgres to start the isolated cluster.")
    location = os.getenv("STUDIO_PG_BIN") or shutil.which("initdb")
    if not location:
        pytest.fail("Set STUDIO_PG_BIN to your PostgreSQL bin directory.")
    binary = Path(location)
    if binary.is_file():
        binary = binary.parent
    suffix = ".exe" if os.name == "nt" else ""
    with tempfile.TemporaryDirectory(prefix="studio-pg-") as folder:
        root = Path(folder)
        data = root / "data"
        password = secrets.token_hex(24)
        passwd = root / "pw"
        passwd.write_text(password, encoding="ascii")
        subprocess.run([
            binary / f"initdb{suffix}", "-D", data, "-U", "studio_test",
            "-A", "scram-sha-256", "--pwfile", passwd, "--locale=C", "--encoding=UTF8",
            "--no-sync",
        ], check=True, stdout=subprocess.DEVNULL, timeout=60)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        ctl = [binary / f"pg_ctl{suffix}", "-D", data, "-w", "-t", "30"]
        subprocess.run(ctl + ["-l", root / "server.log", "-o", f"-h 127.0.0.1 -p {port}", "start"],
                       check=True, stdout=subprocess.DEVNULL, timeout=40)
        try:
            yield URL.create("postgresql+psycopg", username="studio_test", password=password,
                             host="127.0.0.1", port=port, database="postgres")
        finally:
            subprocess.run(ctl + ["-m", "fast", "stop"], check=True, timeout=40)


@pytest.fixture
def empty_engine(request, tmp_path):
    if request.config.getoption("--postgres"):
        url = request.getfixturevalue("postgres")
        admin = create_engine(url, isolation_level="AUTOCOMMIT")
        name = "test_" + uuid.uuid4().hex
        try:
            with admin.connect() as conn:
                conn.exec_driver_sql(f'CREATE DATABASE "{name}"')
        finally:
            admin.dispose()
        engine = create_engine(url.set(database=name))
    else:
        engine = create_engine(URL.create("sqlite", database=str(tmp_path / "test.sqlite")))
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def upgrade(empty_engine):
    def run(*, adopt=False, target="head"):
        cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        cfg.cmd_opts = Namespace(x=["adopt_existing=true"] if adopt else [])
        with empty_engine.begin() as connection:
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, target)
    return run


@pytest.fixture
def sessions(empty_engine, upgrade, monkeypatch):
    upgrade()
    factory = sessionmaker(empty_engine, autoflush=False, expire_on_commit=False)

    def test_db():
        with factory() as session:
            yield session

    monkeypatch.setattr(api, "SessionLocal", factory)
    monkeypatch.setitem(app.dependency_overrides, get_db, test_db)
    monkeypatch.setattr(api, "oauth_flows", {})
    return factory


@pytest.fixture
def service(monkeypatch):
    # No model subprocess, upload scan, Chroma client or registry in the default suite.
    instance = Mock(spec=api.RAGService)
    instance.is_ready.return_value = True
    monkeypatch.setattr(api, "RAGService", lambda: instance)
    return instance


@pytest.fixture
def client_factory(sessions, service):
    def create():
        return TestClient(app, base_url="http://localhost", client=("127.0.0.1", 51000),
                          headers={"Origin": DASHBOARD_ORIGIN}, follow_redirects=False)
    return create


@pytest.fixture
def client(client_factory):
    with client_factory() as client:
        yield client
