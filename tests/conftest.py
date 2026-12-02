"""Test fixtures: disposable PostgreSQL 16 databases created via Alembic.

- ``database_url`` (session scope): one scratch database shared by tests that
  only read or roll back.
- ``fresh_db`` (function scope): a private scratch database per test, for tests
  that make real commits — no cross-test residue, no ordering dependency.

Either way the database is created from scratch by ``alembic upgrade head``
and dropped after use — the same migration path the acceptance criteria
require. Connection settings come from ``TEST_ADMIN_DATABASE_URL`` (full admin
URL; its host/port/credentials are reused for the scratch databases) or from
``TEST_PG_HOST`` / ``TEST_PG_PORT``.
"""

import os
import sys
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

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


def _scratch_url(db_name: str) -> str:
    """Reuse the admin URL's host/credentials, swapping only the database name."""
    url = make_url(ADMIN_URL)
    return str(url.set(database=db_name))


def _create_scratch_db() -> tuple[str, str, sa.Engine]:
    scratch_db = f"ch_ref_test_{uuid.uuid4().hex[:8]}"
    admin_engine = sa.create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(sa.text(f'CREATE DATABASE "{scratch_db}"'))
    return scratch_db, _scratch_url(scratch_db), admin_engine


def _drop_scratch_db(scratch_db: str, admin_engine: sa.Engine) -> None:
    with admin_engine.connect() as conn:
        conn.execute(sa.text(f'DROP DATABASE IF EXISTS "{scratch_db}"'))
    admin_engine.dispose()


@pytest.fixture(scope="session")
def database_url():
    """Session-wide disposable database: upgrade head on entry, downgrade base on exit."""
    scratch_db, db_url, admin_engine = _create_scratch_db()
    try:
        command.upgrade(_alembic_config(db_url), "head")
        yield db_url
        command.downgrade(_alembic_config(db_url), "base")
    finally:
        _drop_scratch_db(scratch_db, admin_engine)


@pytest.fixture()
def fresh_db():
    """Function-scoped disposable database: real-commit tests run in isolation."""
    scratch_db, db_url, admin_engine = _create_scratch_db()
    try:
        command.upgrade(_alembic_config(db_url), "head")
        yield db_url
        command.downgrade(_alembic_config(db_url), "base")
    finally:
        _drop_scratch_db(scratch_db, admin_engine)


@pytest.fixture()
def engine(database_url):
    eng = sa.create_engine(database_url)
    yield eng
    eng.dispose()  # release pooled connections so the teardown can drop the db


@pytest.fixture()
def fresh_engine(fresh_db):
    eng = sa.create_engine(fresh_db)
    yield eng
    eng.dispose()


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
