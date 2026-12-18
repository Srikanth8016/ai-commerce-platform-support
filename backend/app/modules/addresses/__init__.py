"""Saved customer address book module."""

from app.modules.addresses.models import CustomerAddress
from app.modules.addresses.service import AddressService

__all__ = ["AddressService", "CustomerAddress"]
