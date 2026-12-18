"""Production Human-in-the-Loop (HITL) approval workflow exports (Phase 8.9)."""

from app.ai.approvals.models import (
    ALLOWED_APPROVAL_TRANSITIONS,
    HITLApprovalHistoryRecord,
    HITLApprovalRecord,
    HITLApprovalStatus,
)
from app.ai.approvals.notifications import (
    ApprovalNotificationPort,
    LoggingApprovalNotifier,
)
from app.ai.approvals.policy import ApprovalPolicyEngine
from app.ai.approvals.repository import ApprovalRepository
from app.ai.approvals.schemas import (
    ApprovalAssignRequest,
    ApprovalCreateRequest,
    ApprovalDecisionRequest,
    ApprovalHistoryResponse,
    ApprovalListResponse,
    ApprovalPolicyConfig,
    ApprovalPolicyDecision,
    ApprovalResponse,
)
from app.ai.approvals.service import (
    HITLApprovalService,
    compute_approval_fingerprint,
)

__all__ = [
    "ALLOWED_APPROVAL_TRANSITIONS",
    "ApprovalAssignRequest",
    "ApprovalCreateRequest",
    "ApprovalDecisionRequest",
    "ApprovalHistoryResponse",
    "ApprovalListResponse",
    "ApprovalNotificationPort",
    "ApprovalPolicyConfig",
    "ApprovalPolicyDecision",
    "ApprovalPolicyEngine",
    "ApprovalRepository",
    "ApprovalResponse",
    "HITLApprovalHistoryRecord",
    "HITLApprovalRecord",
    "HITLApprovalService",
    "HITLApprovalStatus",
    "LoggingApprovalNotifier",
    "compute_approval_fingerprint",
]
