"""Async SQLAlchemy repository for hashed refresh tokens."""

import uuid
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import CursorResult, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import RefreshToken


class RefreshTokenRepository:
    """Database access operations for RefreshToken rotation and revocation."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        token_hash: str,
        jti: uuid.UUID,
        family_id: uuid.UUID,
        expires_at: datetime,
    ) -> RefreshToken:
        """Persist a new hashed refresh token."""
        record = RefreshToken(
            user_id=user_id,
            token_hash=token_hash,
            jti=jti,
            family_id=family_id,
            expires_at=expires_at,
        )
        self._session.add(record)
        await self._session.flush()
        return record

    async def get_by_token_hash(self, token_hash: str) -> RefreshToken | None:
        """Look up a refresh token by its SHA-256 hash."""
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def mark_rotated(
        self,
        token: RefreshToken,
        *,
        replaced_by_token_id: uuid.UUID,
        revoked_at: datetime | None = None,
    ) -> None:
        """Mark an existing refresh token as rotated and link its replacement."""
        token.revoked_at = revoked_at or datetime.now(UTC)
        token.replaced_by_token_id = replaced_by_token_id
        await self._session.flush()

    async def revoke_token(
        self,
        token: RefreshToken,
        *,
        revoked_at: datetime | None = None,
    ) -> None:
        """Revoke a single refresh token if not already revoked."""
        if token.revoked_at is None:
            token.revoked_at = revoked_at or datetime.now(UTC)
            await self._session.flush()

    async def revoke_family(
        self,
        family_id: uuid.UUID,
        *,
        revoked_at: datetime | None = None,
    ) -> int:
        """Revoke all active tokens belonging to a rotation family."""
        now = revoked_at or datetime.now(UTC)
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        result = cast(CursorResult[Any], await self._session.execute(stmt))
        return int(result.rowcount or 0)

    async def revoke_all_for_user(
        self,
        user_id: uuid.UUID,
        *,
        revoked_at: datetime | None = None,
    ) -> int:
        """Revoke all active refresh tokens belonging to a user."""
        now = revoked_at or datetime.now(UTC)
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        result = cast(CursorResult[Any], await self._session.execute(stmt))
        return int(result.rowcount or 0)
