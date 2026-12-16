"""Low-stock alert notification abstraction for future email/webhook integration."""

from typing import Protocol

from app.core.logging import get_logger
from app.modules.inventory.models import Inventory

logger = get_logger(__name__)


class LowStockNotifierPort(Protocol):
    """Port interface for emitting low-stock alerts."""

    async def notify_low_stock(self, item: Inventory) -> None:
        """Emit an alert when available_quantity <= reorder_level."""
        ...


class LoggingLowStockNotifier:
    """Phase 3.2 structured-logging placeholder (no external emails sent)."""

    async def notify_low_stock(self, item: Inventory) -> None:
        """Log low-stock detection without sending external notifications."""
        logger.warning(
            "low_stock_detected",
            inventory_id=str(item.id),
            product_id=str(item.product_id),
            variant_id=str(item.variant_id) if item.variant_id else None,
            warehouse_code=item.warehouse_code,
            available_quantity=item.available_quantity,
            reorder_level=item.reorder_level,
        )
