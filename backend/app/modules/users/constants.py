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
    ),
}
