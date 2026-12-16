# GATE LM-04: Task execution and structured output

Implement **LM-04 only** after LM-03 approval. Inspect current project, APIs and git status.

## Deliver
- `submit_task` with explicit task ID, instance ID, model ID, bounded prompt/input, output mode, timeout and output size. Never substitute a model or endpoint.
- `task_status` and `cancel_task` with truthful state semantics; implement actual asynchronous background lifecycle only if persistence and cancellation can be supported. Otherwise expose synchronous execution and mark async unsupported, not fake success.
- Structured JSON response validation using requested JSON schema; report invalid output without silent repair.
- Separate connection, loading, inference and overall timeouts; no prompt logging by default.
- Error codes for instance/model unavailable, busy, load blocked, context exceeded, inference failed, timeout, invalid output and cancellation unsupported.
- Mock tests for all lifecycle transitions, selected model consistency, malformed JSON, timeout, offline instance, concurrent requests and errors.

## Constraints
No repository-write or arbitrary shell/database tools for local models. No live inference without explicit approval. Do not proceed to LM-05.

## Handback
Exact tool schemas, implemented vs unsupported lifecycle features, test evidence and next-gate request.
