# LM Studio MCP Gateway user guide

## Introduction

GitHub Copilot selects the task, model and instance. The MCP gateway validates admission, manages reservations and model residency, and executes bounded requests through LM Studio.

The gateway is not a database, report-builder or filesystem tool and does not provide persistent task queues.

## Responsibilities

| Component | Responsibility |
|---|---|
| GitHub Copilot | Explicit instance/model selection, data-authorisation decision and independent result review |
| MCP gateway | Admission, reservation, lifecycle coordination and bounded inference execution |
| LM Studio | Model residency and chat-completion generation |
| Operator | Instance configuration, model provisioning and runtime approvals |

## Prerequisites

- Windows 10 or 11.
- Python 3.15.2 validated environment.
- An operator-approved LM Studio instance and model.
- VS Code with GitHub Copilot and native MCP support.
- The repository virtual environment in `.venv`.

Live inference and model operations require separate gate authorisation.

## Initial setup

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe -m pytest
```

Native workspace configuration:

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

Do not add `cwd`, credentials or a duplicate server registration.

## Discovering instances and models

- `list_instances`: configured instances.
- `instance_health`: health of one explicitly configured instance.
- `list_models`: installed and loaded inventory.
- `model_info`: metadata for an exact model.
- `instance_readiness`: selected-model readiness, capacity and workload state.

## Preparing a bounded task

`submit_task` preferred arguments:

Required:

- `task_id`
- `instance_id`
- `model_id`
- `prompt`
- `output_mode`
- `timeout_seconds`
- `max_output_tokens`

Optional:

- `json_schema`
- `reservation_id`
- `owner_credential`
- `allow_model_lifecycle_changes`

Use `allow_model_lifecycle_changes=false` when the selected model must already be loaded and task-initiated loading or unloading is prohibited.

## Text task example

```json
{
  "task_id": "read-only-example-001",
  "instance_id": "local-primary",
  "model_id": "nvidia/nemotron-3-nano-4b",
  "prompt": "Review the supplied public SQL text for join, filtering and ambiguity risks. Do not claim execution.",
  "output_mode": "text",
  "timeout_seconds": 120,
  "max_output_tokens": 1024,
  "allow_model_lifecycle_changes": false
}
```

## Structured JSON example

```json
{
  "task_id": "json-example-001",
  "instance_id": "local-primary",
  "model_id": "nvidia/nemotron-3-nano-4b",
  "prompt": "Calculate the sum and count of [4, 7, 9]. Independently verify the arithmetic.",
  "output_mode": "json",
  "timeout_seconds": 120,
  "max_output_tokens": 1024,
  "allow_model_lifecycle_changes": false,
  "json_schema": {
    "type": "object",
    "properties": {
      "numbers": {"type": "array", "items": {"type": "integer"}},
      "sum": {"type": "integer"},
      "count": {"type": "integer"}
    },
    "required": ["numbers", "sum", "count"],
    "additionalProperties": false
  }
}
```

## Status and failure handling

Use `task_status` for process-local task state. Task history and reservations do not survive gateway restart.

Use `cancel_task` only to observe cancellation limitations. It does not confirm that inference stopped.

States include `COMPLETED`, `FAILED`, `TIMED_OUT` and `RECOVERY_REQUIRED`. Do not automatically retry uncertain inference or reuse a task ID for different content.

## Examples

### Read-only SQL

The model may identify join, filtering or assumption risks, but must not claim database execution or execution-plan evidence.

### SSRS RDL

The model may inspect supplied XML structure and expressions, but must not claim Report Builder preview or deployment occurred.

### FastAPI tests

The model may propose pytest cases, but must not claim tests ran or modify repository files.

### Structured JSON classification

Supply a caller-owned JSON Schema, then independently review both schema correctness and factual correctness.

### Restricted lifecycle execution

Set `allow_model_lifecycle_changes=false` and require the exact model to be loaded. This does not change global instance policy.

## Provenance

Use:

- `MODEL_GENERATED`
- `INDEPENDENTLY_VERIFIED`
- `NOT_VERIFIED`
- `TOOL_EXECUTED`
- `TEST_EXECUTED`

A schema-valid result is not automatically factually correct.
