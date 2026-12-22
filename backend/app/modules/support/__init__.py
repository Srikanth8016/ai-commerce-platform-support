"""Customer support tickets and escalations module."""

from app.modules.support.models import (
    SupportEscalation,
    SupportTicket,
    SupportTicketAuditLog,
    SupportTicketMessage,
    SupportTicketPriority,
    SupportTicketStatus,
)
from app.modules.support.service import SupportService

__all__ = [
    "SupportEscalation",
    "SupportService",
    "SupportTicket",
    "SupportTicketAuditLog",
    "SupportTicketMessage",
    "SupportTicketPriority",
    "SupportTicketStatus",
]
