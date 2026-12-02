"""AC-2 / AC-3 and payee default guard: database-level integrity rules."""

import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError

from channel_referral.crypto_stub import encrypt, phone_hash
from channel_referral.models import ChannelPartner, PayeeAccount, Referrer

ORG = uuid.uuid4()
ORG_B = uuid.uuid4()
SITE = uuid.uuid4()
USCC = "91330000TEST00001X"


def _channel(session, uscc, org=ORG, name="测试渠道方"):
    return ChannelPartner(
        org_id=org, site_id=SITE, name=name, partner_type="agency",
        uscc=uscc, contact_name="联系人", contact_phone_enc=encrypt("13800001234"),
        status="active",
    )


def test_uscc_unique_within_same_org(dbsession):
    """AC-2: same org + same uscc admits only one non-deleted channel partner."""
    dbsession.add(_channel(dbsession, USCC))
    dbsession.flush()
    dbsession.add(_channel(dbsession, USCC, name="第二个渠道方"))
    with pytest.raises(IntegrityError):
        dbsession.flush()


def test_uscc_unique_scoped_to_org(dbsession):
    """Same uscc under a different org is legal (uniqueness is org-scoped)."""
    dbsession.add(_channel(dbsession, USCC))
    dbsession.add(_channel(dbsession, USCC, org=ORG_B, name="他方组织的同码渠道"))
    dbsession.flush()  # no IntegrityError


def test_uscc_freed_after_soft_delete(engine):
    """A soft-deleted channel partner frees the uscc for re-onboarding (raw SQL, real commits)."""
    row = {
        "id": str(uuid.uuid4()), "org": str(ORG), "site": str(SITE),
        "name": "待软删渠道", "ptype": "agency", "uscc": "91330000TEST00002X",
        "contact": "联系人", "phone": "13800001234",
    }
    insert_sql = (
        "INSERT INTO channel_partners (id, org_id, site_id, name, partner_type,"
        " uscc, contact_name, contact_phone_enc, status)"
        " VALUES (:id, :org, :site, :name, :ptype, :uscc, :contact,"
        " convert_to(:phone, 'UTF8'), 'active')"
    )
    with engine.begin() as conn:
        conn.execute(sa.text(insert_sql), row)
    with engine.begin() as conn:
        conn.execute(
            sa.text("UPDATE channel_partners SET deleted_at = now() WHERE uscc = :u"),
            {"u": row["uscc"]},
        )
    row["id"] = str(uuid.uuid4())
    row["name"] = "重新入驻渠道"
    with engine.begin() as conn:
        conn.execute(sa.text(insert_sql), row)  # no IntegrityError
        # and the second active row with the same uscc now exists
        n = conn.execute(
            sa.text(
                "SELECT count(*) FROM channel_partners"
                " WHERE uscc = :u AND deleted_at IS NULL"
            ),
            {"u": row["uscc"]},
        ).scalar_one()
        assert n == 1


def test_member_referrer_requires_member_id_raw_sql(engine):
    """AC-3: raw SQL cannot insert a member referrer without member_id."""
    params = {
        "id": str(uuid.uuid4()), "org": str(ORG), "site": str(SITE),
        "member": None, "dname": "无 member_id 的 member 型转介绍人",
        "ph": phone_hash("13900009999"),
    }
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(
                sa.text(
                    "INSERT INTO referrers (id, org_id, site_id, referrer_type,"
                    " member_id, display_name, phone_enc, phone_hash)"
                    " VALUES (:id, :org, :site, 'member', :member, :dname,"
                    " 'x', :ph)"
                ),
                params,
            )


def test_external_referrer_without_member_id_ok(engine):
    with engine.begin() as conn:
        result = conn.execute(
            sa.text(
                "INSERT INTO referrers (id, org_id, site_id, referrer_type,"
                " member_id, display_name, phone_enc, phone_hash)"
                " VALUES (:id, :org, :site, 'external', NULL, :dname, 'x', :ph)"
                " RETURNING id"
            ),
            {
                "id": str(uuid.uuid4()), "org": str(ORG), "site": str(SITE),
                "dname": "外部转介绍人", "ph": phone_hash("13900008888"),
            },
        )
        assert result.scalar_one() is not None


def test_payee_default_unique_per_payee(dbsession):
    """One default payee account per (payee_type, payee_id)."""
    payee = uuid.uuid4()
    dbsession.add(_payee(payee, is_default=True))
    dbsession.flush()
    dbsession.add(_payee(payee, is_default=True))
    with pytest.raises(IntegrityError):
        dbsession.flush()


def test_payee_default_only_one_nondefault_extra_ok(dbsession):
    payee = uuid.uuid4()
    dbsession.add(_payee(payee, is_default=True))
    dbsession.add(_payee(payee, is_default=False))
    dbsession.add(_payee(uuid.uuid4(), is_default=True))  # another payee: fine
    dbsession.flush()  # no IntegrityError


def _payee(payee_id, is_default):
    return PayeeAccount(
        org_id=ORG, site_id=SITE, payee_type="channel", payee_id=payee_id,
        account_type="corporate", account_name="测试收款户名", bank_name="测试银行",
        account_no_enc=encrypt("6222020000000000000"), account_no_last4="0000",
        invoice_required=False, is_default=is_default,
    )
