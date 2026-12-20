"""D01. Only the fixture-owned cluster can be used by these tests."""
from importlib import import_module
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy.orm import Session

from data_connection.db_models import Agent, Base, Company


def test_import_is_ddl_free():
    # Executing a fresh module in a child avoids contaminating the shared ORM registry.
    import os
    import subprocess
    import sys

    result = subprocess.run([sys.executable, "-B", "-c",
        "from sqlalchemy import event, Engine\n"
        "@event.listens_for(Engine, 'connect')\n"
        "def reject(*args): raise AssertionError('unexpected connection')\n"
        "import data_connection.db_models\n"
    ], env={**os.environ, "DATABASE_URI": "sqlite://"}, capture_output=True, timeout=30)
    assert result.returncode == 0


def test_fresh_install_and_rerun(empty_engine, upgrade):
    assert not sa.inspect(empty_engine).get_table_names()
    upgrade()
    upgrade()
    with empty_engine.connect() as conn:
        assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == "0008_whatsapp_supervisor"
        assert set(sa.inspect(conn).get_table_names()) == set(Base.metadata.tables) | {"alembic_version"}
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []


def test_partial_schema_is_refused(empty_engine, upgrade):
    Company.__table__.create(empty_engine)
    with pytest.raises(RuntimeError, match="Partial"):
        upgrade(adopt=True)
    assert "agents" not in sa.inspect(empty_engine).get_table_names()


def legacy_schema(engine):
    import_module("migrations.versions.0001_baseline").baseline().create_all(engine)
    with engine.begin() as conn:
        for field in ("whatsapp_phone_number", "whatsapp_business_account_id", "whatsapp_phone_number_id"):
            conn.exec_driver_sql(f"ALTER TABLE agents ADD COLUMN {field} VARCHAR(255)")
    with Session(engine) as db:
        company = Company(company="Existing")
        agent = Agent(company=company, name="Existing")
        db.add(agent)
        db.flush()
        db.execute(sa.text("UPDATE agents SET whatsapp_phone_number='fixture'"))
        agent_id = agent.id
        db.commit()
        return agent_id


def test_legacy_adoption_requires_explicit_consent(empty_engine, upgrade):
    agent_id = legacy_schema(empty_engine)
    with empty_engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE whatsapp_webhook_events (id INTEGER PRIMARY KEY)")
        conn.exec_driver_sql("CREATE INDEX retired_events ON whatsapp_webhook_events (id)")
        conn.exec_driver_sql("CREATE TABLE agent_whatsapp_connections (id INTEGER PRIMARY KEY)")
    with pytest.raises(RuntimeError, match="Explicit adoption"):
        upgrade()
    upgrade(adopt=True)
    assert {"whatsapp_webhook_events", "agent_whatsapp_connections"} <= set(sa.inspect(empty_engine).get_table_names())
    with Session(empty_engine) as db:
        assert db.get(Agent, agent_id).company.company == "Existing"
        assert db.scalar(sa.text("SELECT whatsapp_phone_number FROM agents")) == "fixture"


@pytest.mark.parametrize("conflict", ["duplicate", "cross-workspace"])
def test_legacy_conflicts_refuse_adoption_without_changing_data(empty_engine, upgrade, conflict):
    agent_id = legacy_schema(empty_engine)
    with Session(empty_engine) as db:
        a = db.get(Agent, agent_id)
        b = Agent(company=Company(company="Other"), name="Other")
        db.add(b)
        db.flush()
        legacy = import_module("migrations.versions.0001_baseline").baseline().tables["whatsapp_connections"]
        for agent in (a, b):
            db.execute(legacy.insert().values(
                id=uuid4(), company_id=agent.company_id, agent_id=agent.id if conflict == "duplicate" else a.id,
                phone_number_id="same" if conflict == "duplicate" else str(uuid4()),
                encrypted_access_token="fixture", encrypted_app_secret="fixture",
                encrypted_verify_token="fixture", created_at=sa.func.now(), updated_at=sa.func.now()))
        db.commit()
    with pytest.warns(UserWarning, match=conflict), pytest.raises(RuntimeError, match="conflicts"):
        upgrade(adopt=True)
    with Session(empty_engine) as db:
        assert db.scalar(sa.text("SELECT count(*) FROM whatsapp_connections")) == 2
        assert db.get(Agent, agent_id).company.company == "Existing"
