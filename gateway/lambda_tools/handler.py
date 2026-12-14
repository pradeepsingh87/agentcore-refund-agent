"""AgentCore Gateway Lambda target for the refund tools.

The Gateway turns this function into MCP tools. It passes:
  event                       -> the tool's arguments
  context.client_context.custom['bedrockAgentCoreToolName']
                              -> '<TargetName>___<tool_name>'

Package with `make package-lambda` (copies tools/store.py and the data file).
"""

from __future__ import annotations

import json
import logging

from store import create_refund, get_order, search_policy

log = logging.getLogger()
log.setLevel(logging.INFO)

DELIMITER = "___"


def _tool_name(context) -> str:
    custom = getattr(getattr(context, "client_context", None), "custom", None) or {}
    full = custom.get("bedrockAgentCoreToolName", "")
    return full.split(DELIMITER, 1)[-1]


def lambda_handler(event, context):
    name = _tool_name(context)
    args = event if isinstance(event, dict) else {}
    log.info(json.dumps({"tool": name, "args": args}))

    if name == "lookup_order":
        return get_order(str(args.get("order_id", "")))
    if name == "search_refund_policy":
        return {"results": search_policy(str(args.get("query", "")))}
    if name == "issue_refund":
        # The Gateway's AgentCore Policy has already allowed this call;
        # the function still validates business rules (never trust the caller).
        return create_refund(
            str(args.get("order_id", "")),
            float(args.get("amount", 0)),
            str(args.get("reason", "")),
        )
    return {"error": f"unknown tool '{name}'"}
