"""ORM models for the Channel & Referral Settlement identity layer.

Column-by-column contract with ticket 【S6-REF-001】:
- channel_partners: name, partner_type, uscc, contact_name, contact_phone_enc,
  status, agreement_file_key, agreement_valid_from, agreement_valid_until,
  settle_after_termination, owner_staff_id
- referrers: referrer_type, member_id, display_name, phone_enc, phone_hash,
  real_name_verified, status, accepted_rule_version, accepted_at
- payee_accounts: payee_type, payee_id, account_type, account_name, bank_name,
  account_no_enc, account_no_last4, id_no_enc, invoice_required, is_default
- unified columns on all three: id (UUID), org_id, site_id, created_at,
  created_by, updated_at, deleted_at (soft delete)

Encrypted columns are stored as PostgreSQL ``bytea``. Writing/reading them goes
through :mod:`channel_referral.crypto_stub` — the real encrypt/decrypt
implementation belongs to the security ticket of this module.

Integrity rules enforced at the database layer (raw SQL cannot dodge them):
- one non-deleted channel partner per (org_id, uscc): partial unique index
- referrer_type='member' requires member_id: table CHECK constraint
- one default payee account per (payee_type, payee_id): partial unique index
"""

import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Index,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import BYTEA, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import UnifiedColumnsMixin
from .declarative import Base
from .enums import (
    account_type_enum,
    channel_status_enum,
    partner_type_enum,
    payee_type_enum,
    referrer_status_enum,
    referrer_type_enum,
)


class ChannelPartner(UnifiedColumnsMixin, Base):
    __tablename__ = "channel_partners"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    partner_type: Mapped[str] = mapped_column(partner_type_enum, nullable=False)
    # Unified Social Credit Code; NULL for individual brokers.
    uscc: Mapped[Optional[str]] = mapped_column(String(18), nullable=True)
    contact_name: Mapped[str] = mapped_column(String(100), nullable=False)
    # encrypted (bytea); see crypto_stub for the call points
    contact_phone_enc: Mapped[bytes] = mapped_column(BYTEA, nullable=False)
    status: Mapped[str] = mapped_column(
        channel_status_enum, nullable=False, default="pending_review",
        server_default=text("'pending_review'::channel_partner_status"),
    )
    agreement_file_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    agreement_valid_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    agreement_valid_until: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    settle_after_termination: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    # assigned staff member (S2-IAM integration point; FK added by that ticket)
    owner_staff_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    # Under the same org, the same uscc admits only one non-deleted channel
    # partner. A soft-deleted row frees the uscc for re-onboarding; different
    # orgs never collide. NULL uscc (individual brokers) is exempt by PG NULL
    # semantics.
    __table_args__ = (
        Index(
            "uq_channel_partners_org_uscc_active",
            "org_id",
            "uscc",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )


class Referrer(UnifiedColumnsMixin, Base):
    __tablename__ = "referrers"

    referrer_type: Mapped[str] = mapped_column(referrer_type_enum, nullable=False)
    # required when referrer_type='member' (enforced by the CHECK below);
    # points at the members table (S2-IAM / member-module integration point)
    member_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    # encrypted (bytea); see crypto_stub for the call points
    phone_enc: Mapped[bytes] = mapped_column(BYTEA, nullable=False)
    # deterministic hash of the phone for lookup/uniqueness without decryption
    phone_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    real_name_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    status: Mapped[str] = mapped_column(
        referrer_status_enum, nullable=False, default="active",
        server_default=text("'active'::referrer_status"),
    )
    accepted_rule_version: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "referrer_type <> 'member' OR member_id IS NOT NULL",
            name="member_referrer_requires_member_id",
        ),
    )


class PayeeAccount(UnifiedColumnsMixin, Base):
    __tablename__ = "payee_accounts"

    # polymorphic target: 'channel' -> channel_partners.id, 'referrer' -> referrers.id
    payee_type: Mapped[str] = mapped_column(payee_type_enum, nullable=False)
    payee_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    account_type: Mapped[str] = mapped_column(account_type_enum, nullable=False)
    account_name: Mapped[str] = mapped_column(String(200), nullable=False)
    bank_name: Mapped[str] = mapped_column(String(200), nullable=False)
    # encrypted (bytea); see crypto_stub for the call points
    account_no_enc: Mapped[bytes] = mapped_column(BYTEA, nullable=False)
    account_no_last4: Mapped[str] = mapped_column(String(4), nullable=False)
    # ID number for personal payees, encrypted (bytea); NULL for corporate
    id_no_enc: Mapped[Optional[bytes]] = mapped_column(BYTEA, nullable=True)
    invoice_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    # one default payee account per payee (polymorphic, soft-delete aware)
    __table_args__ = (
        Index(
            "uq_payee_accounts_default_per_payee",
            "payee_type",
            "payee_id",
            unique=True,
            postgresql_where=text("is_default AND deleted_at IS NULL"),
        ),
        Index("ix_payee_accounts_payee", "payee_type", "payee_id"),
    )


__all__ = ["ChannelPartner", "Referrer", "PayeeAccount"]
