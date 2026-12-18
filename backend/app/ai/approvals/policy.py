"""Deterministic risk-based approval policy engine."""

from __future__ import annotations

from decimal import Decimal

from app.ai.approvals.schemas import ApprovalPolicyConfig, ApprovalPolicyDecision


class ApprovalPolicyEngine:
    """Evaluates whether an operation requires human approval using config, never LLM."""

    def __init__(self, config: ApprovalPolicyConfig | None = None) -> None:
        self._config = config or ApprovalPolicyConfig()

    def evaluate(
        self,
        *,
        operation_type: str,
        amount: Decimal | None = None,
        is_exception: bool = False,
    ) -> ApprovalPolicyDecision:
        op = operation_type.strip().lower()

        if op in ("product_lookup", "order_lookup", "inventory_lookup"):
            return ApprovalPolicyDecision(
                requires_approval=False,
                risk_level="read_only",
                required_permission="ai:read",
                policy_name="read_only_policy",
                reason="Read-only operations do not require human approval.",
            )

        if op in ("cart_update", "support_ticket_create"):
            return ApprovalPolicyDecision(
                requires_approval=False,
                risk_level="reversible_write",
                required_permission="ai:write",
                policy_name="reversible_write_policy",
                reason="Authorized reversible writes proceed without supervisor approval.",
            )

        if op == "return_exception" or (op == "return_request" and is_exception):
            return ApprovalPolicyDecision(
                requires_approval=self._config.require_approval_for_exceptional_return,
                risk_level="sensitive_write",
                required_permission="returns:approve",
                policy_name="exceptional_return_policy",
                reason="Policy exception return requests require human supervisor review.",
            )

        if op in ("refund_execution", "refund_request", "manual_compensation"):
            requires = (
                True
                if op == "manual_compensation"
                else self._config.require_approval_for_refund_execution
            )
            levels = 1
            if (
                amount is not None
                and self._config.high_value_refund_threshold is not None
                and amount >= self._config.high_value_refund_threshold
            ):
                levels = 2
                requires = True
            return ApprovalPolicyDecision(
                requires_approval=requires,
                risk_level="financial_irreversible",
                required_permission="refunds:approve",
                required_levels=levels,
                policy_name="financial_refund_policy",
                reason="Financial refund/compensation operations require human approval.",
            )

        # Fail-closed default for unknown sensitive operations
        return ApprovalPolicyDecision(
            requires_approval=True,
            risk_level="sensitive_write",
            required_permission="admin:approve",
            policy_name="default_fail_closed_policy",
            reason=f"Unclassified operation '{op}' requires human approval by default.",
        )
