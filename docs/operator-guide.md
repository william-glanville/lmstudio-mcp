# LM Studio MCP Gateway operator guide

## Scope

This guide describes implemented procedures and manual operator actions. It does not provide undocumented force-release, persistence or administrative controls.

## Gateway startup

The configured stdio server is:

```text
.venv\Scripts\python.exe -m lmstudio_mcp.server
```

Do not start a second production gateway while one is authoritative. A second process cannot share reservations or task history.

## Instance registry

The effective registry is resolved relative to the gateway module:

1. `config/instances.yaml`
2. `config/instances.example.yaml` fallback

Never commit real credentials. Use `credential_env` and environment variables for bearer-authenticated instances.

## Operating modes

- `TRUSTED_EXCLUSIVE`: administrator-declared assumption.
- `SHARED_UNVERIFIED`: conservative default blocking new workload admission.

The gateway cannot observe external LM Studio clients or prove physical exclusivity.

## Lifecycle policies

- `RETAIN_LOADED`: prevents task-initiated unload of loaded models.
- `MANAGED_IDLE_EVICTION`: may unload a gateway-confirmed idle model under the existing protection conditions.

Managed eviction additionally requires `TRUSTED_EXCLUSIVE`, automatic unloading enabled, valid reservation ownership and no active, reserved, unresolved or recovery-required workload.

## Capacity and reservations

The effective capacity is `max_concurrent_tasks`. Reservations are process-local and may become `RESERVED`, `ACTIVE`, `RELEASED`, `EXPIRED` or `RECOVERY_REQUIRED`.

Lease expiry does not prove inference stopped.

## Health and readiness

Use `list_instances`, `instance_health`, `list_models`, `model_info` and `instance_readiness`.

Readiness is evidence for the selected model and instance. It does not prove external workload absence.

## Task diagnostics

`submit_task` reports:

- Task state
- Failure category and reason
- Reservation status
- `allow_model_lifecycle_changes`
- Loading, unloading and inference flags
- Execution metadata

`task_status` is process-local. `cancel_task` does not confirm cancellation.

## RECOVERY_REQUIRED handling

When an operation is uncertain:

- Do not retry automatically.
- Do not force-release the reservation.
- Do not restart LM Studio.
- Do not restart the gateway to fabricate recovery.
- Preserve instance-local restrictions.
- Inspect fresh inventory and readiness separately.

## Safe restart procedure

Before a separately approved restart:

1. Record active tasks and reservations where observable.
2. Pause new submissions.
3. Confirm no active, unresolved or recovery-required operation.
4. Preserve configuration and logs.
5. Replace only the identified gateway process.
6. Verify fresh health, inventory and readiness.
7. Do not reconstruct historical reservations speculatively.

## Configuration backup

Back up:

- `config/instances.yaml`
- `.mcp.json`
- `.vscode/mcp.json`
- Accepted source and workspace Skill
- Packaging manifests and releases

Never back up real credentials into repository evidence.

## Troubleshooting

| Symptom | Response |
|---|---|
| Instance offline | Inspect health and endpoint configuration; do not scan or fail over silently |
| Model not loaded | Inspect inventory; do not load unless authorised |
| Instance busy | Respect capacity; do not queue or bypass controls |
| RECOVERY_REQUIRED | Preserve restrictions and obtain separate recovery approval |
| Invalid JSON | Report schema failure; do not repair or regenerate silently |
| Truncated output | Report length/truncation; do not substitute reasoning text |
| MCP tool missing | Inspect client configuration and protocol discovery; do not modify gateway to mask client problems |

## Security boundaries

No arbitrary shell, repository-write, database, unrestricted filesystem or network-scanning tools are exposed to delegated models. Authentication headers are constructed by the gateway and must not enter prompts or reports.
