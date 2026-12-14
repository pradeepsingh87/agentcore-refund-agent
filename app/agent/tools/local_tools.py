"""Strands tool wrappers around the pure logic in tools/store.py.

The same logic is exposed in the cloud by gateway/lambda_tools/handler.py,
so local runs and Gateway runs behave alike.
"""

from __future__ import annotations

from strands import tool

from tools.store import create_refund, get_order, search_policy

# --- Strands tool wrappers -------------------------------------------------


@tool
def lookup_order(order_id: str) -> dict:
    """Look up an order by ID (for example ORD-1001).

    Args:
        order_id: The order identifier.
    """
    return get_order(order_id)


@tool
def search_refund_policy(query: str) -> list:
    """Search the refund policy knowledge base.

    Args:
        query: What the customer is asking about, in plain words.
    """
    return search_policy(query)


@tool
def issue_refund(order_id: str, amount: float, reason: str) -> dict:
    """Issue a refund for an order. High-risk action: subject to policy checks.

    Args:
        order_id: The order identifier.
        amount: Refund amount in USD.
        reason: Short reason given by the customer.
    """
    return create_refund(order_id, amount, reason)


LOCAL_TOOLS = [lookup_order, search_refund_policy, issue_refund]
