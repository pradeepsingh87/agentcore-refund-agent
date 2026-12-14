"""Create (or update) the Bedrock Guardrail from guardrail.yaml and publish a version.

Usage:
    python guardrails/create_guardrail.py [--region us-east-1] [--dry-run]

Prints GUARDRAIL_ID and GUARDRAIL_VERSION to export for the agent.
Published versions are immutable: every change creates a new version.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def build_request(spec: dict) -> dict:
    return {
        "name": spec["name"],
        "description": spec.get("description", ""),
        "blockedInputMessaging": spec["blocked_input_message"],
        "blockedOutputsMessaging": spec["blocked_output_message"],
        "contentPolicyConfig": {
            "filtersConfig": [
                {"type": kind, "inputStrength": s["input"], "outputStrength": s["output"]}
                for kind, s in spec.get("content_filters", {}).items()
            ]
        },
        "topicPolicyConfig": {
            "topicsConfig": [
                {"name": t["name"], "definition": t["definition"], "examples": t.get("examples", []), "type": "DENY"}
                for t in spec.get("denied_topics", [])
            ]
        },
        "sensitiveInformationPolicyConfig": {
            "piiEntitiesConfig": [{"type": k, "action": v} for k, v in spec.get("pii", {}).items()]
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--spec", default=str(HERE / "guardrail.yaml"))
    parser.add_argument("--dry-run", action="store_true", help="Print the request, call nothing")
    args = parser.parse_args()

    request = build_request(yaml.safe_load(Path(args.spec).read_text()))
    if args.dry_run:
        print(json.dumps(request, indent=2))
        return

    import boto3

    client = boto3.client("bedrock", region_name=args.region)
    existing = {g["name"]: g["id"] for g in client.list_guardrails()["guardrails"]}
    if request["name"] in existing:
        guardrail_id = existing[request["name"]]
        client.update_guardrail(guardrailIdentifier=guardrail_id, **request)
    else:
        guardrail_id = client.create_guardrail(**request)["guardrailId"]
    version = client.create_guardrail_version(guardrailIdentifier=guardrail_id)["version"]
    print(f"export GUARDRAIL_ID={guardrail_id}\nexport GUARDRAIL_VERSION={version}\nexport GUARDRAIL_ENABLED=true")


if __name__ == "__main__":
    main()
