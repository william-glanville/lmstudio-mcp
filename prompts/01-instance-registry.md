# GATE LM-01: Instance registry and connectivity

Implement **LM-01 only**, after LM-00 approval. Read AGENTS.md and prior handback; inspect actual source and git status first.

## Deliver
- Pydantic configuration schema and YAML loader for explicit instance allowlist. Reject duplicate IDs, malformed URLs, unsafe remote plain HTTP, invalid timeouts/concurrency, and embedded secrets. Loopback HTTP permitted.
- Read-only async HTTP health adapter with per-instance timeout, auth-token environment reference, TLS verification, and states ONLINE/OFFLINE/DEGRADED/AUTHENTICATION_FAILED/INCOMPATIBLE/UNKNOWN. Do not log tokens.
- MCP stdio server with `list_instances` and `instance_health` tools; correct structured errors. No network scanning or dynamic endpoint guessing.
- Unit tests with mocked HTTP for healthy, offline, auth failure, malformed config, disabled instance, timeout, TLS errors, duplicate IDs, and mixed healthy/unhealthy instances.
- If local LM Studio is running, a read-only health smoke test; otherwise NOT RUN.

## Constraints
No model loading, inference, remote probing outside configured endpoints, database or repo mutation beyond this project. Do not proceed to LM-02.

## Handback
Exact files, tool contracts, test output, live health status, limitations, and approval request for LM-02.
