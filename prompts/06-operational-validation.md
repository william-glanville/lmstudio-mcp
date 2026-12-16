# GATE LM-06: Operational hardening and acceptance

Implement **LM-06 only** after LM-05 approval. Inspect source, git status and all prior gate evidence.

## Deliver
- Configurable instance concurrency (default 1), deterministic busy/queue semantics, load-operation coordination, no silent task loss.
- Redacted structured logs with task ID, instance/model, timestamps, outcome, duration and measured usage where supported.
- End-to-end mock suite: multiple instances, duplicate models, offline node, auth/TLS failure, concurrent loads, task timeout, invalid structured output, cancellation, no model substitution, no eviction.
- Live local smoke test only with explicit approval: enumerate, select, load if safe, infer, validate result. Record actual LM Studio version, model ID and timings.
- Update README, Windows runbook, troubleshooting, security boundary and operational limitations.

## Constraints
No LAN scanning, public exposure, certificate bypass, repository mutation by local model, database changes, commits or pushes. Do not claim multi-host LIVE PASS from mocks.

## Handback
Complete evidence matrix: STATIC/MOCK/LIVE CONNECTION/LIVE INFERENCE/SKILL/SECURITY, actual failures, limitations and final PASS/PASS_WITH_LIMITATIONS/BLOCKED/FAIL.
