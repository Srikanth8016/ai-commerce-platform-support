"""Canonical RBAC role and permission definitions."""

from enum import StrEnum


class RoleName(StrEnum):
    """Built-in platform RBAC roles."""

    CUSTOMER = "customer"
    ADMIN = "admin"
    SUPPORT_AGENT = "support_agent"


class PermissionName(StrEnum):
    """Built-in fine-grained RBAC permissions."""

    PROFILE_READ = "profile:read"
    PROFILE_UPDATE = "profile:update"
    SUPPORT_TICKET_READ = "support:ticket:read"
    SUPPORT_TICKET_RESPOND = "support:ticket:respond"
    ADMIN_DASHBOARD_READ = "admin:dashboard:read"
    ADMIN_USERS_MANAGE = "admin:users:manage"
    INVENTORY_READ = "inventory:read"
    INVENTORY_MANAGE = "inventory:manage"
    ORDERS_READ = "orders:read"
    ORDERS_MANAGE = "orders:manage"
    PAYMENTS_READ = "payments:read"
    PAYMENTS_RECONCILE = "payments:reconcile"
    SHIPPING_READ = "shipping:read"
    SHIPPING_MANAGE = "shipping:manage"
    RETURNS_READ = "returns:read"
    RETURNS_MANAGE = "returns:manage"
    REFUNDS_READ = "refunds:read"
    REFUNDS_ISSUE = "refunds:issue"
    REVIEWS_READ = "reviews:read"
    REVIEWS_MODERATE = "reviews:moderate"


INITIAL_ROLES: dict[str, str] = {
    RoleName.CUSTOMER: "Standard e-commerce customer account",
    RoleName.ADMIN: "Platform administrator with full management access",
    RoleName.SUPPORT_AGENT: "Customer support agent with ticket and AI console access",
}

INITIAL_PERMISSIONS: dict[str, str] = {
    PermissionName.PROFILE_READ: "Read own authenticated user profile",
    PermissionName.PROFILE_UPDATE: "Update own authenticated user profile",
    PermissionName.SUPPORT_TICKET_READ: "Read customer support tickets and AI traces",
    PermissionName.SUPPORT_TICKET_RESPOND: "Respond to and manage support tickets",
    PermissionName.ADMIN_DASHBOARD_READ: "Access administrative dashboards and diagnostics",
    PermissionName.ADMIN_USERS_MANAGE: "Manage user accounts and role assignments",
    PermissionName.INVENTORY_READ: "Read inventory levels, reservations, and stock reports",
    PermissionName.INVENTORY_MANAGE: "Manage inventory records and stock mutations",
    PermissionName.ORDERS_READ: "Read customer orders and order summaries",
    PermissionName.ORDERS_MANAGE: "Manage order status transitions and cancellations",
    PermissionName.PAYMENTS_READ: "Read payment records and transaction history",
    PermissionName.PAYMENTS_RECONCILE: "Run payment reconciliation reports",
    PermissionName.SHIPPING_READ: "Read shipments and tracking history",
    PermissionName.SHIPPING_MANAGE: "Create, pack, dispatch, and cancel shipments",
    PermissionName.RETURNS_READ: "Read return requests, items, and inspection history",
    PermissionName.RETURNS_MANAGE: "Approve, reject, receive, inspect, and complete returns",
    PermissionName.REFUNDS_READ: "Read refund records and refund transaction history",
    PermissionName.REFUNDS_ISSUE: "Issue financial refunds through payment providers",
    PermissionName.REVIEWS_READ: "Read all reviews, moderation history, and review reports",
    PermissionName.REVIEWS_MODERATE: "Approve, reject, hide, restore reviews and resolve reports",
}

ROLE_PERMISSION_MAP: dict[str, tuple[str, ...]] = {
    RoleName.CUSTOMER: (
        PermissionName.PROFILE_READ,
        PermissionName.PROFILE_UPDATE,
    ),
    RoleName.SUPPORT_AGENT: (
        PermissionName.PROFILE_READ,
        PermissionName.PROFILE_UPDATE,
        PermissionName.SUPPORT_TICKET_READ,
        PermissionName.SUPPORT_TICKET_RESPOND,
        PermissionName.PAYMENTS_READ,
        PermissionName.SHIPPING_READ,
        PermissionName.RETURNS_READ,
        PermissionName.REFUNDS_READ,
        PermissionName.REVIEWS_READ,
    ),
    RoleName.ADMIN: (
        PermissionName.PROFILE_READ,
        PermissionName.PROFILE_UPDATE,
        PermissionName.SUPPORT_TICKET_READ,
        PermissionName.SUPPORT_TICKET_RESPOND,
        PermissionName.ADMIN_DASHBOARD_READ,
        PermissionName.ADMIN_USERS_MANAGE,
        PermissionName.INVENTORY_READ,
        PermissionName.INVENTORY_MANAGE,
        PermissionName.ORDERS_READ,
        PermissionName.ORDERS_MANAGE,
        PermissionName.PAYMENTS_READ,
        PermissionName.PAYMENTS_RECONCILE,
        PermissionName.SHIPPING_READ,
        PermissionName.SHIPPING_MANAGE,
        PermissionName.RETURNS_READ,
        PermissionName.RETURNS_MANAGE,
        PermissionName.REFUNDS_READ,
        PermissionName.REFUNDS_ISSUE,
        PermissionName.REVIEWS_READ,
        PermissionName.REVIEWS_MODERATE,
    ),
}
