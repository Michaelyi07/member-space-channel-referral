"""Pydantic v2 schemas mirroring every ORM model, field for field.

Each model gets a Create schema (client input, no server-managed fields) and a
Read schema (every column, including the unified fields).
"""

import uuid
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

from .models.enums import (
    ACCOUNT_TYPE_VALUES,
    CHANNEL_STATUS_VALUES,
    PARTNER_TYPE_VALUES,
    PAYEE_TYPE_VALUES,
    REFERRER_STATUS_VALUES,
    REFERRER_TYPE_VALUES,
)

assert PARTNER_TYPE_VALUES == ("agency", "association", "service_provider", "individual_broker", "other")
assert CHANNEL_STATUS_VALUES == ("pending_review", "active", "rejected", "suspended", "terminated")
assert REFERRER_TYPE_VALUES == ("member", "external")
assert REFERRER_STATUS_VALUES == ("active", "suspended")
assert PAYEE_TYPE_VALUES == ("channel", "referrer")
assert ACCOUNT_TYPE_VALUES == ("corporate", "personal")

# Literal aliases kept in lockstep with the enum tuples above (tests assert this).
PartnerType = Literal["agency", "association", "service_provider", "individual_broker", "other"]
ChannelStatus = Literal["pending_review", "active", "rejected", "suspended", "terminated"]
ReferrerType = Literal["member", "external"]
ReferrerStatus = Literal["active", "suspended"]
PayeeType = Literal["channel", "referrer"]
AccountType = Literal["corporate", "personal"]


# --- channel_partners -------------------------------------------------------

class ChannelPartnerCreate(BaseModel):
    org_id: uuid.UUID
    site_id: uuid.UUID
    name: str = Field(max_length=200)
    partner_type: PartnerType
    uscc: Optional[str] = Field(default=None, max_length=18)
    contact_name: str = Field(max_length=100)
    contact_phone_enc: bytes
    status: ChannelStatus = "pending_review"
    agreement_file_key: Optional[str] = Field(default=None, max_length=500)
    agreement_valid_from: Optional[date] = None
    agreement_valid_until: Optional[date] = None
    settle_after_termination: bool = False
    owner_staff_id: Optional[uuid.UUID] = None
    created_by: Optional[uuid.UUID] = None


class ChannelPartnerRead(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    site_id: uuid.UUID
    name: str
    partner_type: PartnerType
    uscc: Optional[str]
    contact_name: str
    contact_phone_enc: bytes
    status: ChannelStatus
    agreement_file_key: Optional[str]
    agreement_valid_from: Optional[date]
    agreement_valid_until: Optional[date]
    settle_after_termination: bool
    owner_staff_id: Optional[uuid.UUID]
    created_at: datetime
    created_by: Optional[uuid.UUID]
    updated_at: datetime
    deleted_at: Optional[datetime]


# --- referrers --------------------------------------------------------------

class ReferrerCreate(BaseModel):
    org_id: uuid.UUID
    site_id: uuid.UUID
    referrer_type: ReferrerType
    member_id: Optional[uuid.UUID] = None
    display_name: str = Field(max_length=100)
    phone_enc: bytes
    phone_hash: str = Field(max_length=64)
    real_name_verified: bool = False
    status: ReferrerStatus = "active"
    accepted_rule_version: Optional[str] = Field(default=None, max_length=20)
    accepted_at: Optional[datetime] = None
    created_by: Optional[uuid.UUID] = None

    @model_validator(mode="after")
    def member_type_requires_member_id(self):
        # mirrors the DB CHECK at the API boundary (the DB CHECK stays the
        # authoritative rule — raw SQL cannot dodge it)
        if self.referrer_type == "member" and self.member_id is None:
            raise ValueError("member_id is required when referrer_type='member'")
        return self


class ReferrerRead(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    site_id: uuid.UUID
    referrer_type: ReferrerType
    member_id: Optional[uuid.UUID]
    display_name: str
    phone_enc: bytes
    phone_hash: str
    real_name_verified: bool
    status: ReferrerStatus
    accepted_rule_version: Optional[str]
    accepted_at: Optional[datetime]
    created_at: datetime
    created_by: Optional[uuid.UUID]
    updated_at: datetime
    deleted_at: Optional[datetime]


# --- payee_accounts ---------------------------------------------------------

class PayeeAccountCreate(BaseModel):
    org_id: uuid.UUID
    site_id: uuid.UUID
    payee_type: PayeeType
    payee_id: uuid.UUID
    account_type: AccountType
    account_name: str = Field(max_length=200)
    bank_name: str = Field(max_length=200)
    account_no_enc: bytes
    account_no_last4: str = Field(min_length=4, max_length=4)
    id_no_enc: Optional[bytes] = None
    invoice_required: bool = False
    is_default: bool = False
    created_by: Optional[uuid.UUID] = None


class PayeeAccountRead(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    site_id: uuid.UUID
    payee_type: PayeeType
    payee_id: uuid.UUID
    account_type: AccountType
    account_name: str
    bank_name: str
    account_no_enc: bytes
    account_no_last4: str
    id_no_enc: Optional[bytes]
    invoice_required: bool
    is_default: bool
    created_at: datetime
    created_by: Optional[uuid.UUID]
    updated_at: datetime
    deleted_at: Optional[datetime]


__all__ = [
    "ChannelPartnerCreate", "ChannelPartnerRead",
    "ReferrerCreate", "ReferrerRead",
    "PayeeAccountCreate", "PayeeAccountRead",
]
