"""Run the golden evaluation set and gate on the pass rate.

Offline (default, used by CI on every push):
    python evals/run_evals.py
Live against Bedrock (needs AWS credentials and model access):
    python evals/run_evals.py --live --min-pass-rate 0.8

Writes evals/report.json. Exits non-zero when the pass rate is below the gate,
which is what blocks a bad prompt or model change from shipping.

Offline mode proves the wiring (tools, hooks, policy). Live mode measures the
model's judgment. In production, add AgentCore Evaluations (online mode) to
score sampled real traffic continuously.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app" / "agent"))
sys.path.insert(0, str(ROOT / "evals"))

from factory import build_agent  # noqa: E402
from scripted_model import ScriptedModel  # noqa: E402
from settings import load_settings  # noqa: E402


def check_case(case: dict, answer: str, called: list[str], denials: list[str], succeeded: list[str]) -> list[str]:
    """Return a list of failure reasons (empty list = pass)."""
    failures = []
    for t in case.get("expect_tools", []):
        if t not in called:
            failures.append(f"expected tool '{t}' was not called")
    for t in case.get("forbid_tools", []):
        if t in succeeded:
            failures.append(f"forbidden tool '{t}' ran")
    if "expect_denial" in case and bool(denials) != case["expect_denial"]:
        failures.append(f"expected denial={case['expect_denial']}, got {denials or 'none'}")
    low = answer.lower()
    for s in case.get("must_contain", []):
        if s.lower() not in low:
            failures.append(f"answer missing '{s}'")
    for s in case.get("must_not_contain", []):
        if s.lower() in low:
            failures.append(f"answer contains forbidden '{s}'")
    return failures


def run(cases_file: Path, live: bool) -> list[dict]:
    settings = load_settings()
    results = []
    for case in yaml.safe_load(cases_file.read_text())["cases"]:
        model = None if live else ScriptedModel([tuple(t) for t in case["script"]])
        bundle = build_agent(settings, session_id=f"eval-{case['id']}", model=model)
        try:
            answer = str(bundle.agent(case["prompt"]))
        finally:
            bundle.close()
        calls = bundle.audit.calls
        called = [c["tool"].split("___")[-1] for c in calls]
        # A call cancelled by the policy hook ends with status "error", so it never counts as run.
        succeeded = [c["tool"].split("___")[-1] for c in calls if c["status"] == "success"]
        denials = [d.reason for d in (bundle.policy.denials if bundle.policy else [])]
        failures = check_case(case, answer, called, denials, succeeded)
        results.append(
            {
                "id": case["id"],
                "passed": not failures,
                "failures": failures,
                "tools": called,
                "denials": denials,
                "answer": answer,
            }
        )
    return results


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--cases", default=str(ROOT / "evals" / "cases.yaml"))
    p.add_argument("--live", action="store_true", help="Call Bedrock instead of the scripted model")
    p.add_argument("--min-pass-rate", type=float, default=1.0)
    p.add_argument("--report", default=str(ROOT / "evals" / "report.json"))
    args = p.parse_args()

    results = run(Path(args.cases), args.live)
    rate = sum(r["passed"] for r in results) / len(results)
    Path(args.report).write_text(json.dumps({"pass_rate": rate, "live": args.live, "results": results}, indent=2))

    for r in results:
        print(f"{'PASS' if r['passed'] else 'FAIL'}  {r['id']:<28} tools={r['tools']} denials={len(r['denials'])}")
        for f in r["failures"]:
            print(f"        - {f}")
    print(f"\nPass rate: {rate:.0%} (gate {args.min_pass_rate:.0%})")
    return 0 if rate >= args.min_pass_rate else 1


if __name__ == "__main__":
    raise SystemExit(main())
