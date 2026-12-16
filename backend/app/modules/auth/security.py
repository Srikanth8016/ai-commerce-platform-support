"""Argon2id password hashing, password policy, JWT access tokens, and refresh token hashing."""

import hashlib
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from jwt import InvalidTokenError

from app.core.config import Settings
from app.core.exceptions import ConfigurationError, UnauthorizedError

_PASSWORD_HASHER = PasswordHasher(type=Type.ID)

_COMMON_WEAK_PASSWORDS = frozenset(
    {
        "password",
        "password123",
        "password123!",
        "admin123456",
        "qwerty12345",
        "letmein1234",
        "welcome1234",
        "1234567890",
        "changeme123!",
    }
)
_COMMON_SUBSTRINGS = ("password", "123456", "qwerty")

_UPPER_RE = re.compile(r"[A-Z]")
_LOWER_RE = re.compile(r"[a-z]")
_DIGIT_RE = re.compile(r"\d")
_SPECIAL_RE = re.compile(r"[^A-Za-z0-9\s]")


@dataclass(frozen=True, slots=True)
class AccessTokenPayload:
    """Validated claims extracted from a JWT access token."""

    user_id: uuid.UUID
    jti: uuid.UUID
    roles: tuple[str, ...]
    issued_at: datetime
    expires_at: datetime


def validate_password_strength(password: str) -> str:
    """Enforce minimum password complexity and reject common weak passwords."""
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters long.")
    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    if not _UPPER_RE.search(password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not _LOWER_RE.search(password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not _DIGIT_RE.search(password):
        raise ValueError("Password must include at least one digit.")
    if not _SPECIAL_RE.search(password):
        raise ValueError("Password must include at least one special character.")

    lowered = password.lower()
    if lowered in _COMMON_WEAK_PASSWORDS or any(sub in lowered for sub in _COMMON_SUBSTRINGS):
        raise ValueError("Password is too common or predictable.")
    return password


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using Argon2id."""
    return str(_PASSWORD_HASHER.hash(plain_password))


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain-text password against an Argon2id hash."""
    try:
        return bool(_PASSWORD_HASHER.verify(password_hash, plain_password))
    except (VerifyMismatchError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """Check whether an existing Argon2id hash should be upgraded."""
    return bool(_PASSWORD_HASHER.check_needs_rehash(password_hash))


def generate_refresh_token() -> str:
    """Generate a cryptographically secure random opaque refresh token."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of a refresh token for database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _require_signing_secret(settings: Settings) -> str:
    if settings.SECRET_KEY is None or not settings.SECRET_KEY.get_secret_value().strip():
        raise ConfigurationError("SECRET_KEY must be configured for JWT operations.")
    return settings.SECRET_KEY.get_secret_value()


def create_access_token(
    *,
    user_id: uuid.UUID,
    roles: list[str],
    settings: Settings,
    expires_delta: timedelta | None = None,
) -> tuple[str, uuid.UUID, int]:
    """Create a signed short-lived JWT access token.

    Returns (encoded_jwt, jti, expires_in_seconds).
    """
    secret = _require_signing_secret(settings)
    now = datetime.now(UTC)
    lifetime = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expires_at = now + lifetime
    jti = uuid.uuid4()

    claims: dict[str, object] = {
        "sub": str(user_id),
        "jti": str(jti),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "token_type": "access",
        "roles": roles,
    }
    encoded = jwt.encode(claims, secret, algorithm=settings.JWT_ALGORITHM)
    return encoded, jti, max(1, int(lifetime.total_seconds()))


def decode_access_token(token: str, settings: Settings) -> AccessTokenPayload:
    """Decode and validate a JWT access token, enforcing issuer, audience, and purpose."""
    secret = _require_signing_secret(settings)
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.JWT_ISSUER,
            audience=settings.JWT_AUDIENCE,
            options={"require": ["exp", "iat", "sub", "jti", "iss", "aud"]},
        )
    except InvalidTokenError as exc:
        raise UnauthorizedError("Invalid or expired access token.") from exc

    if payload.get("token_type") != "access":
        raise UnauthorizedError("Invalid token purpose.")

    try:
        user_id = uuid.UUID(str(payload["sub"]))
        jti = uuid.UUID(str(payload["jti"]))
        issued_at = datetime.fromtimestamp(int(payload["iat"]), tz=UTC)
        expires_at = datetime.fromtimestamp(int(payload["exp"]), tz=UTC)
    except (KeyError, TypeError, ValueError) as exc:
        raise UnauthorizedError("Malformed access token claims.") from exc

    raw_roles = payload.get("roles", [])
    roles = tuple(str(r) for r in raw_roles) if isinstance(raw_roles, list) else ()
    return AccessTokenPayload(
        user_id=user_id,
        jti=jti,
        roles=roles,
        issued_at=issued_at,
        expires_at=expires_at,
    )
