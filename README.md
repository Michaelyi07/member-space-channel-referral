# Channel & Referral Settlement — data model and migration (ticket S6-REF-001)

Base data tables, Alembic migrations (upgrade + downgrade) and Pydantic schemas
for `channel_partners`, `referrers`, `payee_accounts` of the Member Space
Platform's Channel & Referral Settlement module.

All seed data is fictional: every company name, person name and phone number
was invented for this ticket (see `scripts/seed.py`). No real personal or
enterprise information is used, and no client name appears anywhere in this
repository.

## Stack

Python 3.11+ / SQLAlchemy 2 / Alembic / PostgreSQL 16 / Pydantic 2 / pytest.
No third-party SDK that sends data to overseas servers. Configuration is read
from environment variables only (`DATABASE_URL`, `TEST_ADMIN_DATABASE_URL`).

## What is inside

| Path | Content |
|---|---|
| `channel_referral/models/base.py` | `UnifiedColumnsMixin`: the unified columns `id` (UUID), `org_id`, `site_id`, `created_at`, `created_by`, `updated_at`, `deleted_at` (soft delete) |
| `channel_referral/models/enums.py` | single source of truth for all six native enum types (migration imports the same objects) |
| `channel_referral/models/__init__.py` | the three ORM models |
| `channel_referral/models/declarative.py` | Declarative base with deterministic constraint naming |
| `channel_referral/schemas.py` | Pydantic Create/Read schemas mirroring every model column |
| `channel_referral/crypto_stub.py` | encryption interface stub (real crypto belongs to the security ticket) |
| `migrations/versions/0001_channel_referral.py` | Alembic migration, upgrade + mirror-image downgrade |
| `scripts/seed.py` | fictional seed: 3 channel partners, 5 referrers |
| `tests/` | migration round-trip, uniqueness/CHECK tests, schema mirror tests, seed tests |
| `verification_log.md` | real commands + raw outputs from the verification run |

## Integrity rules (database layer — raw SQL cannot dodge them)

1. One non-deleted channel partner per (org_id, uscc): partial unique index
   `uq_channel_partners_org_uscc_active` on `(org_id, uscc) WHERE deleted_at IS NULL`.
   Edge cases covered by tests: same uscc in a different org is legal; a
   soft-deleted record frees the uscc for re-onboarding; NULL uscc (individual
   brokers) is exempt by PostgreSQL NULL semantics.
2. `referrer_type='member'` requires `member_id`: table CHECK constraint
   `ck_referrers_member_referrer_requires_member_id`
   (`referrer_type <> 'member' OR member_id IS NOT NULL`). Insertion of an
   orphan member referrer fails even via raw SQL.
3. One default payee account per payee: partial unique index
   `uq_payee_accounts_default_per_payee` on `(payee_type, payee_id)
   WHERE is_default AND deleted_at IS NULL` (polymorphic, soft-delete aware).

## Encryption call points (stub)

Encrypted columns are stored as PostgreSQL `bytea`:
`channel_partners.contact_phone_enc`, `referrers.phone_enc`,
`payee_accounts.account_no_enc`, `payee_accounts.id_no_enc`.
`channel_referral/crypto_stub.py` defines `encrypt()` / `decrypt()` — currently
identity stubs. The real implementation belongs to the security ticket of this
module; only the bodies of those two functions change, no call site moves.
`referrers.phone_hash` is a plain SHA-256 digest of the raw phone for lookup
without decryption (a regular index backs the lookup; enforcing uniqueness on
it is left to the module's anti-fraud ticket).

## Integration points (stubbed dependencies)

| Dependency | Order ref | Stub shape | Swap point |
|---|---|---|---|
| S2-IAM (identity, roles, data scoping) | S2-IAM (order dependency) | `org_id` / `site_id` / `created_by` / `owner_staff_id` / `member_id` are plain UUID columns, no foreign keys | that ticket adds its FKs and scoping enforcement |
| Security ticket (encryption) | module security ticket | `crypto_stub.encrypt/decrypt` identity stubs | replace the two function bodies |
| Members table | referrers.member_id | plain UUID, no FK | member-module ticket adds FK |

## 口径说明 (choices where the ticket text is silent)

- `created_by` is nullable until S2-IAM lands (identity is its domain).
- `agreement_file_key` stores an object-store key only; actual file storage is
  out of scope (excluded per the scope statement).
- Seed writes exactly what the ticket requires: 3 channel partners, 5
  referrers; payee accounts are created by the settlement tickets downstream.

## Running

```bash
python -m venv .venv
source .venv/bin/activate            # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements.txt
export DATABASE_URL="postgresql+psycopg2://<user>:<password>@<db_host>:5432/<db_name>"
alembic upgrade head
python scripts/seed.py
pytest tests -v
```

`alembic.ini` and `migrations/env.py` read `DATABASE_URL` from the
environment; no credentials are stored in this repository.

The test suite creates a disposable PostgreSQL database per session
(`ch_ref_test_<hex>`), runs `alembic upgrade head` into it, and drops it
afterwards. Point the fixture at your PostgreSQL 16 instance with
`TEST_ADMIN_DATABASE_URL` (full admin URL; its credentials/hosts are reused
for the scratch database), or with `TEST_PG_HOST` / `TEST_PG_PORT` for the
common `postgres@host:port` trust-auth layout.

## Acceptance criteria map

| # | Criterion | Where |
|---|---|---|
| 1 | alembic upgrade / downgrade round-trip successful, alembic check zero drift | `tests/test_migrations.py::test_upgrade_downgrade_roundtrip`, `::test_alembic_check_zero_drift_after_seeding`; CLI run in `verification_log.md` |
| 2 | Under the same org, the same uscc can only have one non-deleted channel party (unique constraint test) | partial unique index + `tests/test_constraints.py::test_uscc_unique_within_same_org` (+ org-scope and soft-delete edge cases) |
| 3 | Insertion fails when referrer_type=member and member_id is empty (tested) | CHECK constraint + `tests/test_constraints.py::test_member_referrer_requires_member_id_raw_sql` (raw SQL path) |
| 4 | All seed data uses fictional company names, person names, and phone numbers, as stated in the README | this README (statement above) + `scripts/seed.py` (all-fabricated constants) + `tests/test_seed.py` |
