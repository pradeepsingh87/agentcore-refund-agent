from pathlib import Path
from types import SimpleNamespace

import yaml

from handler import lambda_handler

ROOT = Path(__file__).resolve().parents[1]


def ctx(tool: str):
    return SimpleNamespace(client_context=SimpleNamespace(custom={"bedrockAgentCoreToolName": f"RefundTools___{tool}"}))


def test_lambda_routes_lookup():
    assert lambda_handler({"order_id": "ORD-1001"}, ctx("lookup_order"))["found"] is True


def test_lambda_routes_search():
    assert lambda_handler({"query": "refund window"}, ctx("search_refund_policy"))["results"]


def test_lambda_refund_validates_amount():
    assert lambda_handler({"order_id": "ORD-1001", "amount": 999, "reason": "x"}, ctx("issue_refund"))["ok"] is False


def test_lambda_unknown_tool():
    assert "unknown tool" in lambda_handler({}, ctx("drop_tables"))["error"]


def test_tool_schema_matches_local_tools():
    import json

    from tools.local_tools import LOCAL_TOOLS

    schema_names = {t["name"] for t in json.loads((ROOT / "gateway" / "tools.json").read_text())}
    assert schema_names == {t.tool_name for t in LOCAL_TOOLS}


def test_guardrail_request_builds():
    import sys

    sys.path.insert(0, str(ROOT / "guardrails"))
    from create_guardrail import build_request

    req = build_request(yaml.safe_load((ROOT / "guardrails" / "guardrail.yaml").read_text()))
    types = {f["type"] for f in req["contentPolicyConfig"]["filtersConfig"]}
    assert "PROMPT_ATTACK" in types
    assert {"type": "CREDIT_DEBIT_CARD_NUMBER", "action": "BLOCK"} in req["sensitiveInformationPolicyConfig"][
        "piiEntitiesConfig"
    ]
