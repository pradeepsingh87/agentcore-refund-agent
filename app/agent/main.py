"""AgentCore Runtime entrypoint.

Run locally:      python app/agent/main.py            (serves POST /invocations on :8080)
With the CLI:     agentcore dev                        (hot reload + Agent Inspector)
Deploy:           agentcore deploy
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bedrock_agentcore import BedrockAgentCoreApp  # noqa: E402

from factory import build_agent  # noqa: E402
from settings import load_settings  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("agent")

SETTINGS = load_settings()  # validated once, at cold start
app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload: dict, context=None) -> dict:
    prompt = (payload or {}).get("prompt", "").strip()
    if not prompt:
        return {"error": "payload.prompt is required"}

    session_id = getattr(context, "session_id", None) or payload.get("session_id", "local")
    bundle = build_agent(
        SETTINGS,
        session_id=session_id,
        actor_id=payload.get("actor_id", "anonymous"),
        # In production derive the role from the verified JWT (AgentCore Identity),
        # never from the request body. The body value is for local testing only.
        caller_role=payload.get("caller_role", SETTINGS.required_role),
    )
    try:
        result = bundle.agent(prompt)
        return {
            "answer": str(result),
            "tools_called": [c["tool"] for c in bundle.audit.calls],
            "policy_denials": [d.reason for d in (bundle.policy.denials if bundle.policy else [])],
            "stop_reason": result.stop_reason,
        }
    finally:
        bundle.close()


if __name__ == "__main__":
    app.run()
