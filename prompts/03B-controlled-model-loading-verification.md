# LM-03B: Controlled Model Loading and Readiness Verification

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-03B  
**Prerequisite:** LM-03A accepted with documented limitations  
**Implementation language:** Python 3.12+  
**MCP transport:** stdio  
**Execution environment:** Windows / VS Code / GitHub Copilot Agent  
**Status:** Implementation and offline validation authorised  
**Live model loading:** Requires separate explicit approval  
**Next gate:** LM-04, requiring separate approval

---

# 0. Objective

Implement controlled loading of installed LM Studio models through the existing Python MCP gateway.

GitHub Copilot must be able to request loading of an explicitly selected model on an explicitly selected LM Studio instance.

The gateway must:

1. Validate the selected instance and model.
2. Verify reservation ownership.
3. Enforce LM-03A readiness and capacity controls.
4. Evaluate model-loading eligibility.
5. Prevent conflicting operations.
6. Load the selected model only when authorised.
7. Confirm model readiness.
8. Report loading outcomes accurately.
9. Preserve existing workloads.
10. Never automatically evict another model.

This gate implements model loading only.

Do not implement inference execution, task scheduling or internal resource access.

---

# 1. Mandatory preflight

Before modifying files:

1. Read `AGENTS.md`.
2. Read `README.md`.
3. Read `docs/architecture.md`.
4. Read `docs/validation-matrix.md`.
5. Read `prompts/03-guarded-model-loading.md`.
6. Read the accepted LM-03A handback.
7. Inspect `registry.py`.
8. Inspect `health.py`.
9. Inspect `inventory.py`.
10. Inspect `reservations.py`.
11. Inspect `server.py`.
12. Inspect existing tests.
13. Inspect the actual LM Studio API version.
14. Record Git status.

Identify the installed MCP SDK version.

Use the supported API rather than assuming older FastMCP examples apply.

Preserve validated LM-01, LM-02 and LM-03A functionality.

Do not recreate the project.

---

# 2. Authoritative operating assumptions

## 2.1 TRUSTED_EXCLUSIVE

The initial deployment uses administrator-declared TRUSTED_EXCLUSIVE instances.

The gateway may rely on that declaration for admission.

It must not claim that external access is technically prevented.

## 2.2 Single authoritative gateway

Reservations are process-local.

The initial deployment assumes one authoritative MCP gateway process per managed LM Studio instance.

Do not claim cross-process reservation guarantees.

## 2.3 GitHub Copilot selects the model

Every loading request must explicitly identify:

- Instance ID.
- Model ID.

The MCP gateway must not substitute another model or instance.

## 2.4 No automatic eviction

Automatic unloading of another model is prohibited.

If loading requires eviction, return BLOCKED.

Do not override this safeguard.

---

# 3. LM Studio API capability discovery

Inspect the installed LM Studio native API.

Identify:

- Supported model-loading endpoint.
- Request schema.
- Response schema.
- Loading-state reporting.
- Model-readiness reporting.
- Loading timeout behaviour.
- Resource information exposed by the API.
- Error responses.
- Model identifiers accepted by the API.

Use the API actually supported by the installed LM Studio version.

Do not assume `/api/v0/models` supports loading operations.

Use the appropriate native model-management API where available.

## Compatibility

The implementation must support future LM Studio versions through a clearly defined adapter.

Do not silently substitute unsupported API calls.

If loading is unsupported:

Return `UNSUPPORTED_OPERATION`.

---

# 4. MCP tool contract

Implement:

`load_model`

## Required inputs

- `instance_id`
- `model_id`
- `reservation_id`
- `owner_credential`
- `loading_timeout_seconds`, optional

Do not accept an unspecified model or instance.

## Required output

Return:

- Instance ID.
- Requested model ID.
- Reservation ID.
- Operation status.
- Whether the model was already loaded.
- Whether loading was attempted.
- Whether loading succeeded.
- Whether readiness was confirmed.
- Loading start timestamp.
- Completion timestamp.
- Elapsed loading time.
- API endpoint/version used.
- Resource evidence.
- Reason code.
- Diagnostic message.

Do not include ownership credentials in the response.

## Loading states

Use:

- ALREADY_LOADED
- VALIDATING
- LOADING
- READY
- BLOCKED
- FAILED
- TIMED_OUT
- READINESS_UNKNOWN

Do not report READY until readiness is confirmed.

---

# 5. Reservation enforcement

Model loading must require a valid LM-03A reservation.

Before loading:

1. Validate reservation ID.
2. Validate ownership credential.
3. Confirm reservation instance matches the request.
4. Confirm reservation model matches the request.
5. Confirm reservation is not released or expired.
6. Confirm the reservation owns a capacity slot.
7. Confirm no conflicting loading operation exists.

Do not permit model loading without a valid reservation.

## Reservation state

Loading must not incorrectly mark inference as ACTIVE.

Preserve the distinction between:

- Capacity reserved.
- Model loading.
- Inference running.

If the existing reservation lifecycle cannot represent loading safely, introduce a narrowly scoped loading-operation state without changing the established meaning of ACTIVE.

Do not release a reservation while a loading operation is unresolved.

---

# 6. Loading eligibility

Reuse the LM-03A `model_load_eligibility` implementation.

Do not duplicate or bypass its policy.

Required checks:

1. Instance exists.
2. Instance is enabled.
3. Health is acceptable.
4. Operating mode permits admission.
5. Model exists.
6. Model is installed.
7. Loading API is supported.
8. Automatic loading is permitted.
9. Reservation is valid.
10. Reservation ownership is established.
11. No conflicting operation exists.
12. No gateway-managed workload would be disrupted.
13. Resource sufficiency is established.
14. No automatic eviction is required.

Eligibility must be revalidated immediately before the loading operation.

A previously successful eligibility check is not permanent authorisation.

---

# 7. Resource sufficiency

Do not infer that a model can be loaded solely because it is installed.

Inspect available runtime evidence.

Potential evidence includes:

- Available memory.
- Model memory requirements.
- Existing loaded models.
- Runtime capacity.
- Model-loading API constraints.

Only use measurements actually exposed by supported APIs or independently verified runtime information.

## Unknown resources

If resource sufficiency cannot be established:

- Do not claim sufficient capacity.
- Return READINESS_UNKNOWN or BLOCKED.
- Identify missing evidence.

Do not use model-file size as proof of runtime memory requirements.

## Already-loaded models

If the selected model is already loaded:

- Return ALREADY_LOADED.
- Do not reload it.
- Do not unload another model.
- Preserve the reservation.

---

# 8. Loading concurrency

Use instance-scoped coordination.

Requirements:

1. Prevent simultaneous conflicting load operations.
2. Preserve existing reservations.
3. Prevent duplicate loading of the same model.
4. Protect active workloads.
5. Ensure loading operations cannot bypass capacity controls.

Do not hold an instance-wide coordination lock across a slow HTTP loading request.

Instead:

1. Acquire the lock.
2. Validate and claim the loading operation.
3. Release the lock.
4. Execute the bounded API request.
5. Reacquire the lock.
6. Commit the observed result.
7. Release the lock.

Other callers must observe the in-progress loading state.

Do not permit another conflicting operation while loading is underway.

---

# 9. Loading execution

Use HTTPX and the existing instance configuration.

Requirements:

- Configured endpoint only.
- Configured authentication.
- TLS verification.
- Explicit timeout.
- No network scanning.
- No credentials in logs.
- No silent endpoint substitution.

## Request execution

Submit the selected model identifier exactly as required by the verified LM Studio API.

Do not alter the model identifier without an explicit documented mapping.

## Response handling

Parse and validate the API response.

Distinguish:

- Request accepted.
- Loading in progress.
- Loading completed.
- Model ready.
- Loading failed.

An accepted HTTP request does not establish successful model loading.

---

# 10. Readiness confirmation

After loading, verify the selected model's runtime state.

Use supported inventory or readiness endpoints.

Confirm:

1. The requested model is loaded.
2. The model identifier matches.
3. Loading is complete.
4. No conflicting operation remains.
5. The instance remains healthy.

Do not execute inference merely to establish readiness during LM-03B.

If the API cannot confirm readiness:

Return READINESS_UNKNOWN.

Do not report READY.

---

# 11. Timeout and uncertain outcomes

Use separate timeouts for:

- Connection.
- Loading request.
- Readiness polling.
- Overall loading operation.

## Timeout behaviour

A timeout does not prove that loading stopped.

If the request times out:

1. Preserve the loading-operation record.
2. Inspect the model state where possible.
3. Do not immediately release protected capacity.
4. Return TIMED_OUT or READINESS_UNKNOWN.
5. Identify whether reconciliation is required.

Do not automatically retry a potentially active loading operation.

## Recovery

Provide a bounded reconciliation mechanism.

It must inspect actual runtime state before clearing an uncertain loading operation.

Do not force-release reservations when loading status remains unknown.

---

# 12. Idempotency

Repeated loading requests for the same reservation and model must not initiate duplicate operations.

Required behaviour:

- Already loaded: return ALREADY_LOADED.
- Loading in progress: return existing operation status.
- Completed successfully: return the recorded outcome.
- Failed: report failure.
- Uncertain: require reconciliation.

Do not use a new loading request to conceal an unresolved previous operation.

---

# 13. Error contracts

Use structured errors consistent with existing MCP tools.

Required examples:

- INSTANCE_NOT_FOUND
- INSTANCE_DISABLED
- INSTANCE_OFFLINE
- MODEL_NOT_FOUND
- MODEL_NOT_INSTALLED
- MODEL_LOAD_BLOCKED
- MODEL_LOAD_FAILED
- MODEL_LOADING
- RESOURCE_UNAVAILABLE
- RESERVATION_NOT_FOUND
- RESERVATION_OWNER_MISMATCH
- RESERVATION_EXPIRED
- RESERVATION_CONFLICT
- LOADING_TIMEOUT
- READINESS_UNKNOWN
- UNSUPPORTED_OPERATION

Every failure must identify:

- Operation.
- Instance.
- Model.
- Reason code.
- Diagnostic explanation.
- Whether retrying is safe.

Do not expose credentials.

---

# 14. Automated offline tests

Use deterministic mocked LM Studio responses.

## 14.1 Eligibility tests

Test:

1. Valid reservation.
2. Invalid reservation.
3. Invalid ownership credential.
4. Model mismatch.
5. Instance mismatch.
6. Model not installed.
7. Loading disabled.
8. Unsupported loading API.
9. Insufficient resources.
10. Unknown resource sufficiency.
11. Eviction required.
12. Active workload conflict.

## 14.2 Loading tests

Test:

1. Already-loaded model.
2. Successful loading.
3. Loading accepted but not completed.
4. Loading failure.
5. Loading timeout.
6. Readiness confirmation.
7. Readiness unavailable.
8. Unexpected API response.
9. Authentication failure.
10. Network interruption.

## 14.3 Concurrency tests

Test:

1. Two simultaneous requests for the same model.
2. Two requests for different models on one instance.
3. Loading while another task is active.
4. Duplicate request idempotency.
5. Reservation expiration during loading.
6. Loading completion after request timeout.
7. Recovery from uncertain loading state.

## 14.4 Regression tests

Run the complete LM-01, LM-02 and LM-03A test suite.

Preserve existing functionality.

---

# 15. MCP protocol validation

Use an actual MCP stdio client session.

Verify:

1. Server initialisation.
2. Tool discovery.
3. `load_model` registration.
4. Request validation.
5. Structured responses.
6. Structured errors.
7. stdout protocol integrity.

Do not claim MCP protocol PASS based solely on direct Python function calls.

Use mocks for loading operations.

---

# 16. Live validation boundary

**Live model loading is not authorised by this prompt.**

During LM-03B implementation:

- Do not load models.
- Do not unload models.
- Do not download models.
- Do not execute inference.

Read-only inspection of LM Studio API capabilities is permitted.

After offline validation, provide a separate proposed live-loading test.

That test must identify:

- Exact instance.
- Exact model.
- Existing loaded models.
- Expected resource impact.
- Reservation requirements.
- Recovery procedure.

Wait for explicit approval before executing it.

---

# 17. Restrictions

Do not:

- Implement inference.
- Implement task scheduling.
- Implement task queuing.
- Introduce a database.
- Implement internal resource providers.
- Modify unrelated repositories.
- Change Windows security settings.
- Modify LM Studio configuration.
- Implement LM-04.
- Commit or push.

Do not weaken LM-03A safeguards.

Stop if safe implementation requires a new architectural decision.

---

# 18. Required handback

## A. Verdict

PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL

## B. Files changed

List exact repository paths.

## C. API implementation

Report:

- LM Studio API version.
- Loading endpoint.
- Request/response contract.
- Capability detection.

## D. Loading safeguards

Report:

- Reservation validation.
- Resource sufficiency.
- Concurrency controls.
- Eviction prevention.
- Idempotency.
- Timeout recovery.

## E. Validation

Report:

- Pytest results.
- Ruff results.
- Python compilation.
- MCP protocol tests.
- Tests not run.

## F. Security

Confirm:

- No credentials logged.
- No unauthorised model-state changes.
- No network scanning.
- No silent model substitution.
- No automatic eviction.

## G. Limitations

Identify unsupported runtime signals and unresolved resource checks.

## H. Proposed live test

Specify the smallest safe live-loading test for separate approval.

Do not execute it.

---

# 19. Completion criteria

LM-03B implementation is complete when:

1. `load_model` is implemented.
2. Explicit instance/model selection is enforced.
3. Valid reservations are required.
4. Ownership credentials are validated.
5. LM-03A eligibility is reused.
6. Resource safeguards remain effective.
7. Conflicting loads are prevented.
8. Already-loaded models are reused.
9. Loading results are validated.
10. Readiness confirmation is implemented.
11. Timeouts preserve uncertain state.
12. Idempotency is implemented.
13. Automatic eviction remains prohibited.
14. Existing MCP tools remain functional.
15. Offline tests pass.
16. MCP protocol tests pass.
17. No live model loading occurs.
18. No inference occurs.

### Expected outcome

**LM-03B LOADING IMPLEMENTATION: COMPLETE**

**RESERVATION ENFORCEMENT: IMPLEMENTED**

**MODEL READINESS CONFIRMATION: IMPLEMENTED**

**AUTOMATIC EVICTION: PROHIBITED**

**OFFLINE TESTS: PASS**

**MCP PROTOCOL VALIDATION: PASS**

**LIVE MODEL LOADING: NOT RUN**

**INFERENCE: NOT RUN**

**LM-04: REQUIRES SEPARATE APPROVAL**

END OF LM-03B.