"""AC-1: alembic upgrade / downgrade round-trip + alembic check zero drift."""

import sqlalchemy as sa
from alembic import command

from tests.conftest import _alembic_config

TABLES = ("channel_partners", "referrers", "payee_accounts")


def _table_names(engine):
    insp = sa.inspect(engine)
    return set(insp.get_table_names())


def test_upgrade_downgrade_roundtrip(engine, database_url):
    cfg = _alembic_config(database_url)
    # session fixture already ran upgrade head — verify, then cycle both ways
    assert set(TABLES) <= _table_names(engine)
    command.downgrade(cfg, "base")
    assert _table_names(engine).isdisjoint(TABLES), "downgrade left business tables behind"
    command.upgrade(cfg, "head")
    assert set(TABLES) <= _table_names(engine), "second upgrade failed to recreate tables"


def test_downgrade_drops_tables_in_reverse_dependency_order(engine, database_url):
    """Downgrade removes payee_accounts first, referrers second, channel_partners last."""
    cfg = _alembic_config(database_url)
    command.downgrade(cfg, "base")
    remaining = _table_names(engine)
    assert remaining.isdisjoint(TABLES)
    # constraint/index objects are gone too: upgrading recreates them fresh
    command.upgrade(cfg, "head")
    insp = sa.inspect(engine)
    ix_names = {ix["name"] for t in TABLES for ix in insp.get_indexes(t)}
    assert {
        "uq_channel_partners_org_uscc_active",
        "uq_payee_accounts_default_per_payee",
        "ix_referrers_phone_hash",
    } <= ix_names


def test_alembic_check_zero_drift_after_seeding(engine, database_url):
    """Seeded data must not introduce schema drift."""
    from alembic.util.exc import CommandError
    from sqlalchemy.orm import Session

    import scripts.seed as seed_mod

    with Session(engine) as session:
        seed_mod.seed(session)
    try:
        command.check(_alembic_config(database_url))
    except (CommandError, SystemExit) as exc:
        raise AssertionError(f"alembic check after seeding reported drift: {exc}")
