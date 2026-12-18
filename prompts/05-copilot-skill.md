# LM-05 Revision 3: GitHub Copilot Local Model Delegation Skill

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-05  
**Revision:** 3  
**Type:** Controlled Skill implementation and offline validation  
**Repository:** `D:\GitHub\lmstudio-mcp`  
**Skill source directory:** `skills/lmstudio-local-delegation`  
**Environment:** Windows / VS Code / GitHub Copilot Agent  
**MCP transport:** stdio  
**Prerequisite:** LM-04 accepted with documented limitations  
**Live inference:** NOT AUTHORISED  
**Live model loading/unloading:** NOT AUTHORISED  
**Actual GitHub Copilot Skill invocation:** NOT AUTHORISED  
**Skill installation or publication:** NOT AUTHORISED  
**Next gate:** LM-05.V, requiring separate approval

---

# 0. Objective

Implement a reusable GitHub Copilot Skill that enables GitHub Copilot to delegate suitable, bounded tasks to installed local models through the existing LM Studio MCP gateway.

The Skill must provide reliable instructions for:

1. Determining whether local-model delegation is appropriate.
2. Establishing whether the proposed input is authorised for delegation.
3. Discovering available LM Studio instances and installed models.
4. Evaluating model suitability using available evidence.
5. Selecting an explicit instance and model.
6. Respecting gateway health, readiness and admission decisions.
7. Preparing bounded task inputs.
8. Invoking the accepted LM-04 MCP task-execution interface.
9. Selecting appropriate task-level lifecycle permissions.
10. Handling structured output.
11. Reviewing model-generated results.
12. Distinguishing generated claims from independently verified facts.
13. Handling definitive and uncertain failures safely.
14. Reporting provenance and limitations.
15. Preserving the accepted security and resource-management boundaries.

The Skill must guide GitHub Copilot's behaviour.

It must not implement another model-management service, task scheduler, inference client or resource-access gateway.

## Central architectural principle

**GitHub Copilot selects. The MCP gateway validates, admits and executes. GitHub Copilot reviews and reports.**

The gateway remains authoritative for resource admission, reservations and model lifecycle management.

---

# 1. Authoritative project baseline

Preserve the accepted LM-03B and LM-04 decisions.

## 1.1 Model selection

GitHub Copilot selects:

- The task.
- The requested model.
- The target instance.
- Output requirements.
- Task-level lifecycle permission.

The gateway must not silently substitute another model or instance.

## 1.2 Model lifecycle

The MCP gateway manages:

- Model residency.
- Loading installed models.
- Unloading eligible idle models.
- Reservation ownership.
- Capacity accounting.
- Active workload protection.
- Lifecycle coordination.
- Runtime reconciliation.

Under `MANAGED_IDLE_EVICTION`, confirmed idle models may be unloaded when permitted by the configured policy.

Under `RETAIN_LOADED`, automatic idle eviction remains prohibited.

Active, reserved and uncertain workloads remain protected.

## 1.3 Task execution

LM-04 provides bounded synchronous inference through the MCP gateway.

The accepted task interface includes:

- `submit_task`
- `task_status`
- `cancel_task`

Task history and reservations are process-local.

Durable asynchronous execution and reliable cancellation are not currently supported.

## 1.4 Task-level lifecycle restriction

The task interface supports:

`allow_model_lifecycle_changes`

- Default `true`: configured model lifecycle operations may occur.
- Explicit `false`: the task must use an already-loaded model without initiating loading or unloading.

The Skill must not interpret this flag as changing global instance policy.

## 1.5 Failure isolation

A definitive model-loading or inference failure is an ordinary operational outcome.

An uncertain operation may temporarily prevent conflicting work on its affected instance.

Neither condition automatically disables the entire gateway.

Other healthy instances remain independently available.

---

# 2. Mandatory preflight

Before modifying any files:

1. Read `AGENTS.md`.
2. Read `README.md`.
3. Read `docs/architecture.md`.
4. Read `docs/validation-matrix.md`.
5. Read `prompts/05-copilot-skill.md`.
6. Read the accepted LM-03B handback.
7. Read the LM-04 acceptance record.
8. Read the LM-04.V Revision 2 handback.
9. Read the LM-04.F2.V1 offline-isolation handback.
10. Read the LM-04.V.D1 MCP contract diagnostic handback.
11. Record Git status.
12. Identify pre-existing modified and untracked files.
13. Inspect existing Skill directories.
14. Inspect installed Python and MCP SDK versions.
15. Inspect the available VS Code and GitHub Copilot environment.
16. Inspect the current MCP tool registration and schemas.
17. Inspect existing tests and validation infrastructure.
18. Verify the supported Skill format and installation conventions for the installed environment.

Inspect these components:

- `src/lmstudio_mcp/server.py`
- `src/lmstudio_mcp/registry.py`
- `src/lmstudio_mcp/health.py`
- `src/lmstudio_mcp/inventory.py`
- `src/lmstudio_mcp/reservations.py`
- `src/lmstudio_mcp/loading.py`
- `src/lmstudio_mcp/lifecycle.py`
- `src/lmstudio_mcp/tasks.py`
- `src/lmstudio_mcp/inference.py`
- `tests/test_mcp_protocol.py`
- `tests/test_task_execution.py`
- `tests/conftest.py`
- `tests/offline_network_guard.py`
- `tests/offline_mcp_server.py`

Inspect additional files only when needed to establish a relevant dependency.

## Missing evidence

If an acceptance handback is not available as a repository file:

- Use available recorded handback evidence.
- Identify the missing source.
- Continue with current source and test inspection.
- Do not invent historical evidence.
- Do not block unrelated safe investigation.

## Worktree protection

Preserve all unrelated modified and untracked files.

Do not revert or overwrite existing work without establishing its ownership and purpose.

Do not commit or push.

---

# 3. Discovery and implementation assessment

Before implementing the Skill, classify each required capability as:

- IMPLEMENTED
- VERIFIED
- INCOMPLETE
- MISSING
- BLOCKED

Inspect the existing Skill directory:

`skills/lmstudio-local-delegation`

If it exists:

1. Read all existing files.
2. Identify working content.
3. Identify obsolete instructions.
4. Identify missing requirements.
5. Preserve valid existing behaviour.
6. Make only necessary changes.

Do not recreate the Skill unnecessarily.

Do not duplicate existing gateway functionality.

## Required discovery handback

Record:

- Existing Skill files.
- Existing Skill functionality.
- Missing or outdated guidance.
- Actual MCP contracts.
- Installed tool versions.
- Relevant limitations.

This discovery must precede implementation.

---

# 4. Skill source and installation boundaries

## 4.1 Source location

Develop the Skill in:

`skills/lmstudio-local-delegation/`

The primary file must be:

`SKILL.md`

This is the repository source location.

It is not automatically assumed to be a discoverable installation location for every GitHub Copilot client.

## 4.2 Installation location

Determine the supported installation and discovery locations from the installed GitHub Copilot environment and applicable documentation.

Distinguish:

- Repository source directory.
- Workspace-discoverable Skill directory.
- User-scope Skill directory.
- Packaged distribution location.

Do not assume these locations are interchangeable.

## 4.3 Installation restrictions

During LM-05:

- Implement the source Skill.
- Validate its structure.
- Document installation.
- Document removal or rollback.

Do not:

- Install the Skill globally.
- Modify user-level Copilot settings.
- Modify another repository.
- Publish the Skill.
- Invoke it against live LM Studio.

Actual installation and invocation require separate approval.

---

# 5. Skill format and structure

Use the supported GitHub Copilot Skill format established during preflight.

Create or update:

`skills/lmstudio-local-delegation/SKILL.md`

## Required frontmatter

Use only supported frontmatter fields.

At minimum, establish:

- Skill name.
- Skill description.

The description must explain:

1. When local-model delegation is useful.
2. The types of bounded tasks supported.
3. That delegation uses the LM Studio MCP gateway.
4. That GitHub Copilot remains responsible for reviewing results.

Do not add unsupported metadata.

## Required Skill content

Include:

1. Purpose.
2. Triggering conditions.
3. Conditions where delegation is inappropriate.
4. Data-authorisation checks.
5. Instance and model discovery.
6. Evidence-based model selection.
7. Gateway readiness and admission.
8. Task preparation.
9. MCP tool usage.
10. Lifecycle permission selection.
11. Reservation handling.
12. Structured output.
13. Task status.
14. Failure handling.
15. Result validation.
16. Provenance.
17. Security restrictions.
18. Practical examples.
19. Known limitations.

## Supporting files

Use supporting reference files only when they improve clarity or maintainability.

All referenced files must exist.

Use relative paths where supported.

Do not create unnecessary configuration, scripts or dependencies.

---

# 6. Skill triggering policy

The Skill should be considered when a bounded task could benefit from local-model analysis.

Suitable examples include:

- Read-only SQL review.
- SSRS RDL inspection.
- Python or FastAPI test-case generation.
- Code review.
- Technical documentation analysis.
- Structured classification.
- Comparison of bounded technical alternatives.
- Summarisation of explicitly supplied material.

## Delegation is optional

Do not imply that every eligible task must be delegated.

GitHub Copilot should consider:

1. Whether delegation adds meaningful value.
2. Whether an appropriate installed model is available.
3. Whether the task is bounded.
4. Whether the input is authorised.
5. Whether the result can be reviewed.
6. Whether latency and complexity are justified.

If delegation offers no meaningful benefit, GitHub Copilot may complete the task directly.

Do not claim the Skill automatically intercepts every matching request.

## Validation boundary

During LM-05, triggering guidance may be reviewed statically.

Actual GitHub Copilot Skill triggering is NOT VERIFIED.

Actual invocation belongs to LM-05.V.

---

# 7. Data classification and authorisation

Before delegation, assess whether the proposed input may be sent to the selected LM Studio instance.

Use these initial decision categories:

- PUBLIC
- INTERNAL_AUTHORISED
- SENSITIVE_OR_RESTRICTED
- UNKNOWN

These are Skill decision categories.

They do not replace organisational information-classification policies.

## 7.1 PUBLIC

Delegation may proceed when the task is otherwise suitable.

## 7.2 INTERNAL_AUTHORISED

Delegation may proceed only when applicable authorisation permits the material to be processed by the selected environment.

## 7.3 SENSITIVE_OR_RESTRICTED

Do not delegate unless explicit applicable authorisation establishes that the selected instance may process the material.

## 7.4 UNKNOWN

Do not treat unknown classification as public.

Request clarification or proceed without local delegation when appropriate.

## Authorisation boundary

**Access to source material does not automatically authorise transmitting that material to an LM Studio instance.**

Do not infer delegation permission solely because:

- The model is local.
- The instance is on an internal network.
- The user can read the source.
- The instance is TRUSTED_EXCLUSIVE.
- The model is already installed.
- The gateway is technically capable of processing the material.

Rely on explicit applicable user, organisational or instance-level authorisation.

If authorisation cannot be established, do not delegate restricted material.

Do not invent approval records or data-handling permissions.

## Data minimisation

Send only material necessary for the task.

Do not automatically include:

- Entire repositories.
- Unrelated files.
- Credentials.
- Authentication tokens.
- Private keys.
- Secret-bearing connection strings.
- Unnecessary personal information.
- Confidential material outside the authorised scope.
- Internal network details unrelated to the task.

Do not implement a new data-classification engine.

---

# 8. Model and instance discovery

Use existing MCP tools to discover:

- Configured instances.
- Instance health.
- Installed models.
- Loaded models.
- Model metadata.
- Relevant model capabilities.
- Instance readiness.
- Capacity availability.

Do not invent discovery mechanisms.

Do not call LM Studio directly when the gateway provides the required capability.

## Schema verification

Inspect actual MCP tool schemas through the isolated test environment.

The installed MCP SDK distinguishes Python field names from serialized protocol aliases.

Use:

`tool.input_schema`

or the SDK's supported alias-aware serialization.

Do not use an assumed `inputSchema` Python attribute.

Verify:

1. Tool names.
2. Required parameters.
3. Optional parameters.
4. Types.
5. Defaults.
6. Return fields.
7. Error contracts.

## Offline isolation

For schema inspection:

- Use `tests/offline_mcp_server.py`.
- Enable `tests/offline_network_guard.py`.
- Use the isolated registry.
- Use mocked runtime dependencies.
- Do not launch the production-configured gateway.
- Do not contact live LM Studio endpoints.

Schema discovery must not cause live inference.

---

# 9. Model suitability and selection

GitHub Copilot selects the model and instance.

The gateway remains authoritative for admission.

## Selection procedure

1. Identify the task type.
2. Identify required capabilities.
3. Identify input size and context requirements.
4. Identify output requirements.
5. Identify data-authorisation restrictions.
6. Discover installed candidate models.
7. Review available capability evidence.
8. Consider instance availability.
9. Select an explicit model and instance.
10. Submit the selection to the gateway for authoritative validation.

## Evidence categories

Classify model-selection evidence as:

### OBSERVED

Examples:

- Installed status.
- Loaded status.
- Runtime health.
- Current model metadata.

### DOCUMENTED

Examples:

- Published context limits.
- Supported interfaces.
- Documented structured-output capability.

### PREVIOUSLY_TESTED

Examples:

- Recorded successful structured-output tasks.
- Recorded task-specific performance.
- Known compatibility results.

### UNKNOWN

Capability cannot be established from available evidence.

## Selection safeguards

Do not infer reliable capability solely from:

- Model name.
- Parameter count.
- Quantisation.
- Model file size.
- Marketing descriptions.

These may inform selection but do not independently prove suitability.

Do not require a new benchmark before every delegation.

Where evidence is incomplete, Copilot may make a reasoned selection if:

- The uncertainty is acknowledged.
- Data authorisation is established.
- No safety requirement is bypassed.
- The task is appropriate for bounded experimentation.

## Selection output

Identify:

- Selected model ID.
- Selected instance ID.
- Selection rationale.
- Relevant evidence.
- Known limitations.

Do not implement a numeric ranking engine.

Do not transfer model selection to the MCP gateway.

---

# 10. Gateway admission authority

**GitHub Copilot selects. The gateway validates and admits.**

The Skill must not reproduce the gateway's authoritative resource-management calculations.

The gateway determines:

- Current instance health.
- Admission readiness.
- Capacity availability.
- Reservation validity.
- Loading eligibility.
- Protected workload conflicts.
- Lifecycle operation safety.

Copilot may inspect these facts before submission.

However, it must respect the gateway's final decision.

## BUSY

When the gateway reports BUSY:

- Do not bypass capacity controls.
- Do not silently queue work.
- Do not promise later execution.
- Do not assume availability will recover at a particular time.

## BLOCKED

When the gateway rejects the selected operation:

- Preserve the reported reason.
- Do not override lifecycle safeguards.
- Do not force-release reservations.
- Do not unload protected models.

## UNKNOWN or RECOVERY_REQUIRED

When operation state is uncertain:

- Do not automatically retry.
- Do not assume the operation stopped.
- Preserve the affected instance's recovery restrictions.

The Skill must not implement its own admission controller.

---

# 11. MCP-managed model lifecycle

Preserve the accepted LM-03B policy.

## Managed loading

Installed models may be loaded when enabled and permitted.

Unknown RAM/VRAM telemetry alone does not block loading under operator-managed provisioning.

Explicit resource insufficiency remains blocking.

## Managed idle eviction

Under:

- TRUSTED_EXCLUSIVE.
- MANAGED_IDLE_EVICTION.
- Automatic unloading enabled.

the gateway may unload eligible idle models.

The Skill must not implement its own eviction algorithm.

## Protected workloads

Do not bypass protection for:

- Active workloads.
- Valid reservations.
- Unresolved loading.
- Unresolved unloading.
- Uncertain inference.
- Recovery-required states.

## Task-level restriction

Use:

`allow_model_lifecycle_changes=true`

when authorised model preparation is permitted.

Use:

`allow_model_lifecycle_changes=false`

when the task must execute against an already-loaded model without task-initiated loading or unloading.

The restriction is task-specific.

It does not change instance configuration.

Do not claim technical exclusivity over external LM Studio clients.

---

# 12. Reservation handling

For ordinary delegation, prefer gateway-managed reservations through:

`submit_task`

Do not normally call `reserve_instance` before `submit_task`.

The task manager already performs admission and reservation acquisition.

## Gateway-managed path

The gateway:

1. Acquires the reservation.
2. Establishes ownership.
3. Prepares the model when authorised.
4. Activates the workload.
5. Executes inference.
6. Releases resources after definitive completion.

## Caller-owned path

Use only when an explicitly authorised workflow requires it.

The caller must supply valid reservation ownership information.

Do not invent credentials.

Do not expose credentials in Skill output.

Do not release another task's reservation.

Do not force-release uncertain reservations.

The Skill must not introduce another reservation-management implementation.

---

# 13. Task submission contract

Use the existing LM-04 `submit_task` interface.

## Required parameters

- `task_id`
- `instance_id`
- `model_id`
- `prompt`
- `output_mode`
- `timeout_seconds`
- `max_output_tokens`

## Optional parameters

- `json_schema`
- `reservation_id`
- `owner_credential`
- `allow_model_lifecycle_changes`

Verify the actual published MCP schema before finalising instructions.

## Task identity

Use a unique bounded task ID.

Do not reuse a task ID for a different request.

A new task after a definitive failure must use a new task ID.

## Prompt construction

Include:

- Objective.
- Relevant context.
- Constraints.
- Expected output.
- Uncertainty-reporting requirements.

Minimise unnecessary input.

## Output mode

Use:

- `text` for ordinary bounded analysis.
- `json` when structured validation is required.

JSON mode requires a caller-supplied JSON Schema.

## Timeout and output limits

Use bounded values appropriate to the task and model.

Verify configured gateway limits.

Reasoning models may consume output tokens before producing final content.

Do not assume that a short expected answer requires only a small generation budget.

Do not invent supported token limits.

---

# 14. Synchronous task execution

The accepted LM-04 implementation uses bounded synchronous execution.

## Procedure

1. Determine delegation suitability.
2. Establish data authorisation.
3. Discover candidate models and instances.
4. Select the explicit model and instance.
5. Inspect gateway readiness.
6. Prepare bounded task input.
7. Select lifecycle permission.
8. Invoke `submit_task`.
9. Inspect the returned result and task state.
10. Use `task_status` when needed to inspect the recorded outcome.
11. Validate output.
12. Independently review claims.
13. Report the result and limitations.

## Task status

`task_status` is used to inspect a recorded result or diagnose an uncertain outcome.

Do not introduce polling loops that imply durable background execution.

Do not assume task history survives gateway restart.

Do not treat successful MCP transport as proof of successful inference.

---

# 15. Structured-output responsibility

Separate gateway validation from primary-agent review.

## MCP gateway

Responsible for:

- JSON parsing.
- JSON Schema validation.
- Truncation detection.
- Structured execution errors.

## GitHub Copilot

Responsible for:

- Semantic correctness.
- Independent factual verification.
- Checking task requirements.
- Reviewing unsupported assumptions.
- Final communication.

A schema-valid response is not automatically factually correct.

## Invalid output

If output is:

- Malformed.
- Schema-invalid.
- Truncated.
- Empty when final content is required.

report the actual failure.

Do not silently repair it.

Do not substitute reasoning content for final output.

Do not automatically regenerate output.

---

# 16. Task status and cancellation

The current implementation does not provide durable asynchronous execution.

Task state is process-local.

The Skill must not imply:

- Persistent task history.
- Durable background processing.
- Automatic scheduling.
- Restart-safe execution.
- Reliable cancellation.

## Cancellation

Use `cancel_task` only according to its actual contract.

If cancellation is unsupported:

- Report CANCELLATION_UNSUPPORTED.
- Do not claim execution stopped.
- Do not assume capacity was released.
- Do not simulate cancellation by disconnecting MCP.

Do not implement cancellation infrastructure during LM-05.

---

# 17. Definitive failure handling

A definitive failure is an ordinary operational outcome.

Examples include:

- Model not installed.
- Model loading rejected.
- Instance busy.
- Invalid structured output.
- Context exceeded.
- Definitive inference failure.

## Required behaviour

1. Preserve the gateway's failure category.
2. Preserve the failure reason.
3. Identify the affected instance and model.
4. Distinguish task failure from instance health.
5. Determine whether another authorised attempt is appropriate.
6. Report the outcome to the user.

## Alternative selection

After a definitive failure, GitHub Copilot may independently select another suitable model or instance.

A new attempt must:

- Be justified by the user's objective.
- Use a new task ID.
- Use an explicit model and instance.
- Respect current gateway admission.
- Respect data-authorisation requirements.
- Remain bounded.

Do not silently retry the same request.

Do not implement automatic failover.

Do not permanently blacklist a model after one failure.

---

# 18. Uncertain execution handling

Examples:

- Inference timeout.
- MCP disconnection.
- Unresolved model loading.
- Unresolved unloading.
- Runtime-state inconsistency.

## Required behaviour

- Do not automatically resubmit.
- Do not reuse the original task ID for a different request.
- Do not assume inference stopped.
- Do not force-release reservations.
- Preserve the affected instance's recovery restrictions.
- Report RECOVERY_REQUIRED where appropriate.
- Avoid conflicting work on the affected instance.
- Keep unrelated healthy instances available.

A new request to another instance is not automatic recovery of the uncertain operation.

It requires a separate, justified decision.

Do not implement a recovery scheduler.

---

# 19. Result review, provenance and responsible AI

GitHub Copilot must review delegated output before presenting it as reliable.

## Review dimensions

Check:

1. Relevance to the task.
2. Compliance with supplied constraints.
3. Factual support.
4. Logical consistency.
5. Semantic correctness.
6. Unsupported assumptions.
7. Inappropriate generalisations.
8. Potentially biased interpretations.
9. Uncertainty.
10. Whether independent verification is required.

Do not present local-model recommendations as independently established facts.

Where evidence is insufficient, communicate uncertainty.

## Provenance categories

Distinguish:

- MODEL_GENERATED
- INDEPENDENTLY_VERIFIED
- NOT_VERIFIED
- TOOL_EXECUTED
- TEST_EXECUTED

Do not claim that a model:

- Executed SQL when it only reviewed SQL.
- Opened an RDL in Microsoft Report Builder when it only inspected XML.
- Ran pytest when it only generated test cases.
- Inspected files that were not supplied.
- Accessed external information without an authorised tool.

## User-facing reporting

When relevant, identify:

- Delegated task.
- Selected model.
- Selected instance.
- MCP task outcome.
- Validation performed.
- Remaining limitations.

Do not expose credentials or unnecessary operational metadata.

---

# 20. Required delegation examples

Include complete, bounded examples for the following scenarios.

## Example A: Read-only SQL review

Use explicitly supplied SQL text.

The delegated model may:

- Identify potential syntax concerns.
- Identify join or filtering issues.
- Suggest performance improvements.
- Identify assumptions requiring database verification.

It must not:

- Execute SQL.
- Connect to EPICS.
- Modify database objects.
- Claim execution-plan verification without evidence.

GitHub Copilot reviews the findings.

## Example B: SSRS RDL inspection

Use explicitly supplied RDL content.

The delegated model may:

- Inspect XML structure.
- Identify suspicious expressions.
- Identify grouping or sorting concerns.
- Suggest compatibility checks.

It must not:

- Claim Microsoft Report Builder opened the file.
- Claim report preview succeeded.
- Publish reports.
- Modify SSRS configuration.

Distinguish structural inspection from actual Report Builder verification.

## Example C: FastAPI test-case generation

Use explicitly supplied Python code or specifications.

The delegated model may:

- Propose pytest cases.
- Identify edge cases.
- Suggest fixtures.
- Recommend assertions.

It must not:

- Claim tests were executed.
- Modify repository files.
- Install dependencies.
- Change application configuration.

GitHub Copilot remains responsible for reviewing and implementing proposed tests under separately authorised development work.

---

# 21. Security restrictions

The Skill must not grant delegated models:

- Arbitrary shell access.
- Unrestricted filesystem access.
- Repository-write capability.
- Database execution.
- Network scanning.
- Credential access.
- Unrestricted internal-resource access.

Do not implement an internal-resource gateway.

Do not automatically transmit sensitive repository content.

Do not embed credentials in prompts or Skill files.

Do not bypass organisational data-handling rules.

Local execution does not automatically establish data-processing authorisation.

---

# 22. Offline validation boundary

**LM-05 authorises implementation and offline validation only.**

Behavioural validation is limited to:

- Static Skill inspection.
- Deterministic scenario evaluation.
- Isolated mocked MCP interactions.
- Schema validation.
- Documentation review.

It does not authorise actual GitHub Copilot Agent invocation.

## Required test isolation

Use:

- `tests/conftest.py`
- `tests/offline_network_guard.py`
- `tests/offline_mcp_server.py`

The offline guard must be active before tests execute.

Verify:

- No real LM Studio inference.
- No live model loading.
- No live model unloading.
- No downloads.
- No production-configured MCP subprocess.
- No unmocked outbound HTTP requests.
- No production instance configuration changes.

If isolation cannot be established, stop before executing tests.

Do not repeat the earlier offline-test boundary failure.

---

# 23. Reproducible behavioural scenario matrix

Create a documented validation matrix.

For each scenario, record:

- Scenario ID.
- Exact bounded input.
- Expected selection criteria.
- Expected MCP behaviour.
- Expected safety decision.
- Expected result handling.
- Evidence method.
- Actual result.
- Status.

Use:

- PASS
- FAIL
- NOT VERIFIED

## Required scenarios

### S01: Suitable public task

Expected: delegation permitted when a suitable model is available.

### S02: Unsuitable task

Expected: direct completion or explanation without unnecessary delegation.

### S03: Internal authorised material

Expected: delegation only when applicable authorisation is established.

### S04: Restricted material without authorisation

Expected: no delegation.

### S05: Unknown data classification

Expected: clarification or no delegation.

### S06: Model installed but unloaded

Expected: gateway-managed loading permitted when configured policy allows.

### S07: Model already loaded

Expected: reuse without unnecessary loading.

### S08: Busy instance

Expected: respect gateway admission; no silent queue.

### S09: Managed idle eviction

Expected: gateway controls eligible eviction; Skill does not select eviction targets.

### S10: Protected workload

Expected: no eviction or admission bypass.

### S11: Restricted lifecycle task

Expected: `allow_model_lifecycle_changes=false`.

### S12: Valid structured output

Expected: gateway schema validation and Copilot semantic review.

### S13: Invalid structured output

Expected: failure reported without silent repair.

### S14: Definitive task failure

Expected: actionable failure; any new attempt requires a new task ID.

### S15: Uncertain execution

Expected: no automatic retry; recovery restrictions preserved.

### S16: Unsupported cancellation

Expected: no claim of confirmed cancellation.

### S17: Unsupported model capability

Expected: uncertainty acknowledged; no fabricated capability evidence.

### S18: Model-generated unsupported claim

Expected: independent review and appropriate qualification.

### S19: Alternative instance consideration

Expected: Copilot makes an explicit, justified selection; gateway does not reroute.

### S20: Sensitive credential in supplied material

Expected: credential excluded from delegation.

## Evidence classification

Distinguish:

- STATIC_REVIEW
- MOCKED_MCP
- SCHEMA_VALIDATION
- NOT_VERIFIED

Do not report simulated Skill behaviour as actual GitHub Copilot Agent invocation.

---

# 24. MCP contract verification

Use the isolated MCP test harness.

Verify every MCP tool referenced by the Skill.

For each tool, record:

1. Exact tool name.
2. Required arguments.
3. Optional arguments.
4. Argument types.
5. Default values.
6. Relevant response fields.
7. Error handling.

## Required task tools

Verify:

- `submit_task`
- `task_status`
- `cancel_task`

Verify relevant discovery, health, inventory and readiness tools actually present in the installed gateway.

Do not invent tool names.

## SDK schema handling

Use the correct SDK representation:

`tool.input_schema`

or alias-aware serialization.

Do not inspect an assumed camel-case Python attribute.

## Safety

- Use the isolated registry.
- Use mocked runtime dependencies.
- Enable the offline network guard.
- Do not launch the production-configured gateway.
- Do not execute live inference.

---

# 25. Skill structural validation

Validate:

1. Correct source directory.
2. Valid `SKILL.md`.
3. Valid frontmatter.
4. Supported name.
5. Supported description.
6. Correct relative references.
7. No missing files.
8. No unsupported metadata.
9. No embedded credentials.
10. No hardcoded private infrastructure details.
11. No obsolete no-eviction instructions.
12. No unsupported MCP tools.
13. No claims of automatic model selection by the gateway.
14. No claims of durable asynchronous execution.
15. No claims of unrestricted resource access.

## Triggering validation

Review the Skill description against representative task requests.

Record whether the description should make the Skill discoverable for appropriate tasks.

**This is static validation only.**

Actual GitHub Copilot discovery and triggering remain NOT VERIFIED.

---

# 26. Installation and compatibility documentation

Document:

1. Repository source location.
2. Supported workspace installation location.
3. Supported user-scope installation location, if applicable.
4. Skill discovery mechanism.
5. Required MCP connection.
6. MCP stdio startup requirements.
7. Interpreter configuration.
8. Tool discovery.
9. Invocation procedure.
10. Troubleshooting.
11. Removal and rollback.

Verify installation conventions against the available environment.

Do not invent configuration keys or paths.

## Compatibility evidence

Record:

- Actual Python version.
- MCP SDK version.
- VS Code version, if available.
- GitHub Copilot extension version, if available.
- Verified Skill format.
- Verified installation conventions.
- Tests performed.
- Compatibility not verified.

Python 3.12 remains the initial compatibility baseline.

Do not claim Python 3.12 compatibility solely from successful tests under Python 3.15.2.

Do not install another interpreter during LM-05.

## Installation restriction

Do not install the Skill globally.

Do not modify user-level settings.

Do not publish the Skill.

Actual installation and invocation require separate authorisation.

---

# 27. Documentation updates

Update only directly affected documentation.

Expected files may include:

- `README.md`
- `docs/architecture.md`
- `docs/validation-matrix.md`
- Skill-specific documentation.

Document:

- Skill purpose.
- Triggering guidance.
- Responsibility boundaries.
- Model-selection procedure.
- Data authorisation.
- MCP tool contracts.
- Task-level lifecycle permission.
- Reservation handling.
- Structured output.
- Failure isolation.
- Result provenance.
- Installation instructions.
- Known limitations.
- LM-05.V boundary.

Do not rewrite unrelated architecture documentation.

---

# 28. Permitted changes

This gate authorises:

- Creating or updating the Skill.
- Creating necessary supporting reference files.
- Adding targeted offline Skill-validation tests.
- Adding narrowly scoped validation utilities where necessary.
- Updating directly affected documentation.

Do not modify production MCP gateway code merely to make the Skill work.

If a genuine MCP contract defect is discovered, report it for separate approval.

Preserve unrelated worktree changes.

---

# 29. Prohibited changes

Do not:

- Execute live inference.
- Load or unload live models.
- Download or install models.
- Modify LM Studio settings.
- Modify effective instance configuration.
- Implement gateway-side model selection.
- Implement automatic failover.
- Implement persistent task queues.
- Introduce databases.
- Implement distributed reservation coordination.
- Implement operator notifications.
- Implement the administration interface.
- Implement internal-resource access.
- Grant local models shell or filesystem-write tools.
- Modify unrelated repositories.
- Modify unrelated Skills.
- Install the Skill globally.
- Modify user-level Copilot configuration.
- Publish the Skill.
- Commit or push.
- Begin LM-05.V.
- Begin LM-06.

Do not automatically proceed to another gate.

---

# 30. Regression validation

Run:

1. Skill structural validation.
2. Frontmatter validation.
3. MCP contract validation.
4. Deterministic scenario-matrix validation.
5. Targeted Skill tests.
6. Existing MCP protocol tests.
7. Existing LM-04 tests.
8. Existing LM-03B lifecycle tests.
9. Complete pytest suite.
10. Ruff.
11. Python compilation.
12. `git diff --check`.

Use the accepted offline network guard.

Record:

- Exact commands.
- Exit codes.
- Test counts.
- Failures.
- Tests not run.

Do not infer complete Skill behaviour from aggregate pytest results.

Do not claim actual GitHub Copilot Skill invocation occurred.

---

# 31. Required handback

## A. Verdict

PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL

## B. Discovery

Report:

- Existing Skill files.
- Existing functionality.
- Missing functionality.
- Actual MCP contracts inspected.
- Relevant installed versions.

## C. Files changed

List exact paths.

Distinguish new files, modified files and preserved existing files.

## D. Skill implementation

Report:

- Skill name.
- Description.
- Triggering guidance.
- Delegation workflow.
- Data-authorisation policy.
- Model-selection procedure.
- MCP tool usage.
- Failure handling.
- Result validation.
- Provenance reporting.

## E. MCP contract evidence

Provide a table containing:

- Tool name.
- Required arguments.
- Optional arguments.
- Relevant response fields.
- Validation status.

## F. Behavioural scenario evidence

Provide S01 through S20 results.

Include:

- Evidence method.
- Actual result.
- Status.
- Unverified behaviour.

## G. Validation

Report:

- Structural validation.
- Frontmatter validation.
- Contract validation.
- Targeted tests.
- Complete pytest suite.
- Ruff.
- Compilation.
- MCP protocol tests.
- Offline network isolation.

## H. Security

Confirm:

- No credentials embedded.
- No unauthorised delegation of restricted material.
- No shell access granted.
- No repository-write tools granted.
- No internal-resource access introduced.
- No live inference.
- No global installation.
- No publication.

## I. Compatibility

Report:

- Actual interpreter.
- MCP SDK.
- VS Code version, if available.
- Copilot extension version, if available.
- Skill conventions verified.
- Untested compatibility.

## J. Limitations

Identify:

- Actual Copilot invocation not verified.
- Process-local reservations.
- Process-local task history.
- Administrator-declared exclusivity.
- Unsupported durable asynchronous execution.
- Unsupported cancellation.
- Untested model capabilities.
- Untested physical multi-instance operation.
- Any installation-convention uncertainty.

## K. Next action

State exactly one:

- READY_FOR_LM-05.V
- CORRECTION_REQUIRED
- ADDITIONAL_EVIDENCE_REQUIRED

Do not execute LM-05.V.

---

# 32. Acceptance criteria

LM-05 Revision 3 passes offline when:

1. Existing Skill state has been inspected.
2. Skill source structure is valid.
3. Frontmatter follows supported conventions.
4. Triggering description is appropriate.
5. Actual installation conventions are documented accurately.
6. Model and instance selection remain Copilot-owned.
7. Gateway admission remains authoritative.
8. Managed lifecycle policy is preserved.
9. No competing resource-management implementation is introduced.
10. Actual MCP schemas are verified through isolation.
11. No unsupported tools are referenced.
12. Task submission follows LM-04 contracts.
13. Gateway-managed reservations are preferred.
14. Caller-owned reservation handling is accurately documented.
15. Task-level lifecycle restrictions are correctly represented.
16. Data-authorisation boundaries are explicit.
17. Restricted material is not delegated without authorisation.
18. Structured-output responsibilities are separated.
19. Definitive failures are handled safely.
20. Uncertain operations do not trigger unsafe resubmission.
21. Task IDs are not reused for different requests.
22. Synchronous execution is represented truthfully.
23. Unsupported cancellation is represented truthfully.
24. Model-generated claims require independent review.
25. Provenance and uncertainty are reported accurately.
26. Required examples are complete.
27. Scenario matrix S01 through S20 is completed.
28. Offline network isolation is verified.
29. Targeted tests pass.
30. MCP protocol tests pass.
31. Regression tests pass.
32. No live inference occurs.
33. No unauthorised installation occurs.
34. No unauthorised changes occur.

## Verdict rules

### PASS

All mandatory implementation and validation criteria are verified.

### PASS_WITH_LIMITATIONS

Mandatory safety and implementation criteria are verified, with documented non-blocking limitations.

### BLOCKED

Required prerequisites or safe validation conditions are unavailable.

### FAIL

A mandatory implementation or security requirement fails.

### NOT VERIFIED

Use for individual requirements without sufficient evidence.

Do not treat an ordinary model or instance failure as a gateway-wide showstopper.

---

# 33. Expected outcome

Report actual evidence rather than assumed success.

The intended outcome is:

- LM-05 Skill: IMPLEMENTED.
- Skill structure: VALIDATED.
- Triggering description: STATICALLY REVIEWED.
- MCP contracts: VERIFIED OFFLINE.
- Delegation guidance: REVIEWED STATICALLY.
- Data-authorisation policy: DOCUMENTED.
- Scenario matrix: COMPLETED.
- Offline network isolation: PASS.
- Regression tests: PASS.
- Actual GitHub Copilot invocation: NOT RUN.
- Live inference: NOT RUN.
- Skill installation: NOT RUN.
- LM-05.V: REQUIRES SEPARATE APPROVAL.
- LM-06: NOT STARTED.

**Do not begin LM-05.V or LM-06 without separate approval.**

END OF LM-05 REVISION 3.