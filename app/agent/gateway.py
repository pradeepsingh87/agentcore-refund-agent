"""MCP client for AgentCore Gateway.

Two auth modes:
  iam    - SigV4-signed requests with the Runtime's execution role (no token handling)
  bearer - OAuth access token (for example from Cognito or AgentCore Identity)
"""

from __future__ import annotations

from strands.tools.mcp import MCPClient

from settings import Settings


def build_gateway_client(settings: Settings) -> MCPClient:
    gw = settings.gateway
    if gw.auth == "iam":
        # pip install mcp-proxy-for-aws
        from mcp_proxy_for_aws.client import aws_iam_streamablehttp_client

        return MCPClient(
            lambda: aws_iam_streamablehttp_client(
                endpoint=gw.url, aws_region=settings.region, aws_service="bedrock-agentcore"
            )
        )

    from mcp.client.streamable_http import streamablehttp_client

    return MCPClient(lambda: streamablehttp_client(gw.url, headers={"Authorization": f"Bearer {gw.token}"}))


def filter_tools(tools: list, allowlist: list[str]) -> list:
    """Keep only allowlisted tools. Gateway names look like 'Target___tool'."""
    if not allowlist:
        return tools
    allowed = set(allowlist)
    return [t for t in tools if t.tool_name.split("___", 1)[-1] in allowed]
