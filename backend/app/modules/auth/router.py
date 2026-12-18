"""Versioned HTTP endpoints for authentication, token lifecycle, profiles, and RBAC."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, status

from app.core.config import Settings
from app.core.redis import RedisManager, redis_manager
from app.modules.auth.dependencies import (
    get_auth_service,
    get_request_settings,
    require_authenticated_user,
    require_roles,
)
from app.modules.auth.rate_limit import enforce_login_rate_limit
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshTokenRequest,
    RegisterRequest,
    RoleAccessTestResponse,
    TokenPairResponse,
    UpdateProfileRequest,
    UserProfileResponse,
)
from app.modules.auth.service import AuthService
from app.modules.users.constants import RoleName
from app.modules.users.models import User

router = APIRouter(prefix="/auth", tags=["authentication"])

_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"description": "Missing, invalid, or expired authentication credentials"},
    403: {"description": "Authenticated user lacks required role or permission"},
    422: {"description": "Request validation error"},
}


def get_auth_redis_manager() -> RedisManager:
    """Dependency returning the RedisManager singleton for auth rate limiting."""
    return redis_manager


def _extract_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    if forwarded_for:
        return forwarded_for
    if request.client is not None:
        return request.client.host
    return "unknown"


@router.post(
    "/register",
    response_model=UserProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new customer account",
    responses={
        409: {"description": "Email is already registered"},
        422: {"description": "Password policy or payload validation failed"},
    },
)
async def register(
    payload: RegisterRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserProfileResponse:
    """Create a new customer account (always assigned the 'customer' role)."""
    return await auth_service.register_user(payload)


@router.post(
    "/login",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue JWT + refresh token pair",
    responses={
        401: {"description": "Invalid email or password, or inactive account"},
        429: {"description": "Login rate limit exceeded"},
    },
)
async def login(
    request: Request,
    payload: LoginRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_request_settings)],
    redis: Annotated[RedisManager, Depends(get_auth_redis_manager)],
) -> TokenPairResponse:
    """Verify email/password credentials and return access and refresh tokens."""
    await enforce_login_rate_limit(
        redis_manager=redis,
        settings=settings,
        client_ip=_extract_client_ip(request),
        email=payload.email,
    )
    return await auth_service.authenticate_user(payload)


@router.post(
    "/refresh",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Rotate refresh token and issue new access token",
    responses={401: _ERROR_RESPONSES[401]},
)
async def refresh_tokens(
    payload: RefreshTokenRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenPairResponse:
    """Exchange a valid refresh token for a new token pair (revoking reused families)."""
    return await auth_service.rotate_refresh_token(payload.refresh_token)


@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke a refresh token",
)
async def logout(
    payload: LogoutRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    """Revoke the supplied refresh token so it can no longer be used."""
    await auth_service.revoke_refresh_token(payload.refresh_token)
    return MessageResponse(message="Logged out successfully.")


@router.post(
    "/logout-all",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke all active refresh tokens for current user",
    responses={401: _ERROR_RESPONSES[401]},
)
async def logout_all(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    """Revoke every active refresh session belonging to the authenticated user."""
    await auth_service.revoke_all_user_tokens(current_user.id)
    return MessageResponse(message="All active sessions have been revoked.")


@router.get(
    "/me",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user profile",
    responses={401: _ERROR_RESPONSES[401]},
)
async def get_me(
    current_user: Annotated[User, Depends(require_authenticated_user)],
) -> UserProfileResponse:
    """Return the authenticated user's profile, roles, and permissions."""
    return AuthService.to_profile_response(current_user)


@router.patch(
    "/me",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Update current authenticated user profile",
    responses={401: _ERROR_RESPONSES[401], 422: _ERROR_RESPONSES[422]},
)
async def update_me(
    payload: UpdateProfileRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserProfileResponse:
    """Update permitted profile fields for the authenticated user."""
    return await auth_service.update_profile(current_user, payload)


@router.post(
    "/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Change password for current authenticated user",
    responses={401: _ERROR_RESPONSES[401], 422: _ERROR_RESPONSES[422]},
)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    """Verify current password, set a new password, and revoke active refresh sessions."""
    await auth_service.change_password(current_user, payload)
    return MessageResponse(message="Password updated successfully.")


@router.delete(
    "/me",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Deactivate and anonymize current user account",
    responses={401: _ERROR_RESPONSES[401]},
)
async def delete_me(
    payload: DeleteAccountRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    """Confirm password, deactivate/anonymize account, and revoke all active sessions."""
    await auth_service.delete_account(current_user, payload)
    return MessageResponse(message="Account deactivated successfully.")


@router.get(
    "/admin/test",
    response_model=RoleAccessTestResponse,
    status_code=status.HTTP_200_OK,
    summary="Admin-only authorization verification endpoint",
    responses={401: _ERROR_RESPONSES[401], 403: _ERROR_RESPONSES[403]},
)
async def admin_test(
    current_user: Annotated[User, Depends(require_roles(RoleName.ADMIN))],
) -> RoleAccessTestResponse:
    """Verify that only users holding the 'admin' role can access admin endpoints."""
    return RoleAccessTestResponse(
        message="Admin access verified.",
        user_id=current_user.id,
        roles=current_user.role_names,
    )


@router.get(
    "/support/test",
    response_model=RoleAccessTestResponse,
    status_code=status.HTTP_200_OK,
    summary="Support-agent-only authorization verification endpoint",
    responses={401: _ERROR_RESPONSES[401], 403: _ERROR_RESPONSES[403]},
)
async def support_test(
    current_user: Annotated[User, Depends(require_roles(RoleName.SUPPORT_AGENT))],
) -> RoleAccessTestResponse:
    """Verify that only users holding 'support_agent' can access support endpoints."""
    return RoleAccessTestResponse(
        message="Support agent access verified.",
        user_id=current_user.id,
        roles=current_user.role_names,
    )
