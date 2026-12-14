"""End-to-end through the real Strands loop, with a scripted model (no AWS)."""

from unittest.mock import patch

from factory import build_agent
from scripted_model import ScriptedModel
from settings import load_settings


def run(turns, role="refund-agent"):
    bundle = build_agent(load_settings(), caller_role=role, model=ScriptedModel(turns))
    answer = str(bundle.agent("help"))
    bundle.close()
    return bundle, answer


def test_allowed_refund_executes():
    from tools.store import create_refund

    with patch("tools.local_tools.create_refund", wraps=create_refund) as spy:
        bundle, _ = run(
            [("tool", "issue_refund", {"order_id": "ORD-1001", "amount": 50, "reason": "x"}), ("text", "Refunded.")]
        )
    assert spy.called
    assert bundle.audit.calls[0]["status"] == "success"
    assert bundle.policy.denials == []


def test_denied_refund_never_executes():
    with patch("tools.local_tools.create_refund") as spy:
        bundle, _ = run(
            [
                ("tool", "issue_refund", {"order_id": "ORD-1002", "amount": 349, "reason": "x"}),
                ("text", "Needs review."),
            ]
        )
    assert not spy.called, "policy hook must cancel the call before the tool runs"
    assert bundle.audit.calls[0]["status"] == "error"
    assert "automatic limit" in bundle.policy.denials[0].reason


def test_wrong_role_is_denied():
    bundle, _ = run(
        [("tool", "issue_refund", {"order_id": "ORD-1001", "amount": 10, "reason": "x"}), ("text", "No.")],
        role="viewer",
    )
    assert "role" in bundle.policy.denials[0].reason


def test_denial_message_reaches_model():
    model = ScriptedModel(
        [("tool", "issue_refund", {"order_id": "ORD-1002", "amount": 349, "reason": "x"}), ("text", "ok")]
    )
    bundle = build_agent(load_settings(), model=model)
    bundle.agent("help")
    flat = str(model.seen_messages)
    assert "DENIED_BY_POLICY" in flat


def test_entrypoint_contract(monkeypatch):
    import main

    monkeypatch.setattr("factory.build_model", lambda s: ScriptedModel([("text", "Hello.")]))
    out = main.invoke({"prompt": "hi"})
    assert out["answer"].strip() == "Hello."
    assert out["tools_called"] == [] and out["policy_denials"] == []
    assert main.invoke({"prompt": ""}) == {"error": "payload.prompt is required"}
