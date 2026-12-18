# LM Studio MCP Gateway

<img src="docs/assets/lmstudio-mcp-hero.svg" alt="GitHub Copilot delegates through the LM Studio MCP Gateway to managed inference instances" width="1600">

**Status:** LM-00 through LM-06 are accepted with documented limitations. LM-05.V demonstrated controlled Skill-driven live delegation. LM-06 is accepted offline with live operational verification deferred. LM-07 provides deterministic, validated Skill release candidates.

## Table of contents

- [Overview](#overview)
- [Implementation status](#implementation-status)
- [Key capabilities](#key-capabilities)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [MCP tools](#mcp-tools)
- [User and operator guides](#user-and-operator-guides)
- [Security](#security)
- [Validation](#validation)
- [Known limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Documentation index](#documentation-index)

## Overview

GitHub Copilot selects the task, exact instance and exact model. The MCP gateway validates admission, coordinates reservations and model residency, and executes bounded task requests against LM Studio.

The gateway does not silently substitute an instance or model. Copilot remains responsible for independently reviewing generated results.

Repository Skill source: `skills/lmstudio-local-delegation/SKILL.md`.

## Implementation status

| Area | Evidence |
|---|---|
| Instance registry and health | Implemented; mocked and live health evidence |
| Inventory and readiness | Implemented; isolated and live inventory evidence |
| Reservations | Implemented; offline concurrency evidence |
| Managed model lifecycle | Implemented; offline and controlled live switching evidence |
| Bounded task execution | Implemented; structured output and live task evidence |
| Delegation Skill | Implemented and accepted with limitations |
| Skill packaging | Implemented; deterministic release candidates verified |
| Live multi-instance operations | NOT VERIFIED |
| Management UI | Proposed only |
| Docker deployment | Proposed only |

## Key capabilities

- 15-tool stdio MCP gateway.
- Explicit instance and model selection.
- Read-only health and inventory tools.
- Process-local workload reservations.
- Managed loading and idle-model eviction under configured policy.
- Bounded synchronous text and JSON task execution.
- JSON Schema validation and truncation detection.
- Instance-local failure isolation.
- Offline network guards and isolated MCP testing.

## Architecture

![Current MCP gateway architecture](docs/assets/lmstudio-mcp-architecture.svg)

Copilot communicates with the gateway over stdio. The gateway uses HTTPX for the configured LM Studio endpoints and maintains process-local reservation and task state. LM Studio remains the inference provider.

See [architecture decisions](docs/architecture.md).

## Quick start

Use Python 3.15 and the repository virtual environment:

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe -m pytest
```

For native VS Code MCP configuration, use `.mcp.json`:

```json
{
  "mcpServers": {
    "lmstudio-mcp": {
      "type": "stdio",
      "command": "D:\\GitHub\\lmstudio-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "lmstudio_mcp.server"],
      "tools": ["*"]
    }
  }
}
```

See [docs/setup-windows.md](docs/setup-windows.md).

## MCP tools

Discovery and readiness: `list_instances`, `instance_health`, `list_models`, `model_info`, `instance_readiness`.

Reservations: `reserve_instance`, `renew_reservation`, `release_reservation`.

Lifecycle: `model_load_eligibility`, `idle_model_eligibility`, `unload_idle_model`, `load_model`.

Task execution: `submit_task`, `task_status`, `cancel_task`.

## User and operator guides

- [User guide](docs/user-guide.md)
- [Operator guide](docs/operator-guide.md)
- [Skill packaging](docs/skill-packaging.md)
- [Windows setup](docs/setup-windows.md)

## Security

- Never commit credentials or put them in task prompts.
- Do not delegate restricted material without applicable authorisation.
- Delegated models receive no arbitrary shell, database, filesystem-write or network-scanning tools.
- `TRUSTED_EXCLUSIVE` is administrator-declared and does not technically exclude external LM Studio clients.
- Reservations and task history are process-local.
- Reliable cancellation and durable asynchronous execution are not implemented.

## Validation

- LM-04: ACCEPTED_WITH_LIMITATIONS.
- LM-05: ACCEPTED_WITH_LIMITATIONS.
- LM-05.V.E1: PASS.
- LM-06: ACCEPTED_WITH_LIMITATIONS; LM-06.V deferred.
- LM-07: release-candidate packaging verified.

The historical LM-05.V inference request count remains an accepted evidence limitation.

## Known limitations

- Python compatibility is assessed for the accepted Python 3.15 baseline.
- A gateway restart loses process-local task and reservation state.
- Live concurrent multi-instance inference is not verified.
- Cancellation is not confirmed from a disconnected client.
- External model residency changes cannot be observed.
- Package installation and invocation are pending separate approval.

## Roadmap

- [Management UI proposal](docs/roadmap-management-ui.md)
- [Docker deployment proposal](docs/roadmap-docker-deployment.md)
- [Internal-resource architecture](docs/internal-resource-architecture.md)

These roadmap documents describe future work and do not represent implemented capabilities.

## Documentation index

- [Architecture decisions](docs/architecture.md)
- [Validation matrix](docs/validation-matrix.md)
- [LM-04 acceptance](docs/LM-04-Acceptance.md)
- [LM-05 acceptance](docs/LM-05-Acceptance.md)
- [LM-06 acceptance](docs/LM-06-Acceptance.md)
- [LM-05 skill documentation](docs/lm05-copilot-skill.md)
- [LM-05 scenario matrix](docs/lm05-scenario-matrix.md)
