"""Async SQLAlchemy repository for users, roles, and permissions."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.users.models import Role, RolePermission, User, UserRole


class UserRepository:
    """Database access operations for User and RBAC entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Fetch a user by UUID with roles and permissions eager-loaded."""
        stmt = (
            select(User)
            .where(User.id == user_id)
            .options(
                selectinload(User.user_roles)
                .selectinload(UserRole.role)
                .selectinload(Role.role_permissions)
                .selectinload(RolePermission.permission)
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        """Fetch a user by normalized email with roles and permissions eager-loaded."""
        normalized = email.strip().lower()
        stmt = (
            select(User)
            .where(User.email == normalized)
            .options(
                selectinload(User.user_roles)
                .selectinload(UserRole.role)
                .selectinload(Role.role_permissions)
                .selectinload(RolePermission.permission)
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_role_by_name(self, name: str) -> Role | None:
        """Fetch an RBAC role by unique name."""
        stmt = select(Role).where(Role.name == name)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_user(
        self,
        *,
        email: str,
        password_hash: str,
        first_name: str,
        last_name: str,
        phone_number: str | None = None,
        is_active: bool = True,
        is_verified: bool = False,
    ) -> User:
        """Persist a new User record and flush to obtain its generated ID."""
        user = User(
            email=email.strip().lower(),
            password_hash=password_hash,
            first_name=first_name.strip(),
            last_name=last_name.strip(),
            phone_number=phone_number.strip() if phone_number else None,
            is_active=is_active,
            is_verified=is_verified,
        )
        self._session.add(user)
        await self._session.flush()
        return user

    async def assign_role(self, user_id: uuid.UUID, role_id: uuid.UUID) -> None:
        """Assign an RBAC role to a user if not already assigned."""
        existing_stmt = select(UserRole).where(
            UserRole.user_id == user_id,
            UserRole.role_id == role_id,
        )
        existing = await self._session.execute(existing_stmt)
        if existing.scalar_one_or_none() is None:
            self._session.add(UserRole(user_id=user_id, role_id=role_id))
            await self._session.flush()

    async def update_profile(
        self,
        user: User,
        *,
        first_name: str | None = None,
        last_name: str | None = None,
        phone_number: str | None = None,
        update_phone: bool = False,
    ) -> User:
        """Update permitted profile fields on an existing User."""
        if first_name is not None:
            user.first_name = first_name.strip()
        if last_name is not None:
            user.last_name = last_name.strip()
        if update_phone:
            user.phone_number = phone_number.strip() if phone_number else None
        await self._session.flush()
        await self._session.refresh(user)
        return user
