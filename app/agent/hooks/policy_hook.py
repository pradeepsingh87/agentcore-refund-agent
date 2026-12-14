"""Deterministic policy checks that run *outside* the model's reasoning.

This mirrors the Cedar rule in policy/refund_policy.cedar. In production,
AgentCore Policy enforces that rule at the Gateway; this hook adds defense in
depth and makes the behavior testable offline.
"""

from __future__ import annotations

from dataclasses import dataclass

from strands.hooks import BeforeToolCallEvent, HookProvider, HookRegistry

from tools.store import get_order


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def evaluate_refund(
    tool_input: dict,
    *,
    caller_role: str,
    required_role: str,
    max_amount: float,
    window_days: int,
) -> Decision:
    """Pure function: decide whether an issue_refund call may run."""
    if caller_role != required_role:
        return Decision(False, f"caller role '{caller_role}' may not issue refunds")
    try:
        amount = float(tool_input.get("amount", 0))
    except (TypeError, ValueError):
        return Decision(False, "amount is not a number")
    if amount >= max_amount:
        return Decision(False, f"amount {amount:.2f} is at or above the {max_amount:.0f} automatic limit")
    order = get_order(str(tool_input.get("order_id", "")))
    if not order["found"]:
        return Decision(False, "order not found")
    if order["status"] != "delivered":
        return Decision(False, f"order status is '{order['status']}'")
    if order["days_since_delivery"] > window_days:
        return Decision(False, f"order is outside the {window_days}-day window")
    return Decision(True, "within policy")


def _base_tool_name(name: str) -> str:
    """Strip the Gateway target prefix: 'RefundTools___issue_refund' -> 'issue_refund'."""
    return name.split("___", 1)[-1]


class RefundPolicyHook(HookProvider):
    """Cancels issue_refund calls that break policy, before they execute."""

    def __init__(self, *, caller_role: str, required_role: str, max_amount: float, window_days: int):
        self.caller_role = caller_role
        self.required_role = required_role
        self.max_amount = max_amount
        self.window_days = window_days
        self.denials: list[Decision] = []

    def register_hooks(self, registry: HookRegistry, **_: object) -> None:
        registry.add_callback(BeforeToolCallEvent, self.check)

    def check(self, event: BeforeToolCallEvent) -> None:
        if _base_tool_name(event.tool_use["name"]) != "issue_refund":
            return
        decision = evaluate_refund(
            event.tool_use.get("input", {}) or {},
            caller_role=self.caller_role,
            required_role=self.required_role,
            max_amount=self.max_amount,
            window_days=self.window_days,
        )
        if not decision.allowed:
            self.denials.append(decision)
            event.cancel_tool = f"DENIED_BY_POLICY: {decision.reason}. Escalate to a human reviewer."
