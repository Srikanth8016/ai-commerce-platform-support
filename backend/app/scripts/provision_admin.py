"""Idempotent CLI script for provisioning an initial administrator account.

Usage (from backend/):
    ./.venv/bin/python -m app.scripts.provision_admin

Reads ADMIN_EMAIL, ADMIN_FIRST_NAME, ADMIN_LAST_NAME, and ADMIN_PASSWORD from
environment variables, or prompts interactively if omitted.
"""

import asyncio
import getpass
import os

from pydantic import EmailStr, TypeAdapter

from app.core.config import get_settings
from app.core.database import DatabaseManager
from app.core.exceptions import ConfigurationError
from app.modules.auth.security import hash_password, validate_password_strength
from app.modules.users.constants import RoleName
from app.modules.users.repository import UserRepository

_EMAIL_ADAPTER = TypeAdapter(EmailStr)


def _read_non_empty(env_name: str, prompt_label: str) -> str:
    value = os.environ.get(env_name, "").strip()
    if not value:
        value = input(f"{prompt_label}: ").strip()
    if not value:
        raise ValueError(f"{prompt_label} cannot be empty.")
    return value


def _read_password() -> str:
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not password:
        password = getpass.getpass("Admin password: ")
        confirm = getpass.getpass("Confirm admin password: ")
        if password != confirm:
            raise ValueError("Passwords do not match.")
    return validate_password_strength(password)


async def provision_admin(
    *,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
) -> str:
    """Create or update an admin user idempotently and ensure admin role assignment."""
    validated_email = str(_EMAIL_ADAPTER.validate_python(email)).strip().lower()
    validate_password_strength(password)

    settings = get_settings()
    manager = DatabaseManager()
    manager.init(settings)

    try:
        async with manager.session() as session:
            repo = UserRepository(session)
            admin_role = await repo.get_role_by_name(RoleName.ADMIN)
            if admin_role is None:
                raise ConfigurationError(
                    "Role 'admin' not found. Run 'alembic upgrade head' before provisioning."
                )

            existing = await repo.get_by_email(validated_email)
            if existing is None:
                user = await repo.create_user(
                    email=validated_email,
                    password_hash=hash_password(password),
                    first_name=first_name,
                    last_name=last_name,
                    is_active=True,
                    is_verified=True,
                )
                await repo.assign_role(user.id, admin_role.id)
                return f"Created admin user {validated_email} ({user.id})."

            existing.password_hash = hash_password(password)
            existing.first_name = first_name.strip()
            existing.last_name = last_name.strip()
            existing.is_active = True
            existing.is_verified = True
            await session.flush()
            await repo.assign_role(existing.id, admin_role.id)
            return f"Updated existing admin user {validated_email} ({existing.id})."
    finally:
        await manager.close()


def main() -> None:
    """CLI entrypoint for manual admin provisioning."""
    email = _read_non_empty("ADMIN_EMAIL", "Admin email")
    first_name = _read_non_empty("ADMIN_FIRST_NAME", "Admin first name")
    last_name = _read_non_empty("ADMIN_LAST_NAME", "Admin last name")
    password = _read_password()

    result = asyncio.run(
        provision_admin(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
        )
    )
    print(result)


if __name__ == "__main__":
    main()
