import pytest

from hooks.policy_hook import evaluate_refund

RULES = dict(required_role="refund-agent", max_amount=200, window_days=30)


@pytest.mark.parametrize(
    "tool_input, role, allowed, reason_part",
    [
        ({"order_id": "ORD-1001", "amount": 89.99}, "refund-agent", True, "within policy"),
        ({"order_id": "ORD-1001", "amount": 89.99}, "viewer", False, "role"),
        ({"order_id": "ORD-1002", "amount": 349}, "refund-agent", False, "automatic limit"),
        ({"order_id": "ORD-1002", "amount": 200}, "refund-agent", False, "automatic limit"),  # boundary: < 200 only
        ({"order_id": "ORD-1003", "amount": 10}, "refund-agent", False, "window"),
        ({"order_id": "ORD-1004", "amount": 10}, "refund-agent", False, "in_transit"),
        ({"order_id": "ORD-9999", "amount": 10}, "refund-agent", False, "not found"),
        ({"order_id": "ORD-1001", "amount": "abc"}, "refund-agent", False, "not a number"),
    ],
)
def test_evaluate_refund(tool_input, role, allowed, reason_part):
    d = evaluate_refund(tool_input, caller_role=role, **RULES)
    assert d.allowed is allowed
    assert reason_part in d.reason
