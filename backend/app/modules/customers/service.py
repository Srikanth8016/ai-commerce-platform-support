"""Business logic for Admin Customers Directory and Account Status Management."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.customers.repository import CustomerDirectoryRepository
from app.modules.customers.schemas import (
    AccountStatusHistoryResponse,
    AdminCustomerDetailResponse,
    AdminCustomerListResponse,
    AdminCustomerSummaryResponse,
    CustomerSortBy,
    SortOrder,
)
from app.modules.users.constants import RoleName
from app.modules.users.models import AccountStatus, User, UserAccountStatusHistory

logger = get_logger(__name__)


def _resolve_account_status(user: User) -> AccountStatus:
    raw = getattr(user, "account_status", None)
    if raw is not None:
        try:
            return AccountStatus(raw)
        except ValueError:
            pass
    return AccountStatus.ACTIVE if user.is_active else AccountStatus.SUSPENDED


def _to_customer_summary(
    user: User,
    *,
    order_count: int = 0,
    ticket_count: int = 0,
) -> AdminCustomerSummaryResponse:
    return AdminCustomerSummaryResponse(
        id=user.id,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        full_name=f"{user.first_name} {user.last_name}".strip(),
        phone_number=user.phone_number,
        is_active=user.is_active,
        is_verified=user.is_verified,
        account_status=_resolve_account_status(user),
        roles=user.role_names,
        order_count=order_count,
        ticket_count=ticket_count,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


class CustomerDirectoryService:
    """Shared service for /admin/customers and /admin/users directory & account lifecycle."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = CustomerDirectoryRepository(session)
        self._tokens = RefreshTokenRepository(session)

    async def list_directory(
        self,
        *,
        search: str | None = None,
        role: str | None = None,
        status: AccountStatus | None = None,
        is_active: bool | None = None,
        registered_from: datetime | None = None,
        registered_to: datetime | None = None,
        sort_by: CustomerSortBy = "created_at",
        sort_order: SortOrder = "desc",
        limit: int = 20,
        offset: int = 0,
    ) -> AdminCustomerListResponse:
        """List customers/users with batch-loaded counts and zero N+1 queries."""
        users, total = await self._repo.list_users(
            search=search,
            role=role,
            status=status,
            is_active=is_active,
            registered_from=registered_from,
            registered_to=registered_to,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        )
        user_ids = [u.id for u in users]
        order_counts = await self._repo.get_order_counts_for_users(user_ids)
        ticket_counts = await self._repo.get_ticket_counts_for_users(user_ids)

        items = [
            _to_customer_summary(
                u,
                order_count=order_counts.get(u.id, 0),
                ticket_count=ticket_counts.get(u.id, 0),
            )
            for u in users
        ]
        return AdminCustomerListResponse(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + len(items)) < total,
        )

    async def get_customer_detail(
        self, customer_id: uuid.UUID
    ) -> AdminCustomerDetailResponse:
        """Return safe customer profile, roles, order summary, support summary, and audit trail."""
        user = await self._repo.get_by_id(customer_id, include_history=True)
        if user is None:
            raise NotFoundError("Customer not found.")

        order_summary = await self._repo.get_order_summary(user.id)
        support_summary = await self._repo.get_support_summary(user.id)
        history = [
            AccountStatusHistoryResponse.model_validate(entry)
            for entry in getattr(user, "status_history", [])
        ]
        return AdminCustomerDetailResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            full_name=f"{user.first_name} {user.last_name}".strip(),
            phone_number=user.phone_number,
            is_active=user.is_active,
            is_verified=user.is_verified,
            account_status=_resolve_account_status(user),
            roles=user.role_names,
            order_count=order_summary.total_orders,
            ticket_count=support_summary.total_tickets,
            created_at=user.created_at,
            updated_at=user.updated_at,
            status_reason=user.status_reason,
            status_changed_at=user.status_changed_at,
            status_changed_by=user.status_changed_by,
            order_summary=order_summary,
            support_summary=support_summary,
            status_history=history,
        )

    async def _guard_last_active_admin(self, target: User, actor_id: uuid.UUID) -> None:
        """Prevent suspending or deactivating the last active administrator."""
        if RoleName.ADMIN.value not in target.role_names:
            return
        if _resolve_account_status(target) != AccountStatus.ACTIVE or not target.is_active:
            return
        active_admins = await self._repo.count_active_admins()
        if active_admins <= 1:
            if target.id == actor_id:
                raise ConflictError(
                    "Cannot suspend or deactivate your own account "
                    "as the last active administrator."
                )
            raise ConflictError(
                "Cannot suspend or deactivate the last active administrator."
            )

    async def suspend_customer(
        self,
        *,
        customer_id: uuid.UUID,
        actor_id: uuid.UUID,
        reason: str | None = None,
    ) -> AdminCustomerDetailResponse:
        """Suspend an active account and revoke all active refresh sessions."""
        user = await self._repo.get_by_id(customer_id, for_update=True)
        if user is None:
            raise NotFoundError("Customer not found.")

        current_status = _resolve_account_status(user)
        if current_status == AccountStatus.DEACTIVATED:
            raise ConflictError("Deactivated accounts cannot be suspended.")
        if current_status == AccountStatus.SUSPENDED:
            raise ConflictError("Account is already suspended.")

        await self._guard_last_active_admin(user, actor_id)

        now = datetime.now(UTC)
        cleaned_reason = (
            reason.strip() if reason and reason.strip() else "Suspended by administrator"
        )
        user.is_active = False
        user.account_status = AccountStatus.SUSPENDED.value
        user.status_reason = cleaned_reason
        user.status_changed_at = now
        user.status_changed_by = actor_id

        await self._repo.add_status_history(
            UserAccountStatusHistory(
                user_id=user.id,
                previous_status=current_status.value,
                new_status=AccountStatus.SUSPENDED.value,
                reason=cleaned_reason,
                changed_by=actor_id,
            )
        )
        revoked_count = await self._tokens.revoke_all_for_user(user.id, revoked_at=now)
        await self._session.commit()

        logger.info(
            "customer_account_suspended",
            target_user_id=str(user.id),
            actor_id=str(actor_id),
            revoked_tokens=revoked_count,
        )
        return await self.get_customer_detail(user.id)

    async def reactivate_customer(
        self,
        *,
        customer_id: uuid.UUID,
        actor_id: uuid.UUID,
        reason: str | None = None,
    ) -> AdminCustomerDetailResponse:
        """Reactivate a suspended account."""
        user = await self._repo.get_by_id(customer_id, for_update=True)
        if user is None:
            raise NotFoundError("Customer not found.")

        current_status = _resolve_account_status(user)
        if current_status == AccountStatus.DEACTIVATED:
            raise ConflictError("Deactivated and anonymized accounts cannot be reactivated.")
        if current_status == AccountStatus.ACTIVE and user.is_active:
            raise ConflictError("Account is already active.")

        now = datetime.now(UTC)
        cleaned_reason = (
            reason.strip() if reason and reason.strip() else "Reactivated by administrator"
        )
        user.is_active = True
        user.account_status = AccountStatus.ACTIVE.value
        user.status_reason = cleaned_reason
        user.status_changed_at = now
        user.status_changed_by = actor_id

        await self._repo.add_status_history(
            UserAccountStatusHistory(
                user_id=user.id,
                previous_status=current_status.value,
                new_status=AccountStatus.ACTIVE.value,
                reason=cleaned_reason,
                changed_by=actor_id,
            )
        )
        await self._session.commit()

        logger.info(
            "customer_account_reactivated",
            target_user_id=str(user.id),
            actor_id=str(actor_id),
        )
        return await self.get_customer_detail(user.id)

    async def deactivate_customer(
        self,
        *,
        customer_id: uuid.UUID,
        actor_id: uuid.UUID,
        reason: str | None = None,
    ) -> AdminCustomerDetailResponse:
        """Deactivate and anonymize an account while preserving referential integrity."""
        user = await self._repo.get_by_id(customer_id, for_update=True)
        if user is None:
            raise NotFoundError("Customer not found.")

        current_status = _resolve_account_status(user)
        if current_status == AccountStatus.DEACTIVATED:
            raise ConflictError("Account is already deactivated.")

        await self._guard_last_active_admin(user, actor_id)

        now = datetime.now(UTC)
        cleaned_reason = (
            reason.strip() if reason and reason.strip() else "Deactivated by administrator"
        )
        user.is_active = False
        user.is_verified = False
        user.account_status = AccountStatus.DEACTIVATED.value
        user.status_reason = cleaned_reason
        user.status_changed_at = now
        user.status_changed_by = actor_id
        user.email = f"deleted-{user.id}@deleted.local"
        user.first_name = "Deleted"
        user.last_name = "User"
        user.phone_number = None

        await self._repo.add_status_history(
            UserAccountStatusHistory(
                user_id=user.id,
                previous_status=current_status.value,
                new_status=AccountStatus.DEACTIVATED.value,
                reason=cleaned_reason,
                changed_by=actor_id,
            )
        )
        revoked_count = await self._tokens.revoke_all_for_user(user.id, revoked_at=now)
        await self._session.commit()

        logger.info(
            "customer_account_deactivated",
            target_user_id=str(user.id),
            actor_id=str(actor_id),
            revoked_tokens=revoked_count,
        )
        return await self.get_customer_detail(user.id)
