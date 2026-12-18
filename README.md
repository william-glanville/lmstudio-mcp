# LM Studio Multi-Instance MCP Gateway

**Status:** LM-00 through LM-05 are complete with documented limitations. LM-05.V and LM-05.V.E1 completed live-delegation and evidence reconciliation; LM-06 is the current offline operational-hardening gate. Live inference and model lifecycle operations require separate gate approval.

## Architecture
Python 3.15, official MCP Python SDK (stdio), HTTPX for LM Studio APIs, Pydantic for validation, pytest for tests. Python 3.15.2 is the validated interpreter. One configured local instance first; additional allowlisted network instances later. GitHub Copilot chooses both instance and model; gateway validates and executes without silent substitution.

## Workflow
1. Open this folder in VS Code. Read `AGENTS.md`.
2. Submit `prompts/00-project-setup.md` to GitHub Copilot Agent.
3. Review the LM-00 handback, then submit `prompts/00A-internal-resource-provisioning.md` for the LM-00.A architecture-only gate.
4. Review the LM-00.A handback, then submit `prompts/01-instance-registry.md` only after separate approval.
5. Continue sequentially through `prompts/06-operational-validation.md`, approving each gate independently.
6. `prompts/07-skill-package.md` describes the reusable delegation Skill handback and packaging after LM-05.

## Initial setup (after Gate 00)
Use a Python 3.15 virtual environment, install the project in editable mode with test dependencies, and run pytest. Gate 00 owns dependency selection and lock/pinning. Do not assume this scaffold is executable before Gate 00.

## Configuration
See `config/instances.example.yaml`. Never commit real tokens or secrets. For remote instances, use approved TLS and authentication; do not bypass certificate verification. Do not network scan.

## LM-01 instance registry

LM-01 provides Pydantic validation and loading of an explicit instance allowlist, read-only HTTP health checks and two MCP stdio tools:

- `list_instances`: lists configured instances without network access.
- `instance_health`: checks only one explicitly configured and enabled instance.

The health adapter does not load or unload models and does not infer or scan endpoints. MCP tool discovery and live health remain separate from offline tests.

## LM-03A readiness and reservations

LM-03A provides read-only readiness reporting and in-process workload reservations:

- `instance_readiness`
- `reserve_instance`
- `renew_reservation`
- `release_reservation`
- `model_load_eligibility`

Instances default to `SHARED_UNVERIFIED`, which blocks new workload admission. `TRUSTED_EXCLUSIVE` is an administrator-declared assumption and is not technically verified exclusivity. Reservations exist only within one MCP gateway process; a restart or second gateway process cannot recover or share them. No model loading or inference is implemented.

## LM-03B controlled model loading

LM-03B implements the `load_model` MCP tool with reservation ownership validation, LM-03A eligibility reuse, instance-scoped loading coordination, readiness polling and uncertain-outcome preservation. Administrator-approved installed models may be eligible even when RAM/VRAM is unknown, reported as `OPERATOR_PROVISIONED_UNVERIFIED`; explicit insufficiency still blocks loading. The approximate 16 GB model-size guideline is informational and never an automatic rejection threshold. Existing loaded-model preservation remains mandatory where eviction can occur. The loading endpoint is `POST /api/v1/models/load`; live loading is not executed without separate approval.

## LM-03B.R3 managed model lifecycle

The gateway can identify and unload loaded models only when its own workload, reservation and lifecycle tracking confirms they are idle. `idle_model_eligibility` reports workload state; `unload_idle_model` requires a valid authorising reservation and ownership credential. `load_model` can unload one eligible model before loading the exact model selected by Copilot. When multiple idle candidates exist and no safe choice can be established, the gateway returns `UNKNOWN` rather than choosing arbitrarily.

`model_lifecycle_policy` supports `RETAIN_LOADED` (default) and `MANAGED_IDLE_EVICTION`. Managed eviction additionally requires `allow_automatic_unloading: true` and `TRUSTED_EXCLUSIVE`; the effective `local-primary` configuration enables it. The gateway protects active workloads, valid reservations, unresolved operations and recovery-required models. Unknown RAM/VRAM remains `OPERATOR_PROVISIONED_UNVERIFIED` under operator-managed provisioning; explicit resource insufficiency blocks loading.

`TRUSTED_EXCLUSIVE` is an administrator-declared operating assumption, not a technical barrier to external applications. The gateway cannot observe their prompts or use, so idle status describes only gateway-tracked work. Reservations and lifecycle state are in-memory and single-process; restart or a second gateway process cannot recover or coordinate them. LM-03B.V Revision 3 switching was verified on `local-primary` and accepted with limitations: Nemotron was loaded, idle Phi was gateway-unloaded, and the test reservation was released. Resource capacity remains `OPERATOR_PROVISIONED_UNVERIFIED`.

## LM-04 bounded task execution

LM-04 adds synchronous `submit_task`, `task_status` and `cancel_task` tools. Submission requires an explicit task, instance, model, prompt, output mode, timeout and output-token limit. The gateway sends requests only to the selected instance's `/v1/chat/completions` endpoint; it does not select or fail over to another model or instance.

Text output is returned as generated, without independent verification. JSON mode requires a caller-supplied JSON Schema, requests structured output, parses the response and validates it without repairing or regenerating invalid output. Task IDs and cached results are process-local; duplicates do not re-execute, but state does not survive restart. LM Studio cancellation is unsupported, so `cancel_task` never claims that inference stopped. Runtime uncertainty after a timeout or interrupted response keeps the reservation protected and blocks conflicting work on that instance.

Default limits are 128 task-ID characters (hard maximum 256), 32 KiB per prompt (maximum 32 KiB), 4,096 output tokens (maximum 4,096), 1 MiB per HTTP response (maximum 1 MiB), 256 KiB per structured result (maximum 256 KiB and no larger than the response limit), 64 KiB per JSON Schema (maximum 64 KiB), 3,600 seconds per task (maximum 3,600), and 300 seconds per model-load operation (maximum 300). `TaskExecutionLimits` permits values from 1 through each listed maximum. The configured instance inference timeout may be stricter. Model preparation reuses the reservation manager: it may unload a confirmed idle model only when `TRUSTED_EXCLUSIVE`, `MANAGED_IDLE_EVICTION`, and `allow_automatic_unloading` permit it, and existing workload and reservation safeguards pass. `RETAIN_LOADED`, protected workloads, unknown idle-model selection, and explicit resource insufficiency continue to block unsafe loading. Unknown resource telemetry alone does not block operator-provisioned models when the configured lifecycle policy permits loading. Offline tests use mocked LM Studio responses and a fail-closed AnyIO/socket egress guard; live inference remains NOT RUN and requires separate approval.

LM-04.F2 adds the optional `allow_model_lifecycle_changes` task parameter, defaulting to `true` for compatibility. When `false`, the task never invokes model loading or unloading: it requires the explicitly selected model to be loaded, activates its reservation before a fresh inventory and readiness check, and retains recovery protection if residency is uncertain. This restriction is per task and does not change instance lifecycle configuration. The task-level restriction and its HTTP request boundaries are verified offline; live inference and model operations remain NOT RUN.

## LM-05 local-delegation Skill

The repository source Skill is at `skills/lmstudio-local-delegation/SKILL.md`. It defines when GitHub Copilot may delegate bounded, authorised tasks through the LM Studio MCP gateway and requires independent review of model-generated results.

The Skill grants no shell, filesystem-write, database, network, credential or internal-resource access. It does not install, publish or invoke itself. Installation and actual Copilot triggering require separate LM-05.V approval. See `docs/lm05-copilot-skill.md` and `docs/lm05-scenario-matrix.md`.

## Internal resource access

The project is being prepared for a future, separately authorised Internal Resource Gateway. That gateway will use explicit provider configuration and permissions for approved local files, network shares, internal databases and services. LM-00.A is architecture-only: no resource provider, filesystem tool, network client or database connection is implemented, and this capability does not depend on a local model.

See `docs/internal-resource-architecture.md` for the proposed separation, identity boundaries, write safeguards and future gate sequence.

## Acceptance
Distinguish STATIC, XML/XSD, MOCK, LIVE CONNECTION, LIVE INFERENCE and USER-VERIFIED tests. `PASS_WITH_LIMITATIONS` is not equivalent to end-to-end PASS.
