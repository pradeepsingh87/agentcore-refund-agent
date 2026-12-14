import pytest

from settings import ConfigError, load_settings


def test_default_config_loads(monkeypatch):
    for var in ("TOOLS_MODE", "GUARDRAIL_ENABLED", "MEMORY_ENABLED", "MAX_REFUND_AMOUNT"):
        monkeypatch.delenv(var, raising=False)
    s = load_settings()
    assert s.tools_mode == "local"
    assert s.max_refund_amount == 200
    assert "refund agent" in s.system_prompt.lower()


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("MAX_REFUND_AMOUNT", "500")
    monkeypatch.setenv("MODEL_ID", "us.amazon.nova-pro-v1:0")
    s = load_settings()
    assert s.max_refund_amount == 500
    assert s.model_id == "us.amazon.nova-pro-v1:0"


def test_gateway_mode_requires_url(monkeypatch):
    monkeypatch.setenv("TOOLS_MODE", "gateway")
    monkeypatch.setenv("GATEWAY_URL", "")
    with pytest.raises(ConfigError, match="gateway.url"):
        load_settings()


def test_bearer_requires_token(monkeypatch):
    monkeypatch.setenv("TOOLS_MODE", "gateway")
    monkeypatch.setenv("GATEWAY_URL", "https://example/mcp")
    monkeypatch.setenv("GATEWAY_AUTH", "bearer")
    monkeypatch.setenv("GATEWAY_TOKEN", "")
    with pytest.raises(ConfigError, match="token"):
        load_settings()


def test_guardrail_requires_id(monkeypatch):
    monkeypatch.setenv("GUARDRAIL_ENABLED", "true")
    monkeypatch.setenv("GUARDRAIL_ID", "")
    with pytest.raises(ConfigError, match="guardrail.id"):
        load_settings()


def test_missing_file():
    with pytest.raises(ConfigError, match="not found"):
        load_settings("/nope/agent.yaml")
