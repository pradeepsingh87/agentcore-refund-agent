"""Build the agent from settings. All wiring lives here, nothing is hard-coded."""

from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass, field

from strands import Agent
from strands.models import BedrockModel

from hooks.audit_hook import AuditHook
from hooks.policy_hook import RefundPolicyHook
from settings import Settings
from tools.local_tools import LOCAL_TOOLS


def build_model(s: Settings) -> BedrockModel:
    kwargs: dict = dict(
        model_id=s.model_id,
        region_name=s.region,
        temperature=s.temperature,
        max_tokens=s.max_tokens,
    )
    if s.guardrail_enabled:
        kwargs.update(
            guardrail_id=s.guardrail_id,
            guardrail_version=s.guardrail_version,
            guardrail_trace="enabled",
            guardrail_redact_input=s.guardrail_redact_input,
        )
    return BedrockModel(**kwargs)


def build_session_manager(s: Settings, session_id: str, actor_id: str):
    """AgentCore Memory: short-term history plus long-term strategies."""
    if not s.memory_enabled:
        return None
    from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig
    from bedrock_agentcore.memory.integrations.strands.session_manager import (
        AgentCoreMemorySessionManager,
    )

    config = AgentCoreMemoryConfig(memory_id=s.memory_id, session_id=session_id, actor_id=actor_id)
    return AgentCoreMemorySessionManager(agentcore_memory_config=config, region_name=s.region)


@dataclass
class AgentBundle:
    agent: Agent
    audit: AuditHook
    policy: RefundPolicyHook | None
    _stack: ExitStack = field(default_factory=ExitStack)

    def close(self) -> None:
        self._stack.close()


def build_agent(
    s: Settings,
    *,
    session_id: str = "local",
    actor_id: str = "anonymous",
    caller_role: str = "refund-agent",
    model=None,
) -> AgentBundle:
    """Create a ready-to-call agent. Pass `model` to inject a fake in tests."""
    stack = ExitStack()

    if s.tools_mode == "gateway":
        from gateway import build_gateway_client, filter_tools

        client = stack.enter_context(build_gateway_client(s))
        tools = filter_tools(client.list_tools_sync(), s.tool_allowlist)
    else:
        tools = [t for t in LOCAL_TOOLS if not s.tool_allowlist or t.tool_name in s.tool_allowlist]

    audit = AuditHook(session_id=session_id)
    hooks: list = [audit] if s.audit_log else []
    policy = None
    if s.policy_enforce_locally:
        policy = RefundPolicyHook(
            caller_role=caller_role,
            required_role=s.required_role,
            max_amount=s.max_refund_amount,
            window_days=s.refund_window_days,
        )
        hooks.append(policy)

    agent = Agent(
        name=s.name,
        model=model or build_model(s),
        system_prompt=s.system_prompt,
        tools=tools,
        hooks=hooks,
        session_manager=build_session_manager(s, session_id, actor_id),
        callback_handler=None,
    )
    return AgentBundle(agent=agent, audit=audit, policy=policy, _stack=stack)
