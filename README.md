# lambda-cloud-mcp

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![MCP](https://img.shields.io/badge/MCP-compatible-green.svg)](https://modelcontextprotocol.io)

MCP server for [Lambda Labs Cloud API](https://docs.lambda.ai/public-cloud/cloud-api/), the GPU cloud for AI training + inference. 5 tools for AI agents to inventory GPU capacity, launch GPU instances (env-gated, billable), terminate instances (env-gated, destructive), list available instance types + pricing + region availability, and list registered SSH keys.

As of May 2026 Lambda Labs does not ship an official MCP server. There is no comprehensive community Lambda Cloud MCP in the wild. This is the first install-ready Python MCP for the Lambda Cloud control plane.

## The 5 tools

| Tool | Lambda endpoint | Operation |
|---|---|---|
| `list_instances` | GET /instances | List all currently running + pending instances. Read |
| `launch_instance` | POST /instance-operations/launch | Launch one or more GPU instances. Write (env-gated, billable) |
| `terminate_instance` | POST /instance-operations/terminate | Terminate one or more instances. Write (env-gated, destructive) |
| `list_instance_types` | GET /instance-types | List available GPU types, pricing, region capacity. Read |
| `list_ssh_keys` | GET /ssh-keys | List SSH keys registered with the account. Read |

Two env gates:
- `LAMBDA_ALLOW_LAUNCH=true` enables `launch_instance` because every launch bills against the operator's account immediately.
- `LAMBDA_ALLOW_TERMINATE=true` enables `terminate_instance` because terminate destroys the instance plus any non-persisted disk data.

The two gates are SEPARATE on purpose. An operator might want to authorize launches for an autonomous training pipeline but keep terminate gated behind a human review.

## Install

```bash
pip install lambda-cloud-mcp
```

## Configure

```bash
export LAMBDA_CLOUD_API_KEY="your-lambda-cloud-api-key"
export LAMBDA_CLOUD_API_BASE="https://cloud.lambdalabs.com/api/v1"  # optional, default shown
export LAMBDA_ALLOW_LAUNCH="false"      # set "true" to enable launch_instance
export LAMBDA_ALLOW_TERMINATE="false"   # set "true" to enable terminate_instance
```

Generate an API key from the Lambda Cloud dashboard at https://cloud.lambda.ai. The key is sent as `Authorization: Bearer <key>` on every request.

## Run

```bash
lambda-cloud-mcp
```

The server speaks MCP over stdio. Wire it into Claude Desktop, Cursor, Cline, Goose, Continue, Hermes, or any MCP-compatible client:

```json
{
  "mcpServers": {
    "lambda-cloud": {
      "command": "lambda-cloud-mcp",
      "env": {
        "LAMBDA_CLOUD_API_KEY": "your-key-here",
        "LAMBDA_ALLOW_LAUNCH": "false",
        "LAMBDA_ALLOW_TERMINATE": "false"
      }
    }
  }
}
```

## Example queries

Once wired, an agent can:

- "List all my currently running Lambda Cloud instances and tell me how much I'm burning per hour."
- "Find the cheapest region with H100 PCIe availability right now."
- "Launch a single gpu_1x_h100_pcie in us-tx-1 with my 'training' SSH key." (only with `LAMBDA_ALLOW_LAUNCH=true`)
- "Terminate instance i-12345 because the training run finished an hour ago and it's still billing." (only with `LAMBDA_ALLOW_TERMINATE=true`)
- "List my SSH keys so I can confirm 'training' is registered before I launch."

## Why this matters

Lambda Cloud is the canonical GPU rental for AI labs, researchers, and indie ML builders. Every AI training workflow that runs on Lambda needs an inventory + launch + cleanup loop. An MCP that gives agents control over that loop means an autonomous training pipeline can:

1. Check current capacity (list_instances + list_instance_types)
2. Launch the right GPU when training is needed (launch_instance)
3. Tear down the instance the second the run finishes (terminate_instance)

Cost savings story: idle H100 instances run roughly $2-$4/hour. A single agent watching loss curves and terminating idle instances within minutes (not hours) saves $50-$100/day per accidentally-left-running instance. Across an AI lab with dozens of researchers, that's $10,000+/month in waste recovered.

The double env-gate (`LAMBDA_ALLOW_LAUNCH` + `LAMBDA_ALLOW_TERMINATE`) is intentional: it lets an operator authorize the auto-spin-down lane without authorizing the auto-spin-up lane (or vice versa), depending on which direction they're comfortable trusting an agent with.

## Build, test, ship

```bash
pip install -e ".[dev]"
pytest
python -m build
```

## License

MIT. See `LICENSE`.

## Author

Built by Ryan Hammer ([NoBanks Nearby](https://github.com/NoBanks)). One of 25+ production MCP servers shipped to github.com/NoBanks covering field service, commerce, communications, healthcare, dispatching, AI inference, life sciences, HR, CRM, fintech, and GPU cloud.
