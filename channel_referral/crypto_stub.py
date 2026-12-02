"""Encryption interface stub (ticket 【S6-REF-001】 calls the interface first).

The real encrypt/decrypt implementation belongs to the security ticket of the
Channel & Referral Settlement module. Until that ticket lands, this stub keeps
the storage format honest (``bytea`` columns) while making the swap-in point
explicit. Call points, by column:

- channel_partners.contact_phone_enc  <- encrypt() on write, decrypt() on read
- referrers.phone_enc                 <- encrypt() on write, decrypt() on read
- referrers.phone_hash                <- phone_hash() on write (lookup index)
- payee_accounts.account_no_enc       <- encrypt() on write, decrypt() on read
- payee_accounts.id_no_enc            <- encrypt() on write, decrypt() on read
"""

import hashlib


def encrypt(plaintext: str) -> bytes:
    """STUB: returns the UTF-8 bytes of *plaintext* unchanged.

    Replace the body with the real implementation when the security ticket
    lands; no call site needs to change.
    """
    return plaintext.encode("utf-8")


def decrypt(ciphertext: bytes) -> str:
    """STUB: returns the UTF-8 decoding of *ciphertext* unchanged."""
    return ciphertext.decode("utf-8")


def phone_hash(phone: str) -> str:
    """Deterministic SHA-256 hex digest of a phone number (lookup key).

    This part is final, not stubbed: the hash is a plain digest of the raw
    phone and never carries the key material of the real encryption.
    """
    return hashlib.sha256(phone.encode("utf-8")).hexdigest()
