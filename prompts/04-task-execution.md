# LM-04 Revision 2: Task Execution and Structured Output

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-04  
**Revision:** 2  
**Type:** Controlled implementation and offline validation  
**Repository:** `D:\GitHub\lmstudio-mcp`  
**Environment:** Windows / VS Code / GitHub Copilot Agent  
**MCP transport:** stdio  
**Prerequisite:** LM-03B.V Revision 3 accepted with limitations  
**Live inference:** NOT AUTHORISED  
**Next gate:** LM-04.V, requiring separate approval

---

# 0. Objective

Extend the existing Python MCP gateway to execute bounded inference tasks on explicitly selected LM Studio models.

GitHub Copilot selects the model, instance and task.

The MCP gateway manages admission, reservations, model readiness, inference execution, result validation and resource cleanup.

LM Studio performs inference.

The gateway must:

1. Accept an explicitly identified task.
2. Validate its requested instance and model.
3. Enforce bounded input and output.
4. Acquire or validate an execution reservation.
5. Ensure the selected model is loaded and ready.
6. Execute inference.
7. Validate structured output when requested.
8. Return the actual result or an actionable failure.
9. Report truthful task status.
10. Release resources when safe.
11. Preserve instance-level failure isolation.
12. Prevent duplicate execution.

**Central operating principle:**

A failed inference task is an ordinary operational outcome.

Fail the task when necessary. Isolate the instance when necessary. Do not fail the entire gateway merely because one model or instance failed.

Do not redesign the accepted LM-03B lifecycle architecture.

---

# 1. Mandatory repository discovery

Before modifying files:

1. Read `AGENTS.md`.
2. Read `README.md`.
3. Read `docs/architecture.md`.
4. Read `docs/validation-matrix.md`.
5. Read `prompts/04-task-execution.md`.
6. Read the accepted LM-03B.R3 handback.
7. Read the LM-03B.R3.F2 handback.
8. Read the LM-03B.V Revision 3 handback.
9. Record Git status.
10. Identify existing modified and untracked files.
11. Inspect the installed MCP SDK and relevant LM Studio APIs.
12. Inspect existing source modules and tests.

Pay particular attention to:

- `registry.py`
- `health.py`
- `inventory.py`
- `lifecycle.py`
- `reservations.py`
- `loading.py`
- `server.py`

Search for existing:

- Task execution functionality.
- Task submission contracts.
- Task status tracking.
- Cancellation handling.
- Inference clients.
- Structured output validation.
- Timeout controls.
- Reservation integration.

## Required discovery outcome

Classify each LM-04 requirement as:

- IMPLEMENTED
- VERIFIED
- INCOMPLETE
- MISSING
- BLOCKED

Do not assume functionality is absent merely because it is not documented.

Do not duplicate existing implementations.

Preserve validated LM-01 through LM-03B behaviour.

---

# 2. Approved architecture

## 2.1 GitHub Copilot responsibilities

GitHub Copilot:

- Selects the task.
- Selects the model.
- Selects the instance.
- Supplies the bounded input.
- Specifies output requirements.
- Reviews the returned result.
- Decides whether another model or instance should be attempted after failure.

## 2.2 MCP gateway responsibilities

The gateway:

- Validates requests.
- Enforces policy.
- Manages reservations.
- Coordinates model loading.
- Executes inference requests.
- Tracks task state.
- Enforces timeouts.
- Validates structured output.
- Returns results and diagnostics.
- Protects unresolved operations.
- Releases resources safely.

## 2.3 LM Studio responsibilities

LM Studio:

- Hosts installed models.
- Manages runtime inference.
- Returns model-generated output.
- Reports runtime errors and availability.

## 2.4 Operator responsibilities

The operator:

- Provisions models.
- Configures instances.
- Maintains runtime availability.
- Authorises consequential administrative changes.

No automatic model or instance substitution is permitted.

---

# 3. Implementation scope

Implement only the functionality necessary for bounded task execution.

Required MCP capabilities:

- `submit_task`
- `task_status`
- `cancel_task`

The implementation may expose synchronous execution where asynchronous execution cannot be supported truthfully.

Do not implement a simulated background task system.

Do not introduce persistent infrastructure merely to support asynchronous behaviour.

Do not introduce an external scheduler.

---

# 4. Task submission contract

Implement or extend:

`submit_task`

## Required request fields

- `task_id`
- `instance_id`
- `model_id`
- `prompt`
- `output_mode`
- `timeout_seconds`
- `max_output_tokens`

## Optional request fields

- `json_schema`
- `reservation_id`
- `owner_credential`

Use the actual installed MCP SDK's supported schema conventions.

Do not invent unsupported MCP protocol features.

## Validation

Validate:

1. Task ID is non-empty and bounded.
2. Instance ID is explicit.
3. Model ID is explicit.
4. Prompt is non-empty.
5. Prompt length is bounded.
6. Output mode is supported.
7. Timeout is positive and bounded.
8. Output-token limit is positive and bounded.
9. JSON Schema is supplied when required.
10. Reservation credentials are paired correctly.
11. Unsupported request combinations are rejected.

Do not silently substitute missing model or instance identifiers.

---

# 5. Output modes

Support:

- `text`
- `json`

## Text mode

Return model-generated text with execution metadata.

Do not claim that model output is independently verified.

## JSON mode

Require a caller-supplied JSON Schema.

The gateway must:

1. Request structured output where supported.
2. Parse the returned JSON.
3. Validate it against the requested schema.
4. Report malformed JSON.
5. Report schema violations.
6. Preserve validation diagnostics.
7. Avoid silently repairing invalid output.

Do not fabricate a valid response when the model produces invalid output.

Do not automatically regenerate output unless separately authorised.

---

# 6. Task identity and idempotency

Task IDs must be unique within the gateway's supported execution scope.

## Required behaviour

- First valid submission may execute.
- Duplicate submission while running must not start another inference.
- Duplicate submission after completion must not execute again.
- Duplicate submission after failure must not silently retry.
- Same task ID with different request content must be rejected as a conflict.
- A new task ID represents a new request.

Use deterministic request comparison without exposing prompt contents.

Document the scope and lifetime of task identity tracking.

Do not claim restart-safe idempotency unless persistence actually exists.

---

# 7. Reservation integration

Reuse the accepted LM-03B reservation manager.

Do not implement a separate capacity-management system.

## Supported paths

### Gateway-acquired reservation

If no reservation is supplied:

1. Validate instance readiness.
2. Acquire a reservation.
3. Retain its ownership credential internally.
4. Use the reservation for loading and execution.
5. Release it when safe.

### Caller-supplied reservation

If a reservation is supplied:

1. Validate reservation ID.
2. Validate ownership credential.
3. Validate instance and model consistency.
4. Validate lease status.
5. Preserve caller ownership.
6. Do not silently release the caller's valid reservation.

## Required invariants

- Capacity-one default preserved.
- Reservation-to-ACTIVE transition does not double-count capacity.
- No ownership bypass.
- No release of another task's reservation.
- No premature release during uncertain execution.
- No capacity oversubscription.

---

# 8. Model readiness and loading

Reuse the existing LM-03B lifecycle implementation.

Required sequence:

1. Validate the selected instance.
2. Validate the selected model.
3. Confirm reservation ownership.
4. Check model readiness.
5. Load the selected model if necessary and permitted.
6. Unload eligible idle models when required by policy.
7. Confirm the exact selected model is loaded.
8. Proceed to inference only after readiness is established.

Preserve:

- `TRUSTED_EXCLUSIVE`
- `MANAGED_IDLE_EVICTION`
- Protected workload safeguards.
- Reservation ownership.
- Lifecycle operation coordination.
- Runtime reconciliation.

Do not implement a second model-loading mechanism.

Do not silently choose another model.

Do not automatically download models.

---

# 9. Synchronous execution baseline

Implement bounded synchronous execution as the initial supported mode unless existing code already provides a truthful asynchronous lifecycle.

A synchronous request may remain active until inference completes or reaches a terminal error.

## Required behaviour

1. Admit the task.
2. Acquire or validate reservation.
3. Confirm model readiness.
4. Transition the reservation to ACTIVE.
5. Execute the inference request.
6. Enforce configured limits.
7. Validate the response.
8. Record the terminal outcome.
9. Reconcile runtime state where necessary.
10. Release gateway-owned resources when safe.
11. Return the result or failure.

Do not report task completion before inference actually finishes.

---

# 10. Task state machine

Implement explicit task states.

Recommended states:

- `PENDING`
- `RESERVED`
- `LOADING`
- `RUNNING`
- `COMPLETED`
- `FAILED`
- `TIMED_OUT`
- `CANCELLED`
- `RECOVERY_REQUIRED`

Use existing states where already established.

## Required transitions

Normal execution:

PENDING → RESERVED → LOADING → RUNNING → COMPLETED

If the model is already loaded, LOADING may be skipped.

Failure may occur at any stage.

A task must not transition to COMPLETED merely because an HTTP request succeeded.

COMPLETED requires a valid inference result and successful output validation.

## Terminal versus unresolved

Terminal:

- COMPLETED
- FAILED
- CANCELLED, only when confirmed

Potentially unresolved:

- TIMED_OUT
- RECOVERY_REQUIRED

Do not treat timeout as proof that runtime execution stopped.

---

# 11. Task status

Implement:

`task_status`

Required response:

- Task ID.
- Instance ID.
- Model ID.
- Task state.
- Submission timestamp.
- Start timestamp, if started.
- Completion timestamp, if terminal.
- Failure category, if applicable.
- Failure reason, if applicable.
- Whether the outcome is definitive.
- Whether reconciliation is required.

Task status must reflect actual gateway knowledge.

If synchronous execution provides no durable task registry, document the supported status scope.

Do not claim that task history survives process restart unless implemented.

---

# 12. Cancellation

Implement:

`cancel_task`

Cancellation must be truthful.

## Supported cancellation

If the installed LM Studio API supports a verified cancellation mechanism:

1. Validate task ownership.
2. Request cancellation.
3. Confirm cancellation.
4. Reconcile execution state.
5. Release resources when safe.
6. Report CANCELLED only when confirmed.

## Unsupported cancellation

If reliable cancellation cannot be implemented:

- Return `CANCELLATION_UNSUPPORTED`.
- Do not claim the task stopped.
- Preserve protection while execution may continue.
- Document the limitation.

Do not equate HTTP client disconnection with confirmed runtime cancellation.

Do not implement fake cancellation.

---

# 13. Timeout management

Maintain separate limits for:

1. Connection timeout.
2. Model-loading timeout.
3. Inference timeout.
4. Overall task timeout.

All limits must be positive and bounded.

## Overall deadline

The overall task deadline must include:

- Reservation acquisition.
- Model loading.
- Inference.
- Output validation.
- Required reconciliation.

Do not allow nested timeouts to silently exceed the overall task deadline.

## Timeout outcome

If inference times out:

- Record the timeout.
- Do not automatically retry.
- Do not assume inference stopped.
- Preserve relevant reservation protection.
- Attempt bounded reconciliation where supported.
- Report unresolved execution when necessary.

Do not release capacity merely because the client timed out.

---

# 14. Input and output limits

Enforce:

- Maximum prompt size.
- Maximum output tokens.
- Maximum returned response size.
- Maximum task duration.
- Maximum structured-output size.

Use conservative configurable limits.

Document their defaults and permitted ranges.

Reject invalid or excessive requests before inference.

Do not silently truncate structured JSON and report success.

If output is truncated, report an explicit output-limit failure.

Do not claim precise context-window enforcement unless model-specific context information is available.

---

# 15. Error classification

Return structured errors for:

- `INSTANCE_UNAVAILABLE`
- `MODEL_NOT_INSTALLED`
- `INSTANCE_BUSY`
- `MODEL_LOAD_BLOCKED`
- `CONTEXT_EXCEEDED`
- `INFERENCE_FAILED`
- `INFERENCE_TIMEOUT`
- `INVALID_OUTPUT`
- `OUTPUT_LIMIT_EXCEEDED`
- `CANCELLATION_UNSUPPORTED`
- `RESERVATION_INVALID`
- `RESERVATION_OWNER_MISMATCH`
- `RECOVERY_REQUIRED`

Preserve existing error codes where applicable.

Do not create incompatible public contracts unnecessarily.

Every error should identify:

- Affected task.
- Affected instance.
- Requested model.
- Failure category.
- Failure reason.
- Whether the outcome is definitive.
- Whether retrying the same operation is safe.
- Whether reconciliation is required.

Do not expose credentials.

---

# 16. Failure isolation

A task failure must affect the smallest safe scope.

## Task-level failure

Examples:

- Invalid JSON.
- Schema violation.
- Definitive inference rejection.

Expected:

- Task reports FAILED.
- Reservation cleanup follows ownership rules.
- Instance remains usable when healthy.

## Instance-level uncertainty

Examples:

- Inference may still be running after timeout.
- Runtime becomes unreachable.
- Execution state cannot be reconciled.

Expected:

- Affected instance blocks conflicting admission.
- Relevant reservation remains protected.
- Other instances remain operational.
- Gateway continues responding.

## Gateway-level failure

Reserve gateway-wide failure classification for actual gateway-wide faults.

Do not escalate ordinary model or inference failures into gateway-wide failure.

---

# 17. Agent-facing continuation

GitHub Copilot must receive sufficient information to decide whether to attempt another model or instance.

The gateway must not make that decision automatically.

Required diagnostics:

- Task outcome.
- Instance health.
- Admission readiness.
- Model eligibility, where available.
- Reservation status.
- Failure reason.
- Reconciliation requirement.
- Retry safety.

Do not claim another model or instance is available unless it has been checked.

Do not implement automatic failover.

---

# 18. Logging and security

## Logging

Record safe operational metadata:

- Task ID.
- Instance ID.
- Model ID.
- State transitions.
- Duration.
- Failure category.
- Resource cleanup outcome.

Do not log prompts or model responses by default.

Do not log:

- Reservation ownership credentials.
- Authentication tokens.
- Private keys.
- Sensitive environment variables.

## Security

Local models must not receive:

- Arbitrary shell access.
- Repository-write tools.
- Database execution tools.
- Unrestricted filesystem access.
- Internal resource-provider credentials.

Inference requests must contain only explicitly supplied task input.

Do not implement resource access during LM-04.

---

# 19. Offline automated tests

Use deterministic mocked LM Studio responses.

## Submission

Test:

1. Valid task.
2. Missing task ID.
3. Missing model.
4. Missing instance.
5. Empty prompt.
6. Excessive prompt.
7. Invalid timeout.
8. Invalid output-token limit.
9. Unsupported output mode.
10. Missing JSON Schema.

## Reservation and loading

Test:

1. Gateway-acquired reservation.
2. Caller-supplied reservation.
3. Invalid ownership.
4. Model already loaded.
5. Model loading required.
6. Loading blocked.
7. Protected model prevents eviction.
8. Reservation expiry.
9. Capacity-one concurrency.

## Execution

Test:

1. Successful text response.
2. Successful JSON response.
3. Malformed JSON.
4. Schema violation.
5. Empty response.
6. Truncated response.
7. Context exceeded.
8. Inference failure.
9. Inference timeout.
10. Runtime disconnection.

## Task lifecycle

Test:

1. Valid state transitions.
2. Duplicate task ID while running.
3. Duplicate completed task.
4. Duplicate failed task.
5. Same task ID with different request.
6. Status after completion.
7. Status after failure.
8. Unsupported cancellation.
9. Confirmed cancellation, if supported.
10. Uncertain execution protection.

## Failure isolation

Test:

1. Failed task does not disable instance.
2. Uncertain execution blocks affected instance.
3. Other instance remains operational.
4. Gateway remains responsive.
5. Capacity restored after definitive resolution.

## Protocol

Test:

1. MCP stdio startup.
2. MCP initialisation.
3. Tool discovery.
4. `submit_task` invocation.
5. `task_status` invocation.
6. `cancel_task` invocation.
7. Structured error responses.

No live inference is authorised.

---

# 20. Regression validation

Run:

1. Targeted LM-04 tests.
2. Complete pytest suite.
3. Ruff.
4. Python compilation.
5. MCP stdio protocol tests.
6. `git diff --check`.

Record:

- Exact commands.
- Exit codes.
- Test counts.
- Failed tests.
- Tests not run.

Do not claim PASS based solely on aggregate test counts.

Map each LM-04 requirement to actual test functions.

---

# 21. Permitted changes

This gate authorises:

- Task execution modules.
- Task state tracking.
- Inference client integration.
- JSON Schema validation.
- Task-related MCP tools.
- Targeted tests.
- Directly affected documentation.
- Necessary dependency declarations.

Modify existing LM-03B modules only where integration requires it.

Preserve previously validated behaviour.

Do not introduce unrelated architectural changes.

---

# 22. Prohibited changes

Do not:

- Execute live inference.
- Download models.
- Install models.
- Change LM Studio settings.
- Modify unrelated instance configuration.
- Implement automatic model selection.
- Implement automatic instance failover.
- Implement persistent task infrastructure.
- Introduce a database.
- Implement an external scheduler.
- Implement operator notifications.
- Implement the administration web interface.
- Implement internal resource access.
- Implement arbitrary shell tools.
- Implement repository-write tools.
- Implement database execution tools.
- Commit or push.
- Begin LM-05.

Do not automatically proceed to LM-04.V.

---

# 23. Required handback

## A. Verdict

PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL

## B. Discovery

List existing functionality and classify:

- IMPLEMENTED
- VERIFIED
- INCOMPLETE
- MISSING
- BLOCKED

## C. Files changed

List exact repository paths.

Distinguish new files from modifications.

## D. MCP contracts

Provide exact schemas for:

- `submit_task`
- `task_status`
- `cancel_task`

## E. Task lifecycle

Report:

- Supported execution mode.
- Task states.
- Status persistence scope.
- Cancellation capability.
- Idempotency scope.

## F. Reservation integration

Report:

- Gateway-acquired reservations.
- Caller-supplied reservations.
- Ownership enforcement.
- ACTIVE transitions.
- Cleanup.
- Uncertain-operation protection.

## G. Structured output

Report:

- JSON parsing.
- JSON Schema validation.
- Invalid-output handling.
- Output-limit handling.

## H. Failure handling

Report:

- Definitive failures.
- Uncertain execution.
- Instance isolation.
- Agent-facing diagnostics.

## I. Validation

Provide:

- Test counts.
- Exact commands.
- Exit codes.
- Protocol validation.
- Tests not run.

## J. Limitations

Identify:

- Unsupported asynchronous execution.
- Unsupported cancellation.
- Process-local task state.
- Process-local reservations.
- Restart limitations.
- Administrator-declared exclusivity.
- Unverified runtime cancellation behaviour.

## K. Next action

State whether LM-04.V is ready for separate approval.

Do not execute live inference.

---

# 24. Acceptance criteria

LM-04 passes offline when:

1. Existing implementation has been inspected.
2. Task submission contract is implemented.
3. Explicit instance and model selection is enforced.
4. Input and output limits are enforced.
5. Reservation integration is correct.
6. Model loading reuses LM-03B.
7. Inference execution is bounded.
8. Task status is truthful.
9. Cancellation support is truthful.
10. Duplicate task execution is prevented.
11. JSON Schema validation works.
12. Invalid output is reported without silent repair.
13. Definitive failures are accurately classified.
14. Uncertain execution remains protected.
15. Instance-level failure isolation works.
16. Other instances remain operational.
17. Agent-facing diagnostics are actionable.
18. Security boundaries are preserved.
19. Targeted tests pass.
20. Regression tests pass.
21. MCP protocol tests pass.
22. No live inference occurs.
23. No unauthorised changes occur.

## Verdict rules

**PASS**

All mandatory requirements verified.

**PASS_WITH_LIMITATIONS**

Mandatory requirements verified with documented non-blocking limitations.

**BLOCKED**

A mandatory prerequisite is unavailable or safe implementation cannot proceed.

**FAIL**

A mandatory acceptance criterion fails.

**RECOVERY_REQUIRED**

Operational state requiring reconciliation, not a successful gate verdict.

Do not classify an ordinary inference failure as a gateway-wide showstopper.

---

# 25. Expected outcome

Report actual results rather than assume success.

The intended outcome is:

- LM-04 task execution: IMPLEMENTED.
- Synchronous bounded inference: VERIFIED OFFLINE.
- Structured JSON validation: VERIFIED OFFLINE.
- Reservation integration: VERIFIED OFFLINE.
- Task status: VERIFIED OFFLINE.
- Cancellation: VERIFIED or explicitly UNSUPPORTED.
- Asynchronous execution: UNSUPPORTED unless truthfully implemented.
- Failure isolation: VERIFIED OFFLINE.
- Regression tests: PASS.
- Live inference: NOT RUN.
- LM-04.V: AWAITING SEPARATE APPROVAL.
- LM-05: NOT STARTED.

END OF LM-04 REVISION 2.