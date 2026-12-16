"""FastAPI dependencies for Bearer JWT authentication and RBAC authorization."""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db_session
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.modules.auth.service import AuthService
from app.modules.users.models import User

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="JWT Bearer access token obtained from POST /api/v1/auth/login",
)


def get_request_settings(request: Request) -> Settings:
    """Return active Settings from app state, falling back to cached settings."""
    app_settings = getattr(request.app.state, "settings", None)
    if isinstance(app_settings, Settings):
        return app_settings
    return get_settings()


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_request_settings)],
) -> AuthService:
    """Provide an AuthService bound to the current request database session."""
    return AuthService(session=session, settings=settings)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Authenticate Bearer JWT and return the active User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication credentials were not provided.")
    return await auth_service.get_current_user(credentials.credentials)


async def get_optional_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> User | None:
    """Return authenticated User when Bearer token is supplied, or None for anonymous."""
    if credentials is None:
        return None
    if credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Invalid authentication scheme.")
    return await auth_service.get_current_user(credentials.credentials)


async def require_authenticated_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Ensure the request has an active authenticated user."""
    if not current_user.is_active:
        raise UnauthorizedError("User account is inactive.")
    return current_user


def require_roles(
    *allowed_roles: str,
) -> Callable[[User], Coroutine[Any, Any, User]]:
    """Require the authenticated user to hold at least one of the allowed roles."""
    allowed = set(allowed_roles)

    async def _role_dependency(
        current_user: Annotated[User, Depends(require_authenticated_user)],
    ) -> User:
        user_roles = set(current_user.role_names)
        if not user_roles.intersection(allowed):
            raise ForbiddenError("Insufficient role privileges for this operation.")
        return current_user

    return _role_dependency


def require_permissions(
    *required_permissions: str,
) -> Callable[[User], Coroutine[Any, Any, User]]:
    """Require the authenticated user to hold all specified permissions."""
    required = set(required_permissions)

    async def _permission_dependency(
        current_user: Annotated[User, Depends(require_authenticated_user)],
    ) -> User:
        user_perms = set(current_user.permission_names)
        if not required.issubset(user_perms):
            raise ForbiddenError("Insufficient permissions for this operation.")
        return current_user

    return _permission_dependency
