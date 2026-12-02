# Verification Log — Channel & Referral data model

All commands below were run for real. Environment (unchanged across the run):

```
OS:        Windows Server 2025 (win32, Git Bash)
Python:    3.13.14 (venv: D:/tmp/delivery-venvs/2859)
PostgreSQL 16.9, compiled by Visual C++ build 1943, 64-bit
           (local loopback instance, port 5433, trust auth)
sqlalchemy 2.1.9 | alembic 1.20.1 | pydantic 2.14.4 | psycopg2 2.9.13
```

In the commands below, `$DBHOST` is the loopback address of the local
PostgreSQL instance the run targeted.

## 1. CLI round-trip: upgrade -> seed -> check -> downgrade -> upgrade -> check

```bash
export DATABASE_URL="postgresql+psycopg2://postgres@$DBHOST:5433/clawhunt_2859_verify"
python -m alembic upgrade head          # [1]
python scripts/seed.py                  # [2]
python -m alembic check                 # [3]
python -m alembic downgrade base        # [4]
python -m alembic upgrade head          # [5]
python -m alembic check                 # [6]
```

Raw outputs (verbatim):

```
=== [1] alembic upgrade head ===
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 0001_channel_referral, create channel/referral/payee tables (S6-REF-001 identity layer)
=== [2] seed ===
seed done: channel_partners=3, referrers=5
=== [3] alembic check ===
No new upgrade operations detected.
=== [4] alembic downgrade base ===
INFO  [alembic.runtime.migration] Running downgrade 0001_channel_referral -> , create channel/referral/payee tables (S6-REF-001 identity layer)
=== [5] alembic upgrade head ===
INFO  [alembic.runtime.migration] Running upgrade  -> 0001_channel_referral, create channel/referral/payee tables (S6-REF-001 identity layer)
=== [6] alembic check after roundtrip ===
No new upgrade operations detected.
```

(The migration revision docstring is shared by both directions, which is why
the INFO line carries the same description on downgrade; the direction is the
`Running downgrade` verb.)

## 2. pytest (full suite, disposable PostgreSQL 16 database per session)

Each test file that commits real rows (`test_seed.py`) runs against its own
function-scoped disposable database, so any subset of the suite runs green in
isolation (verified: `pytest tests/test_constraints.py tests/test_seed.py
tests/test_schemas.py -q` → `18 passed`).

```bash
python -m pytest tests -v
```

Raw output (verbatim, tail):

```
configfile: pytest.ini
collecting ... collected 21 items

tests/test_constraints.py::test_uscc_unique_within_same_org PASSED       [  4%]
tests/test_constraints.py::test_uscc_unique_scoped_to_org PASSED         [  9%]
tests/test_constraints.py::test_uscc_freed_after_soft_delete PASSED      [ 14%]
tests/test_constraints.py::test_member_referrer_requires_member_id_raw_sql PASSED [ 19%]
tests/test_constraints.py::test_external_referrer_without_member_id_ok PASSED [ 23%]
tests/test_constraints.py::test_payee_default_unique_per_payee PASSED    [ 28%]
tests/test_constraints.py::test_payee_default_only_one_nondefault_extra_ok PASSED [ 33%]
tests/test_migrations.py::test_upgrade_downgrade_roundtrip PASSED        [ 38%]
tests/test_migrations.py::test_downgrade_removes_all_tables_and_indexes PASSED [ 42%]
tests/test_migrations.py::test_alembic_check_zero_drift_after_seeding PASSED [ 47%]
tests/test_schemas.py::test_read_schemas_mirror_every_model_column PASSED [ 52%]
tests/test_schemas.py::test_create_schemas_cover_all_client_writable_fields PASSED [ 57%]
tests/test_schemas.py::test_enum_literals_match_enum_values_exactly PASSED [ 61%]
tests/test_schemas.py::test_sample_payloads_validate PASSED              [ 66%]
tests/test_schemas.py::test_invalid_values_rejected PASSED               [ 71%]
tests/test_schemas.py::test_member_referrer_create_requires_member_id PASSED [ 76%]
tests/test_seed.py::test_seed_inserts_3_channel_partners_5_referrers PASSED [ 80%]
tests/test_seed.py::test_seed_referrer_type_split PASSED                 [ 85%]
tests/test_seed.py::test_seed_referrer_data_complete PASSED              [ 90%]
tests/test_seed.py::test_seed_channel_partner_statuses_are_canonical PASSED [ 95%]
tests/test_seed.py::test_seed_idempotent PASSED                          [100%]

======================= 21 passed, 2 warnings in 16.45s =======================
```

The two warnings are SQLAlchemy teardown notices from tests that intentionally
drive sessions into `IntegrityError` (AC-2/AC-3 negative paths); they do not
affect the pass/fail results.

## 3. Constraint-level proof (selected, from the same run)

- `test_uscc_unique_within_same_org`: second `flush()` of a same-org/same-uscc
  channel partner raises `IntegrityError` (unique violation on
  `uq_channel_partners_org_uscc_active`).
- `test_member_referrer_requires_member_id_raw_sql`: a raw
  `INSERT INTO referrers (... 'member', NULL ...)` executed with
  `engine.begin()` raises `IntegrityError` — the CHECK constraint
  `ck_referrers_member_referrer_requires_member_id` rejects it below ORM level.
- `test_uscc_freed_after_soft_delete`: after
  `UPDATE channel_partners SET deleted_at = now() WHERE uscc = ...`, re-onboarding
  the same uscc in the same org succeeds and exactly one non-deleted row exists.
