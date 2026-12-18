# Architecture decisions
- Python MCP stdio gateway, separate from LM Studio HTTP APIs.
- GitHub Copilot orchestrates and chooses exact model/instance; gateway enforces policy and reports facts.
- Static allowlist registry in YAML; no network scanning or registry database.
- Native LM Studio REST for inventory/loading when supported; OpenAI-compatible API for inference where appropriate. Detect versions/capabilities per instance.
- One active task per instance by default. No model or instance substitution; idle-model eviction is permitted only under the configured managed lifecycle policy and existing workload safeguards.
- A local HTTP endpoint is acceptable for loopback only. Remote instances require approved TLS/authentication.
- Task state durability, cancellation semantics, and queued execution must be explicitly implemented and tested, not inferred from a synchronous HTTP call.
- Gates 00-06 are sequential, with human approval between them.
- A future Internal Resource Gateway will remain logically and operationally separate from the LM Studio Inference Gateway. Resource access must not depend on any model and inference tools must not inherit unrestricted filesystem or network permissions.
- Resource-provider interfaces, identity and authorisation, audit logging, and configuration will remain independent extension areas. See `docs/internal-resource-architecture.md`.
- Future resource gates require separate approvals and must not alter the validated LM-00 environment or LM Studio instance registry.
- LM-03A maintains independent in-process readiness evidence and capacity reservations. Instances default to SHARED_UNVERIFIED; TRUSTED_EXCLUSIVE is an administrator-declared operating assumption, not technically verified exclusivity.
- Capacity reservations are single-process, in-memory safeguards. They do not provide cross-process or network-wide guarantees and must not be represented as persisted state.
- LM-03B operator-managed provisioning treats installed LM Studio models as approved candidates for loading attempts. Unknown RAM/VRAM is reported as OPERATOR_PROVISIONED_UNVERIFIED and does not independently block loading; explicit insufficiency can block it. The 16 GB model-size guideline is informational, not an automatic size rejection. Model acquisition remains operator-managed.
- LM-03B.R3 adds explicit per-instance model residency policy. `RETAIN_LOADED` is the default; `MANAGED_IDLE_EVICTION` requires both `TRUSTED_EXCLUSIVE` and `allow_automatic_unloading: true`. The effective `local-primary` configuration enables managed eviction.
- Lifecycle decisions use gateway-tracked workloads, reservations and operation state only. The gateway cannot observe external applications or their prompt activity, and TRUSTED_EXCLUSIVE remains an administrator-declared assumption.
- Idle loaded models may be unloaded only after active, reserved, unresolved and recovery-required workloads are excluded. If multiple idle candidates exist without a safe basis to choose, eligibility is UNKNOWN and no unload is attempted. Loading and unloading are serialized per instance, use bounded HTTP requests and reconcile runtime inventory without retrying uncertain requests.
- Reservation protection, lifecycle operation records and coordination are in-memory and single-process. They do not survive restart or coordinate separate gateway processes; no database or automatic model acquisition is introduced.
- LM-04 task execution is synchronous, bounded and process-local. `submit_task` uses the caller-selected model through `/v1/chat/completions`; task IDs are fingerprinted for in-process idempotency, and JSON results are validated with the supplied JSON Schema. `task_status` reports gateway knowledge without claiming durable history. Cancellation is unsupported and uncertain inference outcomes remain protected through the reservation manager.
- The task path delegates model preparation to the existing reservation manager. Under `TRUSTED_EXCLUSIVE` and `MANAGED_IDLE_EVICTION`, with `allow_automatic_unloading: true`, it may unload one confirmed eligible idle model before loading the exact selected model. Protected workloads, unresolved operations, `RETAIN_LOADED`, ambiguous idle-model selection, and explicit resource insufficiency remain blocking conditions. Unknown RAM/VRAM telemetry alone does not block operator-provisioned models when policy permits loading. Response, prompt, schema, output-token and duration limits are enforced before returning results. Live inference is not part of offline validation.
- LM-04.F2 adds a per-task `allow_model_lifecycle_changes` restriction (default `true`). When `false`, the task skips model preparation, requires the selected model to be loaded and ready, activates its existing reservation before a fresh inventory check, and preserves reservation recovery protection when residency is uncertain. It does not alter instance lifecycle policy or permit model/instance substitution.

## MCP tool inventory

The gateway registers 15 stdio tools:

- Discovery and readiness: `list_instances`, `instance_health`, `list_models`, `model_info`, `instance_readiness`.
- Reservations: `reserve_instance`, `renew_reservation`, `release_reservation`.
- Lifecycle: `model_load_eligibility`, `idle_model_eligibility`, `unload_idle_model`, `load_model`.
- Tasks: `submit_task`, `task_status`, `cancel_task`.

`submit_task` is the preferred gateway-managed reservation path. `allow_model_lifecycle_changes=false` requires the exact selected model to be loaded and prevents task-initiated loading or unloading.

## Skill packaging

The accepted repository source is `skills/lmstudio-local-delegation/SKILL.md`. The existing workspace copy is `.github/skills/lmstudio-local-delegation/SKILL.md`.

`scripts/build-skill-package.py`, `packaging/skill-source-baseline.json` and `packaging/skill-package-allowlist.json` implement deterministic, offline package validation and immutable release-directory publication.

Packaging does not install or activate the Skill. LM-07 release candidates remain separate from release approval and installation approval.

## Documentation boundary

The user guide, operator guide and architecture assets describe implemented behavior and accepted limitations.

The management UI and Docker roadmap documents describe future proposals only. They do not represent implemented authentication, deployment, persistent coordination or provider-isolation infrastructure.
