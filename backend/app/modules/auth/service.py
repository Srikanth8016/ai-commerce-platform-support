"""Authentication and user profile business service."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import (
    BadRequestError,
    ConfigurationError,
    ConflictError,
    UnauthorizedError,
)
from app.core.logging import get_logger
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    LoginRequest,
    RegisterRequest,
    TokenPairResponse,
    UpdateProfileRequest,
    UserProfileResponse,
)
from app.modules.auth.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    password_needs_rehash,
    verify_password,
)
from app.modules.users.constants import RoleName
from app.modules.users.models import AccountStatus, User, UserAccountStatusHistory
from app.modules.users.repository import UserRepository

logger = get_logger(__name__)

# Precomputed dummy Argon2id hash used to equalize timing when a login email does not exist.
_DUMMY_ARGON2_HASH = hash_password("Dummy!Timing#Guard2026")


def _to_user_profile(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        phone_number=user.phone_number,
        is_active=user.is_active,
        is_verified=user.is_verified,
        roles=user.role_names,
        permissions=user.permission_names,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class AuthService:
    """Orchestrates registration, authentication, JWT issuance, rotation, and revocation."""

    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._tokens = RefreshTokenRepository(session)

    async def register_user(self, payload: RegisterRequest) -> UserProfileResponse:
        """Register a new customer account with Argon2id password hashing."""
        existing = await self._users.get_by_email(payload.email)
        if existing is not None:
            raise ConflictError("An account with this email already exists.")

        customer_role = await self._users.get_role_by_name(RoleName.CUSTOMER)
        if customer_role is None:
            raise ConfigurationError(
                "Default 'customer' role is missing. Run database migrations first."
            )

        user = await self._users.create_user(
            email=payload.email,
            password_hash=hash_password(payload.password),
            first_name=payload.first_name,
            last_name=payload.last_name,
            phone_number=payload.phone_number,
            is_active=True,
            is_verified=False,
        )
        await self._users.assign_role(user.id, customer_role.id)

        hydrated = await self._users.get_by_id(user.id)
        if hydrated is None:
            raise ConfigurationError("Newly created user could not be loaded.")

        logger.info("user_registered", user_id=str(hydrated.id))
        return _to_user_profile(hydrated)

    async def authenticate_user(self, payload: LoginRequest) -> TokenPairResponse:
        """Authenticate user credentials and issue a new access/refresh token pair."""
        user = await self._users.get_by_email(payload.email)
        if user is None:
            verify_password(payload.password, _DUMMY_ARGON2_HASH)
            raise UnauthorizedError("Invalid email or password.")

        if not verify_password(payload.password, user.password_hash):
            logger.warning("login_failed_invalid_credentials", user_id=str(user.id))
            raise UnauthorizedError("Invalid email or password.")

        if not user.is_active:
            logger.warning("login_failed_inactive_user", user_id=str(user.id))
            raise UnauthorizedError("User account is inactive.")

        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(payload.password)
            await self._session.flush()

        access_token, _jti, expires_in = self.create_access_token(user)
        raw_refresh = await self.create_refresh_token(user_id=user.id)

        logger.info("user_authenticated", user_id=str(user.id))
        return TokenPairResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in=expires_in,
        )

    def create_access_token(self, user: User) -> tuple[str, uuid.UUID, int]:
        """Create a short-lived JWT access token for an authenticated user."""
        return create_access_token(
            user_id=user.id,
            roles=user.role_names,
            settings=self._settings,
        )

    async def create_refresh_token(
        self,
        *,
        user_id: uuid.UUID,
        family_id: uuid.UUID | None = None,
    ) -> str:
        """Create and persist a hashed long-lived refresh token."""
        raw_token = generate_refresh_token()
        token_hash = hash_refresh_token(raw_token)
        jti = uuid.uuid4()
        resolved_family = family_id or uuid.uuid4()
        expires_at = datetime.now(UTC) + timedelta(
            days=self._settings.REFRESH_TOKEN_EXPIRE_DAYS
        )

        await self._tokens.create(
            user_id=user_id,
            token_hash=token_hash,
            jti=jti,
            family_id=resolved_family,
            expires_at=expires_at,
        )
        return raw_token

    async def rotate_refresh_token(self, raw_refresh_token: str) -> TokenPairResponse:
        """Validate and rotate a refresh token, revoking the family on reuse."""
        token_hash = hash_refresh_token(raw_refresh_token)
        existing = await self._tokens.get_by_token_hash(token_hash)
        if existing is None:
            raise UnauthorizedError("Invalid refresh token.")

        now = datetime.now(UTC)
        if existing.revoked_at is not None or existing.replaced_by_token_id is not None:
            revoked_count = await self._tokens.revoke_family(
                existing.family_id,
                revoked_at=now,
            )
            await self._session.commit()
            logger.warning(
                "refresh_token_reuse_detected",
                user_id=str(existing.user_id),
                family_id=str(existing.family_id),
                revoked_count=revoked_count,
            )
            raise UnauthorizedError("Refresh token reuse detected. Session revoked.")

        if _ensure_utc(existing.expires_at) <= now:
            await self._tokens.revoke_token(existing, revoked_at=now)
            await self._session.commit()
            raise UnauthorizedError("Refresh token has expired.")

        user = await self._users.get_by_id(existing.user_id)
        if user is None or not user.is_active:
            await self._tokens.revoke_family(existing.family_id, revoked_at=now)
            await self._session.commit()
            raise UnauthorizedError("User account is inactive or unavailable.")

        new_raw_refresh = generate_refresh_token()
        new_hash = hash_refresh_token(new_raw_refresh)
        new_record = await self._tokens.create(
            user_id=user.id,
            token_hash=new_hash,
            jti=uuid.uuid4(),
            family_id=existing.family_id,
            expires_at=now + timedelta(days=self._settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        await self._tokens.mark_rotated(
            existing,
            replaced_by_token_id=new_record.id,
            revoked_at=now,
        )

        access_token, _jti, expires_in = self.create_access_token(user)
        logger.info("refresh_token_rotated", user_id=str(user.id))
        return TokenPairResponse(
            access_token=access_token,
            refresh_token=new_raw_refresh,
            expires_in=expires_in,
        )

    async def revoke_refresh_token(self, raw_refresh_token: str) -> None:
        """Revoke a specific refresh token during logout."""
        token_hash = hash_refresh_token(raw_refresh_token)
        existing = await self._tokens.get_by_token_hash(token_hash)
        if existing is not None:
            await self._tokens.revoke_token(existing)
            logger.info("refresh_token_revoked", user_id=str(existing.user_id))

    async def revoke_all_user_tokens(self, user_id: uuid.UUID) -> int:
        """Revoke all active refresh tokens belonging to the given user."""
        count = await self._tokens.revoke_all_for_user(user_id)
        logger.info("all_user_tokens_revoked", user_id=str(user_id), count=count)
        return count

    async def get_current_user(self, access_token: str) -> User:
        """Validate a JWT access token and return the active hydrated User."""
        claims = decode_access_token(access_token, self._settings)
        user = await self._users.get_by_id(claims.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Authenticated user is inactive or does not exist.")
        return user

    async def update_profile(
        self,
        user: User,
        payload: UpdateProfileRequest,
    ) -> UserProfileResponse:
        """Update permitted profile fields on the authenticated user."""
        fields_set = payload.model_fields_set
        updated = await self._users.update_profile(
            user,
            first_name=payload.first_name if "first_name" in fields_set else None,
            last_name=payload.last_name if "last_name" in fields_set else None,
            phone_number=payload.phone_number if "phone_number" in fields_set else None,
            update_phone="phone_number" in fields_set,
        )
        logger.info("user_profile_updated", user_id=str(updated.id))
        return _to_user_profile(updated)

    async def change_password(
        self,
        user: User,
        payload: ChangePasswordRequest,
    ) -> None:
        """Verify current password, update password hash, and revoke refresh tokens."""
        if not verify_password(payload.current_password, user.password_hash):
            raise UnauthorizedError("Current password is incorrect.")
        if payload.current_password == payload.new_password:
            raise BadRequestError(
                "New password must differ from your current password."
            )

        user.password_hash = hash_password(payload.new_password)
        await self._session.flush()
        await self._tokens.revoke_all_for_user(user.id)
        logger.info("user_password_changed", user_id=str(user.id))

    async def delete_account(
        self,
        user: User,
        payload: DeleteAccountRequest,
    ) -> None:
        """Deactivate and anonymize the authenticated user after password check."""
        if not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Password confirmation is incorrect.")

        prev_status = getattr(user, "account_status", AccountStatus.ACTIVE.value)
        now = datetime.now(UTC)
        user.is_active = False
        user.is_verified = False
        user.account_status = AccountStatus.DEACTIVATED.value
        user.status_reason = "Self-service account deactivation"
        user.status_changed_at = now
        user.status_changed_by = user.id
        user.email = f"deleted-{user.id}@deleted.local"
        user.first_name = "Deleted"
        user.last_name = "User"
        user.phone_number = None
        self._session.add(
            UserAccountStatusHistory(
                user_id=user.id,
                previous_status=prev_status,
                new_status=AccountStatus.DEACTIVATED.value,
                reason="Self-service account deactivation",
                changed_by=user.id,
            )
        )
        await self._session.flush()
        await self._tokens.revoke_all_for_user(user.id)
        logger.info("user_account_deleted", user_id=str(user.id))

    @staticmethod
    def to_profile_response(user: User) -> UserProfileResponse:
        """Convert a User ORM object into a safe public UserProfileResponse."""
        return _to_user_profile(user)

    @staticmethod
    def verify_email_placeholder() -> str:
        """Placeholder for email verification workflow (no email provider wired yet)."""
        return (
            "If an eligible account exists, verification instructions would be "
            "dispatched when email delivery is configured."
        )
