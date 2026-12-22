"""Async SQLAlchemy repository for Admin Customers and Users Directory."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.customers.schemas import (
    CustomerOrderSummary,
    CustomerSortBy,
    CustomerSupportSummary,
    SortOrder,
)
from app.modules.orders.models import Order, OrderStatus
from app.modules.support.models import SupportTicket, SupportTicketStatus
from app.modules.users.constants import RoleName
from app.modules.users.models import (
    AccountStatus,
    Role,
    User,
    UserAccountStatusHistory,
    UserRole,
)


class CustomerDirectoryRepository:
    """Data access operations for customer/user directory, summaries, and status audits."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_users(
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
    ) -> tuple[list[User], int]:
        """List users with filtering, sorting, pagination, and eager-loaded roles."""
        conditions: list[Any] = []

        if search and search.strip():
            pattern = f"%{search.strip()}%"
            conditions.append(
                or_(
                    User.email.ilike(pattern),
                    User.first_name.ilike(pattern),
                    User.last_name.ilike(pattern),
                    func.coalesce(User.phone_number, "").ilike(pattern),
                    func.concat(User.first_name, " ", User.last_name).ilike(pattern),
                )
            )

        if role and role.strip():
            normalized_role = role.strip().lower()
            conditions.append(
                User.user_roles.any(UserRole.role.has(Role.name == normalized_role))
            )

        if status is not None:
            conditions.append(User.account_status == status.value)

        if is_active is not None:
            conditions.append(User.is_active.is_(is_active))

        if registered_from is not None:
            conditions.append(User.created_at >= registered_from)

        if registered_to is not None:
            conditions.append(User.created_at <= registered_to)

        total_stmt = select(func.count()).select_from(User).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        order_cols: tuple[Any, ...]
        if sort_by == "name":
            order_cols = (
                (User.first_name.asc(), User.last_name.asc())
                if sort_order == "asc"
                else (User.first_name.desc(), User.last_name.desc())
            )
        elif sort_by == "email":
            order_cols = (User.email.asc() if sort_order == "asc" else User.email.desc(),)
        else:
            order_cols = (
                User.created_at.asc() if sort_order == "asc" else User.created_at.desc(),
            )

        stmt = (
            select(User)
            .options(selectinload(User.user_roles).selectinload(UserRole.role))
            .where(*conditions)
            .order_by(*order_cols, User.id.asc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def get_by_id(
        self,
        user_id: uuid.UUID,
        *,
        for_update: bool = False,
        include_history: bool = False,
    ) -> User | None:
        """Fetch a user by UUID with roles and optional status history."""
        options: list[Any] = [selectinload(User.user_roles).selectinload(UserRole.role)]
        if include_history:
            options.append(selectinload(User.status_history))

        stmt = select(User).options(*options).where(User.id == user_id)
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_order_counts_for_users(
        self, user_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, int]:
        """Batch-fetch order counts per user_id to prevent N+1 queries."""
        if not user_ids:
            return {}
        stmt = (
            select(Order.user_id, func.count(Order.id))
            .where(Order.user_id.in_(user_ids))
            .group_by(Order.user_id)
        )
        rows = (await self._session.execute(stmt)).all()
        return {row[0]: int(row[1]) for row in rows}

    async def get_ticket_counts_for_users(
        self, user_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, int]:
        """Batch-fetch support ticket counts per user_id to prevent N+1 queries."""
        if not user_ids:
            return {}
        stmt = (
            select(SupportTicket.user_id, func.count(SupportTicket.id))
            .where(SupportTicket.user_id.in_(user_ids))
            .group_by(SupportTicket.user_id)
        )
        rows = (await self._session.execute(stmt)).all()
        return {row[0]: int(row[1]) for row in rows}

    async def get_order_summary(self, user_id: uuid.UUID) -> CustomerOrderSummary:
        """Compute aggregate order metrics for a single customer in SQL."""
        stmt = select(
            func.count(Order.id),
            func.coalesce(
                func.sum(case((Order.status == OrderStatus.DELIVERED.value, 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((Order.status == OrderStatus.CANCELLED.value, 1), else_=0)),
                0,
            ),
            func.coalesce(func.sum(Order.total_amount), Decimal("0.00")),
            func.max(Order.created_at),
        ).where(Order.user_id == user_id)
        row = (await self._session.execute(stmt)).one()
        return CustomerOrderSummary(
            total_orders=int(row[0] or 0),
            completed_orders=int(row[1] or 0),
            cancelled_orders=int(row[2] or 0),
            total_spent=Decimal(str(row[3] or "0.00")),
            last_order_at=row[4],
        )

    async def get_support_summary(self, user_id: uuid.UUID) -> CustomerSupportSummary:
        """Compute aggregate support ticket metrics for a single customer in SQL."""
        open_statuses = (
            SupportTicketStatus.OPEN.value,
            SupportTicketStatus.IN_PROGRESS.value,
            SupportTicketStatus.WAITING_CUSTOMER.value,
        )
        resolved_statuses = (
            SupportTicketStatus.RESOLVED.value,
            SupportTicketStatus.CLOSED.value,
        )
        stmt = select(
            func.count(SupportTicket.id),
            func.coalesce(
                func.sum(case((SupportTicket.status.in_(open_statuses), 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(
                    case(
                        (SupportTicket.status == SupportTicketStatus.ESCALATED.value, 1),
                        else_=0,
                    )
                ),
                0,
            ),
            func.coalesce(
                func.sum(case((SupportTicket.status.in_(resolved_statuses), 1), else_=0)),
                0,
            ),
            func.max(SupportTicket.created_at),
        ).where(SupportTicket.user_id == user_id)
        row = (await self._session.execute(stmt)).one()
        return CustomerSupportSummary(
            total_tickets=int(row[0] or 0),
            open_tickets=int(row[1] or 0),
            escalated_tickets=int(row[2] or 0),
            resolved_tickets=int(row[3] or 0),
            last_ticket_at=row[4],
        )

    async def count_active_admins(self) -> int:
        """Count currently active administrator accounts."""
        stmt = (
            select(func.count(func.distinct(User.id)))
            .select_from(User)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                Role.name == RoleName.ADMIN.value,
                User.is_active.is_(True),
                User.account_status == AccountStatus.ACTIVE.value,
            )
        )
        return int((await self._session.execute(stmt)).scalar_one())

    async def add_status_history(
        self, entry: UserAccountStatusHistory
    ) -> UserAccountStatusHistory:
        """Persist an immutable account status audit log entry."""
        self._session.add(entry)
        await self._session.flush()
        return entry
