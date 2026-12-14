"""Load and validate the agent configuration.

One YAML file plus environment overrides (``${VAR:-default}``) drives every
environment. Validation fails fast at start-up, not on the first request.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

AGENT_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG = AGENT_DIR / "config" / "agent.yaml"

_ENV_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)(?::-([^}]*))?\}")


def _expand_env(value: Any) -> Any:
    """Recursively replace ${VAR:-default} with the environment value."""
    if isinstance(value, str):

        def repl(match: re.Match) -> str:
            name, default = match.group(1), match.group(2) or ""
            return os.environ.get(name, default)

        return _ENV_PATTERN.sub(repl, value)
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    return value


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class GatewaySettings:
    url: str = ""
    auth: str = "iam"
    token: str = ""


@dataclass(frozen=True)
class Settings:
    name: str
    region: str
    system_prompt: str
    model_id: str
    temperature: float
    max_tokens: int
    tools_mode: str
    gateway: GatewaySettings
    tool_allowlist: list[str] = field(default_factory=list)
    guardrail_enabled: bool = False
    guardrail_id: str = ""
    guardrail_version: str = "1"
    guardrail_redact_input: bool = True
    policy_enforce_locally: bool = True
    max_refund_amount: float = 200.0
    refund_window_days: int = 30
    required_role: str = "refund-agent"
    memory_enabled: bool = False
    memory_id: str = ""
    audit_log: bool = True


class ConfigError(ValueError):
    """Raised when the configuration is invalid."""


def load_settings(path: str | os.PathLike | None = None) -> Settings:
    """Read the YAML config, expand env vars and validate it."""
    config_path = Path(path or os.environ.get("AGENT_CONFIG", DEFAULT_CONFIG))
    if not config_path.exists():
        raise ConfigError(f"Config file not found: {config_path}")

    raw = _expand_env(yaml.safe_load(config_path.read_text()) or {})
    agent, model = raw.get("agent", {}), raw.get("model", {})
    tools, guardrail = raw.get("tools", {}), raw.get("guardrail", {})
    policy, memory = raw.get("policy", {}), raw.get("memory", {})
    obs = raw.get("observability", {})

    prompt_file = AGENT_DIR / agent.get("system_prompt_file", "prompts/system.md")
    if not prompt_file.exists():
        raise ConfigError(f"System prompt file not found: {prompt_file}")

    gw = tools.get("gateway", {}) or {}
    settings = Settings(
        name=agent.get("name", "agent"),
        region=agent.get("region") or "us-east-1",
        system_prompt=prompt_file.read_text().strip(),
        model_id=model.get("model_id", ""),
        temperature=float(model.get("temperature", 0.1)),
        max_tokens=int(model.get("max_tokens", 2048)),
        tools_mode=str(tools.get("mode", "local")).lower(),
        gateway=GatewaySettings(
            url=gw.get("url", ""), auth=str(gw.get("auth", "iam")).lower(), token=gw.get("token", "")
        ),
        tool_allowlist=list(tools.get("allowlist") or []),
        guardrail_enabled=_as_bool(guardrail.get("enabled", False)),
        guardrail_id=str(guardrail.get("id", "")),
        guardrail_version=str(guardrail.get("version", "1")),
        guardrail_redact_input=_as_bool(guardrail.get("redact_input", True)),
        policy_enforce_locally=_as_bool(policy.get("enforce_locally", True)),
        max_refund_amount=float(policy.get("max_refund_amount", 200)),
        refund_window_days=int(policy.get("refund_window_days", 30)),
        required_role=str(policy.get("required_role", "refund-agent")),
        memory_enabled=_as_bool(memory.get("enabled", False)),
        memory_id=str(memory.get("memory_id", "")),
        audit_log=_as_bool(obs.get("audit_log", True)),
    )
    validate(settings)
    return settings


def validate(s: Settings) -> None:
    """Fail fast on combinations that would only break at request time."""
    errors: list[str] = []
    if not s.model_id:
        errors.append("model.model_id is required")
    if not 0 <= s.temperature <= 1:
        errors.append("model.temperature must be between 0 and 1")
    if s.tools_mode not in {"local", "gateway"}:
        errors.append("tools.mode must be 'local' or 'gateway'")
    if s.tools_mode == "gateway":
        if not s.gateway.url:
            errors.append("tools.gateway.url is required when tools.mode is 'gateway'")
        if s.gateway.auth not in {"iam", "bearer"}:
            errors.append("tools.gateway.auth must be 'iam' or 'bearer'")
        if s.gateway.auth == "bearer" and not s.gateway.token:
            errors.append("tools.gateway.token is required when auth is 'bearer'")
    if s.guardrail_enabled and not s.guardrail_id:
        errors.append("guardrail.id is required when guardrail.enabled is true")
    if s.max_refund_amount <= 0:
        errors.append("policy.max_refund_amount must be positive")
    if s.memory_enabled and not s.memory_id:
        errors.append("memory.memory_id is required when memory.enabled is true")
    if errors:
        raise ConfigError("Invalid configuration:\n  - " + "\n  - ".join(errors))
