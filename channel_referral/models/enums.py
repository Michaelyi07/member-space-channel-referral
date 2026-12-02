"""Shared SQLAlchemy enum definitions.

Single source of truth: the Alembic migration imports the very same Enum
objects, so the database-side types and the ORM metadata can never drift.
"""

from sqlalchemy import Enum

# channel_partners.partner_type
PARTNER_TYPE_VALUES = (
    "agency",
    "association",
    "service_provider",
    "individual_broker",
    "other",
)
# channel_partners.status
CHANNEL_STATUS_VALUES = (
    "pending_review",
    "active",
    "rejected",
    "suspended",
    "terminated",
)
# referrers.referrer_type
REFERRER_TYPE_VALUES = ("member", "external")
# referrers.status
REFERRER_STATUS_VALUES = ("active", "suspended")
# payee_accounts.payee_type
PAYEE_TYPE_VALUES = ("channel", "referrer")
# payee_accounts.account_type
ACCOUNT_TYPE_VALUES = ("corporate", "personal")

partner_type_enum = Enum(*PARTNER_TYPE_VALUES, name="channel_partner_type", native_enum=True)
channel_status_enum = Enum(*CHANNEL_STATUS_VALUES, name="channel_partner_status", native_enum=True)
referrer_type_enum = Enum(*REFERRER_TYPE_VALUES, name="referrer_type", native_enum=True)
referrer_status_enum = Enum(*REFERRER_STATUS_VALUES, name="referrer_status", native_enum=True)
payee_type_enum = Enum(*PAYEE_TYPE_VALUES, name="payee_type", native_enum=True)
account_type_enum = Enum(*ACCOUNT_TYPE_VALUES, name="payee_account_type", native_enum=True)

ALL_ENUMS = (
    partner_type_enum,
    channel_status_enum,
    referrer_type_enum,
    referrer_status_enum,
    payee_type_enum,
    account_type_enum,
)
