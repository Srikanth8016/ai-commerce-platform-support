"""Cryptographically secure guest cart token generation, hashing, and comparison."""

import hashlib
import hmac
import secrets

GUEST_CART_COOKIE_NAME = "ai_commerce_guest_cart"
GUEST_CART_HEADER_NAME = "X-Guest-Cart-Token"
GUEST_CART_TTL_DAYS = 14
CUSTOMER_CART_TTL_DAYS = 30


def generate_guest_token() -> str:
    """Generate a cryptographically secure random guest cart token."""
    return secrets.token_urlsafe(32)


def hash_guest_token(raw_token: str) -> str:
    """Hash a raw guest cart token with SHA-256 before database persistence."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_guest_token_hash(raw_token: str, stored_hash: str) -> bool:
    """Compare a raw guest token against a stored SHA-256 hash in constant time."""
    computed = hash_guest_token(raw_token)
    return hmac.compare_digest(computed, stored_hash)
