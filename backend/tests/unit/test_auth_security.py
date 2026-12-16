"""Unit tests for Argon2id password hashing, password policy, JWT, and token hashing."""

import uuid
from datetime import timedelta

import jwt
import pytest

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError
from app.modules.auth.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    validate_password_strength,
    verify_password,
)


def test_argon2id_hashing_and_verification() -> None:
    """Verify Argon2id hash prefix, salting, and password verification."""
    pw = "Str0ng!Commerce#2026"
    hashed_1 = hash_password(pw)
    hashed_2 = hash_password(pw)

    assert hashed_1.startswith("$argon2id$")
    assert hashed_1 != hashed_2
    assert verify_password(pw, hashed_1) is True
    assert verify_password("Wrong!Password#1", hashed_1) is False
    assert verify_password(pw, "not-a-valid-hash") is False


@pytest.mark.parametrize(
    "weak_pw",
    [
        "Short1!",
        "alllowercase123!",
        "ALLUPPERCASE123!",
        "NoDigitsHere!!",
        "NoSpecialChar123",
        "MyPassword123!",
        "123456Abc!",
    ],
)
def test_password_strength_policy_rejects_weak_passwords(weak_pw: str) -> None:
    """Verify weak or common passwords are rejected."""
    with pytest.raises(ValueError):
        validate_password_strength(weak_pw)


def test_jwt_access_token_creation_and_validation(test_settings: Settings) -> None:
    """Verify JWT access token claims and round-trip decoding."""
    user_id = uuid.uuid4()
    token, jti, expires_in = create_access_token(
        user_id=user_id,
        roles=["customer"],
        settings=test_settings,
    )

    assert expires_in == test_settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    decoded = decode_access_token(token, test_settings)
    assert decoded.user_id == user_id
    assert decoded.jti == jti
    assert decoded.roles == ("customer",)


def test_jwt_rejects_expired_token(test_settings: Settings) -> None:
    """Verify expired access tokens raise UnauthorizedError."""
    token, _, _ = create_access_token(
        user_id=uuid.uuid4(),
        roles=["customer"],
        settings=test_settings,
        expires_delta=timedelta(seconds=-5),
    )

    with pytest.raises(UnauthorizedError, match="Invalid or expired"):
        decode_access_token(token, test_settings)


def test_jwt_validates_issuer_and_audience(test_settings: Settings) -> None:
    """Verify mismatched issuer or audience is rejected."""
    token, _, _ = create_access_token(
        user_id=uuid.uuid4(),
        roles=["customer"],
        settings=test_settings,
    )

    wrong_issuer = test_settings.model_copy(update={"JWT_ISSUER": "other-issuer"})
    with pytest.raises(UnauthorizedError):
        decode_access_token(token, wrong_issuer)

    wrong_aud = test_settings.model_copy(update={"JWT_AUDIENCE": "other-audience"})
    with pytest.raises(UnauthorizedError):
        decode_access_token(token, wrong_aud)


def test_jwt_rejects_invalid_signature_and_wrong_purpose(
    test_settings: Settings,
) -> None:
    """Verify tampered tokens and non-access token_type are rejected."""
    with pytest.raises(UnauthorizedError):
        decode_access_token("not.a.jwt", test_settings)

    assert test_settings.SECRET_KEY is not None
    wrong_type_token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "jti": str(uuid.uuid4()),
            "iat": 1_700_000_000,
            "exp": 9_999_999_999,
            "iss": test_settings.JWT_ISSUER,
            "aud": test_settings.JWT_AUDIENCE,
            "token_type": "refresh",
        },
        test_settings.SECRET_KEY.get_secret_value(),
        algorithm=test_settings.JWT_ALGORITHM,
    )
    with pytest.raises(UnauthorizedError, match="purpose"):
        decode_access_token(wrong_type_token, test_settings)


def test_refresh_token_generation_and_hashing() -> None:
    """Verify opaque refresh tokens are random and hashed deterministically."""
    raw_1 = generate_refresh_token()
    raw_2 = generate_refresh_token()

    assert raw_1 != raw_2
    assert len(raw_1) >= 40
    hash_1 = hash_refresh_token(raw_1)
    assert hash_1 == hash_refresh_token(raw_1)
    assert hash_1 != raw_1
    assert len(hash_1) == 64
