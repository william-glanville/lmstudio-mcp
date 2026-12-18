---
name: lmstudio-local-delegation
description: Delegate suitable, bounded technical analysis or generation tasks to explicitly selected local models through the LM Studio MCP gateway. Use for authorised read-only SQL review, SSRS RDL inspection, FastAPI test-case generation, code review, documentation analysis, or structured classification when the result will be independently reviewed.
---

# LM Studio Local Delegation

## Responsibility boundary

GitHub Copilot owns task, instance, model, output and lifecycle-permission selection. The LM Studio MCP gateway owns validation, admission, reservations, model residency and inference execution. GitHub Copilot reviews and reports the returned result.

Do not present a generated claim as independently established fact.

## Trigger and suitability

Consider delegation when:

- The task is bounded and reviewable.
- The input is explicit and can be minimised.
- Data authorisation is established.
- A suitable instance and model can be identified.
- Local inference adds meaningful value.

Delegation is optional. Complete the task directly when delegation provides no benefit. Do not claim that this Skill intercepts every matching request.

Do not delegate whole-repository scans, unrestricted repository operations, autonomous database work, report publication, credential handling, or tasks that require unauthorised internal resource access.

## Data authorisation

Classify the proposed input as `PUBLIC`, `INTERNAL_AUTHORISED`, `SENSITIVE_OR_RESTRICTED`, or `UNKNOWN`.

- `PUBLIC`: delegation may proceed if the task is otherwise suitable.
- `INTERNAL_AUTHORISED`: establish applicable authorisation before sending the material.
- `SENSITIVE_OR_RESTRICTED`: do not delegate without explicit applicable authorisation for the selected instance.
- `UNKNOWN`: request clarification or proceed without local delegation.

Source access does not establish delegation authority. A local or internal instance does not make private material authorised for transmission.

Minimise prompts:

- Send only explicitly supplied, necessary material.
- Exclude credentials, private keys, secret-bearing connection strings and unnecessary personal data.
- Do not include an entire repository unless the bounded task and authorisation require it.
- Never place credentials in task prompts or return credential values in reports.

## Discovery

Use the existing MCP gateway tools. Do not call LM Studio directly when the gateway exposes the needed operation.

Expected discovery tools:

- `list_instances`: configured instances.
- `instance_health`: instance health.
- `list_models`: installed and loaded model inventory.
- `model_info`: metadata for an explicitly selected model.
- `instance_readiness`: readiness, capacity and workload state.

For MCP tool discovery, inspect `tool.input_schema` or SDK alias-aware serialization. MCP 2.x uses `input_schema` in Python and `inputSchema` in protocol serialization. Do not assume a camel-case Python attribute.

## Model and instance selection

GitHub Copilot makes the explicit selection. The gateway must never silently substitute an instance or model.

Review:

- Task type and required capability.
- Context and output-size requirements.
- `INSTALLED` versus `LOADED` model state.
- Model metadata and documented capability evidence.
- Instance health and readiness.
- Available capacity and protected workloads.
- Data-authorisation restrictions.

Treat observed runtime state, published documentation and prior tested behaviour as evidence. Treat model name, parameter count, quantisation or marketing descriptions as supporting evidence only. Where capability remains uncertain, acknowledge the uncertainty and choose a bounded task.

Report the selected model ID and instance ID with a short rationale and known limitations.

## Gateway admission

Respect gateway decisions:

- `READY`: proceed with bounded submission.
- `BUSY`: do not queue or bypass capacity controls.
- `BLOCKED`: preserve the reported reason and do not force lifecycle or reservation changes.
- `UNKNOWN` or `RECOVERY_REQUIRED`: do not retry or submit competing inference work to the affected instance.

Do not implement a duplicate admission or eviction controller.

## Model lifecycle and reservations

Default gateway-managed reservations should be acquired through `submit_task`; do not normally call `reserve_instance` first.

Select `allow_model_lifecycle_changes` explicitly:

- `true`: configured model lifecycle operations may prepare the selected model.
- `false`: require the selected model to be already loaded and prohibit task-initiated loading or unloading.

The flag is task-specific and does not change instance policy. It is a JSON Boolean, not a string.

Managed loading and eviction remain gateway-controlled. Under `MANAGED_IDLE_EVICTION`, eligible idle models may be unloaded; under `RETAIN_LOADED`, automatic eviction remains prohibited. Active, reserved, unresolved and recovery-required workloads remain protected.

Caller-owned reservations are for explicitly authorised workflows. Supply valid reservation credentials only through MCP arguments, never expose them in prompts or reports, and never release another task's reservation.

## Task submission

Use `submit_task` with:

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

Use a unique bounded task ID. A new task after a definitive failure must use a new task ID. Do not reuse one task ID for different request content.

Prompt construction:

1. State the objective.
2. Include only relevant, authorised context.
3. State constraints.
4. State the expected output.
5. Request uncertainty to be identified rather than invented.

Use `text` for ordinary bounded analysis. Use `json` for structured validation and always supply the exact JSON Schema. Use gateway-reported limits instead of inventing output or timeout values.

Reasoning models may consume output tokens before final content. A `finish_reason` of `length` or empty final content is not valid success.

## Execution and status

LM-04 is synchronous and process-local:

1. Confirm suitability and authorisation.
2. Discover and select exact instance/model.
3. Inspect readiness.
4. Prepare bounded input.
5. Submit once.
6. Review the returned task state.
7. Use `task_status` when additional recorded status is needed.
8. Validate and independently review output.

Do not imply durable asynchronous execution or restart-safe history. `cancel_task` does not confirm cancellation when the gateway reports `CANCELLATION_UNSUPPORTED`.

Do not disconnect the MCP client to simulate cancellation. Do not assume an inference stopped, a reservation released or capacity recovered unless the gateway reports it.

## Structured output

The gateway is responsible for JSON parsing, JSON Schema validation, truncation detection and execution errors. GitHub Copilot remains responsible for semantic correctness and factual verification.

For invalid or truncated output:

- Report malformed JSON, schema failure or truncation as actual outcomes.
- Do not silently repair JSON.
- Do not substitute `reasoning_content` for final `message.content`.
- Do not automatically regenerate output.

A schema-valid object is not automatically factually correct.

## Failure handling

For definitive failures, preserve:

- Task ID.
- Instance ID.
- Model ID.
- Failure category.
- Failure reason.
- Whether inference was attempted.
- Reservation cleanup status.
- Instance health.

Definitive failure is ordinary operational evidence, not a gateway-wide outage. A new attempt may be considered with a new task ID only when another explicit model/instance selection is justified and gateway admission is established. Do not silently retry the same request or implement automatic failover.

For uncertain timeout, MCP disconnection or unresolved lifecycle outcomes:

- Do not resubmit.
- Do not reuse the task ID for a different request.
- Do not force-release reservations.
- Preserve affected-instance recovery restrictions.
- Report `RECOVERY_REQUIRED` or the actual uncertain state.
- Keep unrelated healthy instances available.

## Result review and provenance

Independently review:

- Relevance.
- Supplied constraints.
- Factual support.
- Logical consistency.
- Unsupported assumptions.
- Uncertainty and potentially biased interpretations.

Use provenance labels:

- `MODEL_GENERATED`
- `INDEPENDENTLY_VERIFIED`
- `NOT_VERIFIED`
- `TOOL_EXECUTED`
- `TEST_EXECUTED`

Do not claim that a model executed SQL, opened an RDL in Report Builder, ran pytest, inspected unavailable files or accessed external information. Tool execution and local-model review are separate evidence classes.

## Required examples

### Read-only SQL review

Supply only the relevant SQL text. The model may identify potential syntax concerns, join or filtering issues, performance assumptions and verification needs. It must not execute SQL, connect to a database, modify objects or claim execution-plan verification.

Example prompt constraints:

- "Review only the supplied SQL."
- "Label statements as observations or assumptions."
- "Do not claim database execution or execution-plan evidence."
- "Identify which database-specific facts require verification."

### SSRS RDL inspection

Supply only the explicitly relevant RDL XML. The model may inspect structure, expressions, grouping and sorting. It must not claim Report Builder opened the file, report preview succeeded, reports were published or SSRS configuration was modified.

Example prompt constraints:

- "Inspect the supplied XML structurally."
- "Do not claim application-level preview or deployment."
- "Separate XML observations from Report Builder compatibility checks."

### FastAPI test-case generation

Supply only the relevant Python code or specification. The model may propose pytest cases, fixtures, edge cases and assertions. It must not claim tests ran, modify files or install dependencies.

Example prompt constraints:

- "Generate proposed pytest cases only."
- "Do not edit or execute repository code."
- "Mark environment-dependent assumptions."

## Security restrictions

The Skill must not grant delegated models arbitrary shell access, repository-write capability, database execution, network scanning, credential access or unrestricted filesystem/internal-resource access.

Do not implement an internal-resource gateway. Do not transmit secrets or infer restricted-data authorisation from local execution. Local execution does not establish organisational permission.

## Known limitations

- Actual GitHub Copilot Skill discovery and invocation are not verified by this repository gate.
- Task history and reservations are process-local.
- Cancellation and durable asynchronous execution are unsupported.
- Exclusivity is administrator-declared rather than technically verified.
- External LM Studio clients cannot be observed as protected workloads.
- Model capability evidence may remain incomplete.
- Live physical multi-instance behaviour is not implied.
