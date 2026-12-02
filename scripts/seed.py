"""Seed the three tables with fictional data: 3 channel partners, 5 referrers.

Every company name, person name and phone number below is fabricated for
testing. No real personal or enterprise information is used.

Usage:  DATABASE_URL=postgresql+psycopg2://<user>@<db_host>:5432/<db_name> \
            python scripts/seed.py
"""

import os
import sys
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from channel_referral.crypto_stub import encrypt, phone_hash
from channel_referral.models import ChannelPartner, Referrer

# fabricated UUIDs (deterministic seed data, purely fictional)
ORG_ID = uuid.uuid5(uuid.NAMESPACE_URL, "seed:org:demo")
SITE_ID = uuid.uuid5(uuid.NAMESPACE_URL, "seed:site:demo")
MEMBER_IDS = [
    uuid.uuid5(uuid.NAMESPACE_URL, f"seed:member:{i}") for i in range(1, 4)
]
STAFF_IDS = [
    uuid.uuid5(uuid.NAMESPACE_URL, f"seed:staff:{i}") for i in range(1, 4)
]

CHANNEL_PARTNERS = [
    # (name, partner_type, uscc, contact_name, contact_phone, status,
    #  agreement_file_key, valid_from, valid_until, settle_after_termination, owner_staff_id)
    (
        "杉澜商务服务有限公司", "agency",
        "91310000MA1K35X71F", "陈屿帆", "13800001001", "active",
        "agreements/seed-ch-01.pdf", date(2026, 1, 1), date(2027, 12, 31), True, STAFF_IDS[0],
    ),
    (
        "栖梧行业协会联合会", "association",
        "51110000MJQ021X82B", "顾遥青", "13800001002", "pending_review",
        "agreements/seed-ch-02.pdf", date(2026, 3, 15), date(2028, 3, 14), False, STAFF_IDS[1],
    ),
    (
        "启衡企业服务工作室", "individual_broker",
        None, "林晚舟", "13800001003", "suspended",
        None, None, None, True, STAFF_IDS[2],
    ),
]

REFERRERS = [
    # (referrer_type, member_idx, display_name, phone, real_name_verified,
    #  status, accepted_rule_version)
    ("member", 0, "member-苏鹤鸣", "13900001001", True, "active", "v1.0"),
    ("member", 1, "member-裴叙白", "13900001002", True, "active", "v1.0"),
    ("member", 2, "member-沈见秋", "13900001003", False, "suspended", "v1.0"),
    ("external", None, "external-闻人简", "13900001004", True, "active", "v1.1"),
    ("external", None, "external-单傅山", "13900001005", False, "active", "v1.1"),
]


def seed(session: Session) -> None:
    existing_ch = session.scalar(select(func.count()).select_from(ChannelPartner))
    existing_rf = session.scalar(select(func.count()).select_from(Referrer))
    if (existing_ch and existing_ch > 0) or (existing_rf and existing_rf > 0):
        print(
            f"seed skipped: channel_partners has {existing_ch} row(s), "
            f"referrers has {existing_rf} row(s)"
        )
        return

    created_by = STAFF_IDS[0]
    for (name, ptype, uscc, contact, phone, status,
         akey, afrom, aunt, settle, staff) in CHANNEL_PARTNERS:
        session.add(ChannelPartner(
            org_id=ORG_ID, site_id=SITE_ID, name=name, partner_type=ptype,
            uscc=uscc, contact_name=contact,
            contact_phone_enc=encrypt(phone), status=status,
            agreement_file_key=akey, agreement_valid_from=afrom,
            agreement_valid_until=aunt, settle_after_termination=settle,
            owner_staff_id=staff, created_by=created_by,
        ))

    for (rtype, midx, dname, phone, verified, status, rule_version) in REFERRERS:
        session.add(Referrer(
            org_id=ORG_ID, site_id=SITE_ID, referrer_type=rtype,
            member_id=MEMBER_IDS[midx] if midx is not None else None,
            display_name=dname, phone_enc=encrypt(phone),
            phone_hash=phone_hash(phone), real_name_verified=verified,
            status=status, accepted_rule_version=rule_version,
            accepted_at=datetime(2026, 6, 1, tzinfo=timezone.utc),
            created_by=created_by,
        ))
    session.commit()


def main() -> int:
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        print("DATABASE_URL is not set (env-only configuration per conventions)")
        return 2
    engine = create_engine(db_url)
    with Session(engine) as session:
        seed(session)
        n_ch = session.scalar(select(func.count()).select_from(ChannelPartner))
        n_rf = session.scalar(select(func.count()).select_from(Referrer))
    print(f"seed done: channel_partners={n_ch}, referrers={n_rf}")
    if n_ch != 3 or n_rf != 5:
        print("unexpected row counts after seed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
