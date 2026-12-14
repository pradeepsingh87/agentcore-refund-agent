"""Structured audit trail: one JSON line per tool call."""

from __future__ import annotations

import json
import logging
import time

from strands.hooks import AfterToolCallEvent, BeforeToolCallEvent, HookProvider, HookRegistry

log = logging.getLogger("agent.audit")


class AuditHook(HookProvider):
    def __init__(self, session_id: str = "local"):
        self.session_id = session_id
        self.calls: list[dict] = []
        self._started: dict[str, float] = {}

    def register_hooks(self, registry: HookRegistry, **_: object) -> None:
        registry.add_callback(BeforeToolCallEvent, self.before)
        registry.add_callback(AfterToolCallEvent, self.after)

    def before(self, event: BeforeToolCallEvent) -> None:
        self._started[event.tool_use["toolUseId"]] = time.perf_counter()

    def after(self, event: AfterToolCallEvent) -> None:
        tool_id = event.tool_use["toolUseId"]
        elapsed = time.perf_counter() - self._started.pop(tool_id, time.perf_counter())
        record = {
            "event": "tool_call",
            "session_id": self.session_id,
            "tool": event.tool_use["name"],
            "input": event.tool_use.get("input"),
            "status": (event.result or {}).get("status"),
            "latency_ms": round(elapsed * 1000, 1),
        }
        self.calls.append(record)
        log.info(json.dumps(record, default=str))
