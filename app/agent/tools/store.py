"""Pure business logic for the refund tools (no framework imports).

Shared by the local Strands tools and the AgentCore Gateway Lambda target.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(os.environ.get("ORDERS_DATA_FILE", Path(__file__).resolve().parent.parent / "data" / "orders.json"))


@lru_cache(maxsize=1)
def _data() -> dict:
    return json.loads(DATA_FILE.read_text())


# --- Pure functions (unit-tested, reused by the Lambda target) -------------


def get_order(order_id: str) -> dict:
    order = _data()["orders"].get(order_id.strip().upper())
    if order is None:
        return {"found": False, "order_id": order_id}
    return {"found": True, "order_id": order_id.strip().upper(), **order}


def search_policy(query: str, top_k: int = 2) -> list[dict]:
    """Tiny keyword search; swap for a Bedrock Knowledge Base in production."""
    terms = {t for t in query.lower().split() if len(t) > 2}
    scored = []
    for doc in _data()["policy_kb"]:
        text = f"{doc['title']} {doc['text']}".lower()
        score = sum(term in text for term in terms)
        if score:
            scored.append((score, doc))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [doc for _, doc in scored[:top_k]] or _data()["policy_kb"][:top_k]


def create_refund(order_id: str, amount: float, reason: str) -> dict:
    order = get_order(order_id)
    if not order["found"]:
        return {"ok": False, "error": "order_not_found"}
    if amount <= 0 or amount > order["total"]:
        return {"ok": False, "error": "invalid_amount", "order_total": order["total"]}
    return {
        "ok": True,
        "refund_id": f"RF-{order['order_id'][-4:]}-{int(amount * 100)}",
        "order_id": order["order_id"],
        "amount": round(amount, 2),
        "reason": reason,
    }
