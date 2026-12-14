from types import SimpleNamespace

from gateway import filter_tools
from tools.store import create_refund, get_order, search_policy


def test_get_order_found_and_normalized():
    order = get_order(" ord-1001 ")
    assert order["found"] and order["order_id"] == "ORD-1001"


def test_get_order_missing():
    assert get_order("ORD-0000") == {"found": False, "order_id": "ORD-0000"}


def test_search_policy_ranks_relevant_doc_first():
    assert search_policy("orders in transit")[0]["id"] == "P3"


def test_refund_cannot_exceed_total():
    assert create_refund("ORD-1001", 500, "x")["error"] == "invalid_amount"


def test_refund_ok():
    r = create_refund("ORD-1001", 20, "scratched")
    assert r["ok"] and r["amount"] == 20


def test_filter_tools_strips_gateway_prefix():
    tools = [
        SimpleNamespace(tool_name=n)
        for n in ("RefundTools___lookup_order", "RefundTools___delete_customer", "RefundTools___issue_refund")
    ]
    kept = [t.tool_name for t in filter_tools(tools, ["lookup_order", "issue_refund"])]
    assert kept == ["RefundTools___lookup_order", "RefundTools___issue_refund"]


def test_filter_tools_empty_allowlist_keeps_all():
    tools = [SimpleNamespace(tool_name="a"), SimpleNamespace(tool_name="b")]
    assert filter_tools(tools, []) == tools
