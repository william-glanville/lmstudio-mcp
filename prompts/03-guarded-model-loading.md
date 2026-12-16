# GATE LM-03: Guarded automatic model loading

Implement **LM-03 only** after LM-02 approval. Inspect actual APIs, source, tests and git status.

## Deliver
- `load_model(instance_id, model_id)` for installed models only, with enabled/healthy/auth/capability/resource/active-task checks.
- Per-instance load lock, readiness polling, timeout and structured diagnostics. Reuse already-loaded model.
- Default `allow_automatic_loading=true` only where configured. **Never automatically unload/evict another model**. If loading may disrupt work or resource sufficiency is unknown, fail closed with MODEL_LOAD_BLOCKED and clear evidence.
- `unload_model` must remain denied by default and require explicit authorisation, no active dependent tasks, and an instance policy permitting it.
- Mock tests: already loaded, successful load, absent model, active work, insufficient/unknown memory, conflicting load, timeout, auth failure, auto-unload denied, readiness not confirmed.

## Constraints
Do not perform live load/unload without explicit user approval for that specific test. No inference implementation. No LM-04 without approval.

## Handback
Safeguards, exact test results, live operations performed/not performed, and next-gate request.
