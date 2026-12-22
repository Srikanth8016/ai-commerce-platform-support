"""Customers domain module."""

from app.modules.customers.router import admin_customers_router, admin_users_router
from app.modules.customers.service import CustomerDirectoryService

__all__ = [
    "CustomerDirectoryService",
    "admin_customers_router",
    "admin_users_router",
]
