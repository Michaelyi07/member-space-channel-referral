"""Channel & Referral identity layer (S6-REF-001).

Tables: channel_partners, referrers, payee_accounts.
All business tables carry the unified columns (UUID id, org_id, site_id,
created_at, created_by, updated_at, deleted_at) via UnifiedColumnsMixin.
"""

__all__ = ["models", "schemas", "crypto_stub"]
