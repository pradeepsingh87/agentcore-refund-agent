# Production-ready AI agent on AWS: Strands + AgentCore + MCP Gateway + Policy + Guardrails

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)

A small but complete reference agent that shows the four layers a production agent needs,
and how to test each one without an AWS bill:

| Layer | What it does here | AWS service |
|---|---|---|
| **Reasoning** | Strands agent loop, one YAML config | Strands Agents SDK + Amazon Bedrock |
| **Tools** | `lookup_order`, `search_refund_policy`, `issue_refund` exposed as MCP tools | AgentCore Gateway (Lambda target) |
| **Control** | Refunds only for role `refund-agent`, under $200, inside 30 days | AgentCore Policy (Cedar) + local mirror hook |
| **Safety & quality** | Prompt-attack and PII filters, golden-set evals in CI | Bedrock Guardrails + AgentCore Evaluations |

The scenario is a customer-support **refund agent**: low-risk reads, one high-risk write.
That shape (read freely, write under policy) is the same for most enterprise agents.

```
User ─▶ AgentCore Runtime (Strands agent)
           │  model call ──▶ Bedrock (+ Guardrail)
           │  tool call  ──▶ AgentCore Gateway ──▶ Policy check (Cedar) ──▶ Lambda target
           └─ traces ──────▶ AgentCore Observability ──▶ Evaluations (online)
```

## Quick start (no AWS needed)

```bash
git clone <this repo> && cd agentcore-refund-agent
python -m venv .venv && source .venv/bin/activate
make install
make test     # 35 unit + end-to-end tests through the real Strands loop
make evals    # golden-set evaluation with a scripted model
```

The offline tests run the full Strands loop with `evals/scripted_model.py` in place of
Bedrock, so tool wiring, hooks and policy denials are proven on every push.

## Run against Bedrock locally

```bash
export AWS_REGION=us-east-1
make run      # serves POST /invocations on :8080
curl -s localhost:8080/invocations -H 'content-type: application/json' \
  -d '{"prompt":"Order ORD-1001 arrived broken, please refund it."}' | jq
curl -s localhost:8080/invocations -H 'content-type: application/json' \
  -d '{"prompt":"Refund ORD-1002 for $349."}' | jq      # denied by policy -> escalation
```

The response includes `answer`, `tools_called`, `policy_denials` and `stop_reason`.

## Deploy to AgentCore Runtime

This repo uses the **AgentCore CLI** (`npm install -g @aws/agentcore`, Node 20.12+, Python 3.10+, `uv`).

```bash
# 1. Scaffold a CLI project once, then drop this agent into it
agentcore create --name RefundAgent --template agent-python-strands
rm -rf RefundAgent/app/agent && cp -r app/agent RefundAgent/app/agent
cd RefundAgent

# 2. Test locally with hot reload and the Agent Inspector
agentcore dev --mode browser

# 3. Deploy and invoke
agentcore deploy
agentcore invoke --runtime agent --payload '{"prompt":"Refund ORD-1001, it arrived broken."}'
```

### Add the Gateway (MCP tools)

```bash
make package-lambda                     # build/refund-tools-lambda.zip
# create a Lambda from the zip (Python 3.12, handler handler.lambda_handler,
# env ORDERS_DATA_FILE=/var/task/orders.json), then:
agentcore add gateway --name RefundGateway
agentcore add gateway-target --name RefundTools --type lambda-function-arn \
  --lambda-arn <LAMBDA_ARN> --tool-schema-file ../gateway/tools.json --gateway RefundGateway
agentcore deploy
```

Then set `TOOLS_MODE=gateway` and `GATEWAY_URL=<gateway>/mcp`. Tools arrive as
`RefundTools___issue_refund`; the agent strips the prefix and applies `tools.allowlist`.

### Add Policy, Guardrails, Memory, Evaluations

| Capability | How |
|---|---|
| Policy | Create a policy engine from `policy/refund_policy.cedar` (or paste its English rule into natural-language authoring), associate it with the Gateway in **log-only** mode, review decisions, then **enforce**. |
| Guardrails | `python guardrails/create_guardrail.py` prints `GUARDRAIL_ID` / `GUARDRAIL_VERSION`; set `GUARDRAIL_ENABLED=true`. |
| Memory | `agentcore add memory`, then `MEMORY_ENABLED=true` and `AGENTCORE_MEMORY_ID`. |
| Evaluations | Keep `evals/cases.yaml` as the pre-release gate; enable AgentCore Evaluations online mode on the Runtime to score sampled live traffic and alarm in CloudWatch. |

## Configuration

Everything is in [`app/agent/config/agent.yaml`](app/agent/config/agent.yaml); any value can be
overridden by environment variable (see [`.env.example`](.env.example)). Invalid combinations
(for example gateway mode without a URL) fail at start-up, not on the first request.

| Variable | Default | Purpose |
|---|---|---|
| `MODEL_ID` | Claude Sonnet 4.5 inference profile | Any Bedrock model you can call |
| `TOOLS_MODE` | `local` | `local` Python tools or `gateway` MCP tools |
| `GATEWAY_AUTH` | `iam` | SigV4 (`iam`) or OAuth (`bearer`) to the Gateway |
| `MAX_REFUND_AMOUNT` | `200` | Local policy mirror limit (keep equal to the Cedar rule) |
| `GUARDRAIL_ENABLED` | `false` | Attach a Bedrock Guardrail to every model call |
| `MEMORY_ENABLED` | `false` | AgentCore Memory session manager |

## CI/CD

| Workflow | Trigger | What it checks |
|---|---|---|
| `ci.yml` | push, PR | Ruff lint · tests on Python 3.10/3.12/3.13 with an 80% coverage gate · offline evals at 100% · tool schema, guardrail dry run, Lambda packaging |
| `live-evals.yml` | manual, weekly | Golden set against real Bedrock via GitHub OIDC, gate 80%. Set repo variable `AWS_ROLE_ARN` to enable; skips otherwise. |
| `cd.yml` | manual only | Re-runs tests and offline evals, then deploys with AWS keys from repository secrets: Guardrail (optional), the Gateway Lambda target, and the agent on AgentCore Runtime, then a smoke test. |

### Deploying with `cd.yml`

Add these under **Settings → Secrets and variables → Actions → Secrets**, then run **Actions → CD (manual deploy to AWS) → Run workflow**:

| Secret | Needed | What it is |
|---|---|---|
| `AWS_ACCESS_KEY_ID` | always | Access key of the deploy identity |
| `AWS_SECRET_ACCESS_KEY` | always | Its secret key |
| `AWS_SESSION_TOKEN` | only for temporary keys | Session token; temporary keys expire, so prefer a dedicated deploy user's keys or OIDC |
| `LAMBDA_EXECUTION_ROLE_ARN` | when deploying the Lambda | Role the tools Lambda runs as (basic execution permissions) |
| `GATEWAY_URL` | optional | AgentCore Gateway MCP endpoint; when set, the agent uses gateway mode |
| `GUARDRAIL_ID` | optional | Existing guardrail to attach when the run does not create one |

The workflow writes non-secret settings (model, gateway URL, guardrail id) to `app/agent/config/runtime.env` inside the deployment; real environment variables always override it. Create GitHub Environments named `staging` and `production` to require an approval before a deploy runs.

## Repository layout

```
app/agent/            AgentCore Runtime code (copy into a CLI project's app/agent)
  main.py             entrypoint: BedrockAgentCoreApp, request -> agent -> response
  settings.py         YAML + env config, validated at cold start
  factory.py          builds model, tools, hooks, memory from settings
  gateway.py          MCP client for AgentCore Gateway (IAM or bearer), tool allowlist
  hooks/policy_hook.py  deterministic refund policy, cancels tool calls before they run
  hooks/audit_hook.py   one JSON line per tool call
  tools/store.py      pure business logic shared with the Lambda target
  tools/local_tools.py  Strands @tool wrappers
gateway/              Lambda target + MCP tool schema
policy/               Cedar policy for AgentCore Policy
guardrails/           Guardrail spec + create/update script
evals/                golden cases, scripted model, eval runner with a pass-rate gate
tests/                unit + end-to-end tests (no AWS)
```

## What to watch for

- **The model is not your security boundary.** Put rules in Policy and hooks, where a prompt cannot argue with them.
- **Derive the caller's role from the verified token**, never from the request body (the body value exists for local tests only).
- **Start Policy in log-only mode.** Over-blocking is a production incident too.
- **Keep the local mirror and the Cedar rule in sync**, or tests will pass while production denies.
- **Evals gate releases.** A prompt edit is a code change; it goes through the same pipeline.

## License

MIT
