"""create channel/referral/payee tables (S6-REF-001 identity layer)

Revision ID: 0001_channel_referral
Revises:
Create Date: 2026-12-02
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from channel_referral.models.enums import (
    account_type_enum,
    channel_status_enum,
    partner_type_enum,
    payee_type_enum,
    referrer_status_enum,
    referrer_type_enum,
    ALL_ENUMS,
)

revision: str = "0001_channel_referral"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _pg_enum(base_enum):
    """A create_type=False column variant of the shared enum (types are created explicitly)."""
    return postgresql.ENUM(*base_enum.enums, name=base_enum.name, create_type=False)


def upgrade() -> None:
    # 1. native enum types first (single source of truth: models.enums)
    for e in ALL_ENUMS:
        e.create(op.get_bind(), checkfirst=True)

    # 2. channel_partners
    op.create_table(
        "channel_partners",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("partner_type", _pg_enum(partner_type_enum), nullable=False),
        sa.Column("uscc", sa.String(18), nullable=True),
        sa.Column("contact_name", sa.String(100), nullable=False),
        sa.Column("contact_phone_enc", postgresql.BYTEA, nullable=False),
        sa.Column("status", _pg_enum(channel_status_enum),
                  nullable=False,
                  server_default=sa.text("'pending_review'::channel_partner_status")),
        sa.Column("agreement_file_key", sa.String(500), nullable=True),
        sa.Column("agreement_valid_from", sa.Date(), nullable=True),
        sa.Column("agreement_valid_until", sa.Date(), nullable=True),
        sa.Column("settle_after_termination", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("owner_staff_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_channel_partners_org_id", "channel_partners", ["org_id"])
    op.create_index("ix_channel_partners_site_id", "channel_partners", ["site_id"])
    op.create_index("ix_channel_partners_deleted_at", "channel_partners", ["deleted_at"])
    # one non-deleted channel partner per (org_id, uscc); soft-deleted rows
    # free the uscc for re-onboarding; NULL uscc (individual brokers) exempt
    op.create_index(
        "uq_channel_partners_org_uscc_active",
        "channel_partners",
        ["org_id", "uscc"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    # 3. referrers
    op.create_table(
        "referrers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("referrer_type", _pg_enum(referrer_type_enum), nullable=False),
        sa.Column("member_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("phone_enc", postgresql.BYTEA, nullable=False),
        sa.Column("phone_hash", sa.String(64), nullable=False),
        sa.Column("real_name_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("status", _pg_enum(referrer_status_enum),
                  nullable=False,
                  server_default=sa.text("'active'::referrer_status")),
        sa.Column("accepted_rule_version", sa.String(20), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "referrer_type <> 'member' OR member_id IS NOT NULL",
            name="ck_referrers_member_referrer_requires_member_id",
        ),
    )
    op.create_index("ix_referrers_org_id", "referrers", ["org_id"])
    op.create_index("ix_referrers_site_id", "referrers", ["site_id"])
    op.create_index("ix_referrers_deleted_at", "referrers", ["deleted_at"])
    op.create_index("ix_referrers_phone_hash", "referrers", ["phone_hash"])

    # 4. payee_accounts
    op.create_table(
        "payee_accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payee_type", _pg_enum(payee_type_enum), nullable=False),
        sa.Column("payee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("account_type", _pg_enum(account_type_enum), nullable=False),
        sa.Column("account_name", sa.String(200), nullable=False),
        sa.Column("bank_name", sa.String(200), nullable=False),
        sa.Column("account_no_enc", postgresql.BYTEA, nullable=False),
        sa.Column("account_no_last4", sa.String(4), nullable=False),
        sa.Column("id_no_enc", postgresql.BYTEA, nullable=True),
        sa.Column("invoice_required", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_index("ix_payee_accounts_org_id", "payee_accounts", ["org_id"])
    op.create_index("ix_payee_accounts_site_id", "payee_accounts", ["site_id"])
    op.create_index("ix_payee_accounts_deleted_at", "payee_accounts", ["deleted_at"])
    op.create_index("ix_payee_accounts_payee", "payee_accounts", ["payee_type", "payee_id"])
    # one default payee account per payee (polymorphic, soft-delete aware)
    op.create_index(
        "uq_payee_accounts_default_per_payee",
        "payee_accounts",
        ["payee_type", "payee_id"],
        unique=True,
        postgresql_where=sa.text("is_default AND deleted_at IS NULL"),
    )


def downgrade() -> None:
    # reverse dependency order: payee_accounts -> referrers -> channel_partners
    op.drop_table("payee_accounts")
    op.drop_table("referrers")
    op.drop_table("channel_partners")
    # then the native enum types, in reverse creation order
    for e in reversed(ALL_ENUMS):
        e.drop(op.get_bind(), checkfirst=True)
