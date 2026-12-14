"""A deterministic stand-in for Bedrock, for offline tests and CI.

Each turn is either ("tool", name, input) or ("text", "answer"). The model
replays them in order, so the full Strands loop (tools, hooks, policy
cancellation) runs without AWS credentials or model cost.
"""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import Any

from strands.models import Model


class ScriptedModel(Model):
    def __init__(self, turns: list[tuple]):
        self.turns = list(turns)
        self.seen_messages: list = []

    def update_config(self, **kwargs: Any) -> None:  # pragma: no cover
        pass

    def get_config(self) -> dict:
        return {"model_id": "scripted"}

    async def structured_output(self, *args, **kwargs):  # pragma: no cover
        raise NotImplementedError

    async def stream(self, messages, tool_specs=None, system_prompt=None, **kwargs) -> AsyncGenerator[dict, None]:
        self.seen_messages = messages
        turn = self.turns.pop(0) if self.turns else ("text", "Done.")
        yield {"messageStart": {"role": "assistant"}}
        if turn[0] == "tool":
            _, name, tool_input = turn
            tool_id = f"t{len(self.turns)}-{name}"
            yield {"contentBlockStart": {"start": {"toolUse": {"toolUseId": tool_id, "name": name}}}}
            yield {"contentBlockDelta": {"delta": {"toolUse": {"input": json.dumps(tool_input)}}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "tool_use"}}
        else:
            yield {"contentBlockStart": {"start": {}}}
            yield {"contentBlockDelta": {"delta": {"text": turn[1]}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "end_turn"}}
