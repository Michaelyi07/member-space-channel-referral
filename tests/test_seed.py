"""AC-4: seed data is fictional (3 channel partners, 5 referrers) and complete.

Each test runs against its own disposable database (fresh_engine fixture) —
no ordering dependency on other test files.
"""

import sqlalchemy as sa
from sqlalchemy.orm import Session

import scripts.seed as seed_mod
from channel_referral.models import ChannelPartner, Referrer


def test_seed_inserts_3_channel_partners_5_referrers(fresh_engine):
    with Session(fresh_engine) as session:
        seed_mod.seed(session)
        n_ch = session.scalar(sa.select(sa.func.count()).select_from(ChannelPartner))
        n_rf = session.scalar(sa.select(sa.func.count()).select_from(Referrer))
    assert n_ch == 3
    assert n_rf == 5


def test_seed_referrer_type_split(fresh_engine):
    with Session(fresh_engine) as session:
        seed_mod.seed(session)
        members = session.scalar(
            sa.select(sa.func.count()).select_from(Referrer).where(
                Referrer.referrer_type == "member"
            )
        )
        external = session.scalar(
            sa.select(sa.func.count()).select_from(Referrer).where(
                Referrer.referrer_type == "external"
            )
        )
    assert members == 3
    assert external == 2


def test_seed_referrer_data_complete(fresh_engine):
    """Every member referrer carries member_id; phone columns are populated."""
    with Session(fresh_engine) as session:
        seed_mod.seed(session)
        rows = session.scalars(sa.select(Referrer)).all()
    for row in rows:
        if row.referrer_type == "member":
            assert row.member_id is not None
        else:
            assert row.member_id is None
        assert row.phone_enc
        assert len(row.phone_hash) == 64
        assert row.accepted_rule_version


def test_seed_channel_partner_statuses_are_canonical(fresh_engine):
    canonical = {"pending_review", "active", "rejected", "suspended", "terminated"}
    with Session(fresh_engine) as session:
        seed_mod.seed(session)
        statuses = set(session.scalars(sa.select(ChannelPartner.status)))
    assert statuses <= canonical


def test_seed_idempotent(fresh_engine):
    with Session(fresh_engine) as session:
        seed_mod.seed(session)
        seed_mod.seed(session)  # second run must skip, not duplicate
        n_ch = session.scalar(sa.select(sa.func.count()).select_from(ChannelPartner))
        n_rf = session.scalar(sa.select(sa.func.count()).select_from(Referrer))
    assert n_ch == 3
    assert n_rf == 5
