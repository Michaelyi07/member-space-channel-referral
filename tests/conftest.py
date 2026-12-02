"""Test fixtures: disposable PostgreSQL 16 database per session.

The database is created from scratch via Alembic (upgrade head), and dropped
after the run (downgrade base + DROP DATABASE) — the same migration path the
acceptance criteria require.
"""

import os
import sys
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_PG_HOST = os.environ.get("TEST_PG_HOST", "localhost")
_PG_PORT = os.environ.get("TEST_PG_PORT", "5433")
ADMIN_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL",
    f"postgresql+psycopg2://postgres@{_PG_HOST}:{_PG_PORT}/postgres",
)


def _alembic_config(db_url: str) -> Config:
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


@pytest.fixture(scope="session")
def database_url():
    """Create a disposable database, migrate to head, tear down afterwards."""
    scratch_db = f"clawhunt_2859_test_{uuid.uuid4().hex[:8]}"
    admin_engine = sa.create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(sa.text(f'CREATE DATABASE "{scratch_db}"'))
    db_url = f"postgresql+psycopg2://postgres@{_PG_HOST}:{_PG_PORT}/{scratch_db}"
    try:
        command.upgrade(_alembic_config(db_url), "head")
        yield db_url
        command.downgrade(_alembic_config(db_url), "base")
    finally:
        with admin_engine.connect() as conn:
            conn.execute(sa.text(f'DROP DATABASE IF EXISTS "{scratch_db}"'))
        admin_engine.dispose()


@pytest.fixture()
def engine(database_url):
    eng = sa.create_engine(database_url)
    yield eng
    eng.dispose()  # release pooled connections so the teardown can drop the db


@pytest.fixture()
def dbsession(engine):
    """A transaction-scoped session: every test starts clean, rolled back after."""
    conn = engine.connect()
    trans = conn.begin()
    Session = sa.orm.sessionmaker(bind=conn)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        conn.close()
