"""Pydantic schemas mirror every model, field for field."""

import typing

import pytest
from pydantic import ValidationError

from channel_referral import schemas
from channel_referral.models import ChannelPartner, PayeeAccount, Referrer
from channel_referral.models.enums import (
    ACCOUNT_TYPE_VALUES,
    CHANNEL_STATUS_VALUES,
    PARTNER_TYPE_VALUES,
    PAYEE_TYPE_VALUES,
    REFERRER_STATUS_VALUES,
    REFERRER_TYPE_VALUES,
)

PAIRS = [
    (ChannelPartner, schemas.ChannelPartnerRead, schemas.ChannelPartnerCreate),
    (Referrer, schemas.ReferrerRead, schemas.ReferrerCreate),
    (PayeeAccount, schemas.PayeeAccountRead, schemas.PayeeAccountCreate),
]

SERVER_MANAGED = {"id", "created_at", "updated_at", "deleted_at"}


def test_read_schemas_mirror_every_model_column():
    for model, read_schema, _ in PAIRS:
        model_columns = set(model.__table__.columns.keys())
        schema_fields = set(read_schema.model_fields.keys())
        assert model_columns == schema_fields, (
            f"{read_schema.__name__} does not mirror {model.__name__}: "
            f"missing={model_columns - schema_fields}, extra={schema_fields - model_columns}"
        )


def test_create_schemas_cover_all_client_writable_fields():
    for model, _, create_schema in PAIRS:
        model_columns = set(model.__table__.columns.keys())
        schema_fields = set(create_schema.model_fields.keys())
        missing = (model_columns - SERVER_MANAGED) - schema_fields
        assert not missing, f"{create_schema.__name__} misses client-writable columns: {missing}"
        assert SERVER_MANAGED.isdisjoint(schema_fields)


def test_enum_literals_match_enum_values_exactly():
    expect = {
        "PartnerType": PARTNER_TYPE_VALUES,
        "ChannelStatus": CHANNEL_STATUS_VALUES,
        "ReferrerType": REFERRER_TYPE_VALUES,
        "ReferrerStatus": REFERRER_STATUS_VALUES,
        "PayeeType": PAYEE_TYPE_VALUES,
        "AccountType": ACCOUNT_TYPE_VALUES,
    }
    for name, values in expect.items():
        literal = typing.get_args(getattr(schemas, name))
        assert literal == values, f"{name} literal drifted from enum values: {literal}"


def _channel_payload():
    return {
        "org_id": "00000000-0000-0000-0000-000000000001",
        "site_id": "00000000-0000-0000-0000-000000000002",
        "name": "示例渠道公司",
        "partner_type": "agency",
        "uscc": "91310000MA1K35X71F",
        "contact_name": "示例联系人",
        "contact_phone_enc": b"13800001001",
        "status": "pending_review",
    }


def test_sample_payloads_validate():
    schemas.ChannelPartnerCreate(**_channel_payload())
    schemas.ReferrerCreate(
        org_id="00000000-0000-0000-0000-000000000001",
        site_id="00000000-0000-0000-0000-000000000002",
        referrer_type="member",
        member_id="00000000-0000-0000-0000-000000000003",
        display_name="示例转介绍人",
        phone_enc=b"13900001001",
        phone_hash="a" * 64,
    )
    schemas.PayeeAccountCreate(
        org_id="00000000-0000-0000-0000-000000000001",
        site_id="00000000-0000-0000-0000-000000000002",
        payee_type="channel",
        payee_id="00000000-0000-0000-0000-000000000004",
        account_type="corporate",
        account_name="示例户名",
        bank_name="示例银行",
        account_no_enc=b"6222020000000000000",
        account_no_last4="0000",
    )


def test_invalid_values_rejected():
    bad = _channel_payload()
    bad["partner_type"] = "friend"
    with pytest.raises(ValidationError):
        schemas.ChannelPartnerCreate(**bad)
    bad["partner_type"] = "agency"
    bad["status"] = "deleted"
    with pytest.raises(ValidationError):
        schemas.ChannelPartnerCreate(**bad)
    payee = dict(
        org_id="00000000-0000-0000-0000-000000000001",
        site_id="00000000-0000-0000-0000-000000000002",
        payee_type="channel",
        payee_id="00000000-0000-0000-0000-000000000004",
        account_type="corporate",
        account_name="示例户名",
        bank_name="示例银行",
        account_no_enc=b"6222020000000000000",
        account_no_last4="12",
    )
    with pytest.raises(ValidationError):
        schemas.PayeeAccountCreate(**payee)


def test_member_referrer_create_requires_member_id():
    payload = dict(
        org_id="00000000-0000-0000-0000-000000000001",
        site_id="00000000-0000-0000-0000-000000000002",
        referrer_type="member",
        display_name="示例转介绍人",
        phone_enc=b"13900001001",
        phone_hash="a" * 64,
    )
    with pytest.raises(ValidationError):
        schemas.ReferrerCreate(**payload)
    payload["member_id"] = "00000000-0000-0000-0000-000000000003"
    schemas.ReferrerCreate(**payload)  # no error
    external = dict(payload, referrer_type="external", member_id=None)
    schemas.ReferrerCreate(**external)  # external without member_id is fine
