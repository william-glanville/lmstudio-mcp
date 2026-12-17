# LM-03B: Operator-Managed Model Provisioning and Controlled Loading

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-03B Policy Revision  
**Prerequisite:** LM-03A accepted; LM-03B loading implementation completed  
**Implementation language:** Python 3.12+  
**MCP transport:** stdio  
**Execution environment:** Windows / VS Code / GitHub Copilot Agent  
**Status:** Policy revision, implementation and offline validation authorised  
**Live model loading:** Requires separate explicit approval  
**Next gate:** LM-03B Live Verification, followed by LM-04

---

# 0. Objective

Revise the existing LM-03B implementation to support operator-managed model provisioning.

The administrator is responsible for ensuring that installed LM Studio models are appropriate for the hardware and intended workloads.

GitHub Copilot selects from the models already available on configured LM Studio instances.

The MCP gateway validates the selection, enforces reservation safeguards and performs authorised loading operations.

**An installed model on an enabled, operator-managed LM Studio instance is an approved candidate for a loading attempt.**

Unknown RAM or VRAM availability must not independently prevent loading.

However, this policy does not guarantee that loading will succeed.

LM Studio remains responsible for determining whether the selected model can actually be loaded.

## Required outcomes

1. Operator-managed provisioning policy.
2. Installed-model loading eligibility.
3. Removal of mandatory RAM/VRAM admission evidence.
4. Preservation of reservation safeguards.
5. Preservation of active-workload protection.
6. Prevention of automatic model eviction.
7. Runtime loading-failure handling.
8. Model inventory reconciliation.
9. Operator approval for new model acquisition.
10. Updated tests and documentation.

Do not redesign the existing MCP server.

---

# 1. Mandatory discovery

Before modifying files:

1. Read `AGENTS.md`.
2. Read `README.md`.
3. Read `docs/architecture.md`.
4. Read `docs/validation-matrix.md`.
5. Read the accepted LM-03A handback.
6. Read the LM-03B implementation handback.
7. Inspect `registry.py`.
8. Inspect `health.py`.
9. Inspect `inventory.py`.
10. Inspect `reservations.py`.
11. Inspect `loading.py`.
12. Inspect `server.py`.
13. Inspect the existing test suite.
14. Inspect the actual LM Studio API capabilities.
15. Record Git status.

Identify the precise checks currently causing loading to be blocked when resource information is unavailable.

Preserve validated behaviour unrelated to this policy change.

Do not recreate the project.

---

# 2. Authoritative provisioning policy

## 2.1 Operator-managed provisioning

The administrator is responsible for:

- Selecting models suitable for each LM Studio instance.
- Downloading models.
- Installing models.
- Managing model storage.
- Determining appropriate model sizes.
- Maintaining available hardware resources.
- Removing unsuitable models.

The MCP gateway must not independently perform these administrative operations.

## 2.2 Installed models

A model reported as installed by the authoritative LM Studio inventory is considered an approved candidate for loading.

This approval is conditional on the remaining operational safeguards.

Installed status does not imply:

- Sufficient memory.
- Guaranteed loading success.
- Guaranteed inference performance.
- Unlimited context capacity.
- Permission to evict another model.

## 2.3 Model selection

GitHub Copilot remains responsible for selecting:

- Instance ID.
- Model ID.
- Task requirements.

The gateway must not silently substitute another model or instance.

## 2.4 Automatic loading

Automatic loading of installed models is permitted when all non-resource safeguards pass.

The gateway must use the existing reservation and loading workflow.

---

# 3. Model-size guideline

The intended deployment generally uses lightweight models within a **16 GB model-size range**.

Treat this as an operator provisioning guideline.

Do not implement 16 GB as an automatic rejection threshold.

Where available, record:

- Model size.
- Quantisation.
- Context capacity.
- Model architecture.
- Runtime requirements.

Unknown values must remain unknown.

Do not infer runtime RAM or VRAM requirements solely from downloaded model size.

Models exceeding the guideline may be reported to GitHub Copilot for consideration.

An already installed model must not be rejected solely because it exceeds the guideline.

---

# 4. Revised resource-admission policy

Modify the existing LM-03A loading-eligibility logic.

## Previous behaviour

Unknown resource sufficiency blocks model loading.

## Revised behaviour

Unknown RAM/VRAM availability does not independently block loading when:

1. The instance is enabled.
2. The instance is healthy.
3. The operating mode permits admission.
4. The model is installed.
5. Automatic loading is enabled.
6. A valid reservation exists.
7. Reservation ownership is verified.
8. No conflicting gateway-managed workload exists.
9. No conflicting loading operation exists.
10. No automatic eviction is required.

## Resource evidence

Continue collecting available resource information.

Distinguish:

- Sufficient resources reported.
- Insufficient resources reported.
- Resource availability unknown.

### Sufficient

Loading may proceed when all other safeguards pass.

### Insufficient

Block loading when the runtime explicitly reports insufficient resources.

### Unknown

Loading may proceed under the operator-managed provisioning policy.

Report:

`resource_assessment = OPERATOR_PROVISIONED_UNVERIFIED`

Do not report unknown capacity as verified sufficient capacity.

## Critical distinction

**Operator approval permits a loading attempt. It does not establish that the model will fit in memory.**

---

# 5. Loading eligibility

Preserve:

`model_load_eligibility`

Required inputs:

- Instance ID.
- Model ID.
- Reservation ID.
- Reservation ownership credential.

## Eligibility requirements

Validate:

1. Instance exists.
2. Instance is enabled.
3. Health is acceptable.
4. Operating mode permits admission.
5. Model exists.
6. Model is installed.
7. Loading API is supported.
8. Automatic loading is enabled.
9. Reservation is valid.
10. Reservation ownership is established.
11. No conflicting loading operation exists.
12. No gateway-managed workload would be disrupted.
13. No automatic eviction is required.

Unknown memory availability must not independently fail eligibility.

## Eligibility response

Return:

- Instance ID.
- Model ID.
- Reservation ID.
- Eligibility state.
- Model-loaded status.
- Loading-required status.
- Resource assessment.
- Conflicting workloads.
- Eviction requirement.
- Reason code.
- Evidence timestamp.

Eligibility states:

- ELIGIBLE
- BLOCKED
- UNKNOWN

An installed model may return ELIGIBLE with resource assessment OPERATOR_PROVISIONED_UNVERIFIED.

Do not treat eligibility as evidence that loading has succeeded.

---

# 6. Preserve LM-03A admission safeguards

The following requirements remain mandatory.

## Operating mode

Use the accepted operating modes:

- TRUSTED_EXCLUSIVE
- SHARED_UNVERIFIED

TRUSTED_EXCLUSIVE remains administrator-declared.

SHARED_UNVERIFIED remains the conservative default.

## Reservations

Loading requires:

- Valid reservation.
- Correct instance.
- Correct model.
- Valid ownership credential.
- Available reserved capacity.

## Concurrency

Default to one active workload per instance.

Prevent conflicting load operations.

## Active-workload protection

Do not interrupt gateway-managed workloads.

## Lease protection

Do not release protected capacity while a loading operation is unresolved.

## Cross-process limitation

Reservations remain process-local unless separately extended.

Do not claim cross-process coordination.

---

# 7. Automatic eviction prohibition

Automatic unloading or eviction of another model remains prohibited.

Before loading, inspect the existing loaded-model inventory.

Record the loaded model identifiers.

## Runtime eviction behaviour

Inspect the installed LM Studio API and runtime configuration to determine whether loading may automatically evict another model.

Do not assume that omitting an explicit unload request prevents runtime-managed eviction.

Where supported, explicitly disable eviction for the loading request.

If the runtime cannot establish that existing loaded models will be preserved, do not claim that eviction prevention is verified.

### Required handling

For ordinary automatic loading, block operations known to require eviction.

Where runtime eviction behaviour cannot be reliably controlled or established, report the uncertainty and require a separately approved controlled live test before treating the operation as safe.

Do not silently weaken the no-eviction policy.

---

# 8. Existing loaded models

If the requested model is already loaded:

1. Return ALREADY_LOADED.
2. Do not reload it.
3. Do not unload another model.
4. Preserve the reservation.
5. Report the actual loaded model identifier.

Do not initiate a loading request unnecessarily.

---

# 9. Controlled model loading

Preserve the existing MCP tool:

`load_model`

Required inputs:

- Instance ID.
- Model ID.
- Reservation ID.
- Ownership credential.
- Optional loading timeout.

## Loading execution

Use the supported LM Studio native API.

For the currently implemented adapter, inspect and validate:

`POST /api/v1/models/load`

Do not hard-code unsupported API assumptions.

Submit the exact selected model identifier.

Do not silently substitute another model.

## Loading result

Return:

- Instance ID.
- Model ID.
- Reservation ID.
- Loading status.
- Already-loaded indicator.
- Loading-attempted indicator.
- Readiness confirmation.
- Resource assessment.
- Start timestamp.
- Completion timestamp.
- Elapsed duration.
- API version.
- Reason code.
- Diagnostic message.

Do not expose reservation credentials.

---

# 10. Runtime loading failures

If LM Studio cannot load the selected model:

1. Capture the actual error.
2. Preserve the operation state.
3. Determine whether loading has stopped.
4. Reconcile model inventory.
5. Determine whether the model is loaded, unloaded or uncertain.
6. Preserve protected capacity until the operation is resolved.
7. Return a structured failure.

Use appropriate codes:

- MODEL_LOAD_FAILED
- RESOURCE_UNAVAILABLE
- LOADING_TIMEOUT
- READINESS_UNKNOWN
- MODEL_LOAD_BLOCKED

Do not fabricate a resource diagnosis from a generic loading failure.

## Retry policy

Do not automatically retry an uncertain loading operation.

Do not silently select another model.

Do not automatically download an alternative.

Return control to GitHub Copilot.

---

# 11. Post-loading verification

After a successful loading response:

1. Query authoritative model inventory.
2. Confirm the requested model is loaded.
3. Confirm the model identifier matches.
4. Confirm loading has completed.
5. Confirm the instance remains healthy.
6. Compare loaded-model inventory before and after loading.

## Eviction detection

If a previously loaded model disappears unexpectedly:

- Report an unexpected model-state change.
- Mark the operation as failing the no-eviction acceptance criterion.
- Preserve diagnostic evidence.
- Do not conceal the event.
- Do not automatically reload or unload models.

Do not report a successful protected loading operation merely because the requested model became available.

---

# 12. New model acquisition

GitHub Copilot may determine that a model not currently installed would be more suitable for a task.

In that situation:

1. Identify the proposed model.
2. Explain why it may be preferable.
3. Identify a proposed source.
4. Report known model size and hardware considerations.
5. Request operator approval.

## Prohibited automatic operations

Do not:

- Download models.
- Install models.
- Replace models.
- Remove models.
- Modify model storage.
- Change LM Studio runtime settings.
- Evict loaded models.

Model acquisition remains operator-managed.

## Unavailable model response

Return:

`MODEL_NOT_INSTALLED`

Include sufficient information for GitHub Copilot to request operator action.

Do not automatically search for or download a replacement.

---

# 13. Structured diagnostics

Preserve existing error conventions.

Add or extend diagnostics only where required.

Relevant codes include:

- INSTANCE_NOT_FOUND
- INSTANCE_DISABLED
- INSTANCE_OFFLINE
- INSTANCE_BUSY
- MODEL_NOT_FOUND
- MODEL_NOT_INSTALLED
- MODEL_LOADING
- MODEL_LOAD_BLOCKED
- MODEL_LOAD_FAILED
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
- Error code.
- Diagnostic explanation.
- Retry safety.
- Whether operator action is required.

Do not expose credentials.

---

# 14. Automated offline tests

Use deterministic mocked LM Studio responses.

## 14.1 Provisioning policy

Test:

1. Installed model is an approved loading candidate.
2. Model not installed is rejected.
3. Unknown RAM availability does not independently block loading.
4. Explicit insufficient resources block loading.
5. Operator provisioning assumption is reported.
6. Model-size guideline does not automatically reject installed models.
7. Missing model size remains unknown.
8. New model acquisition requires operator action.

## 14.2 Reservation safeguards

Test:

1. Valid reservation.
2. Invalid reservation.
3. Invalid ownership credential.
4. Instance mismatch.
5. Model mismatch.
6. Busy instance.
7. Conflicting loading operation.
8. Expired reservation.
9. ACTIVE workload protection.
10. Reservation preservation during uncertain loading.

## 14.3 Loading behaviour

Test:

1. Already-loaded model.
2. Successful loading.
3. Loading accepted but incomplete.
4. Runtime resource failure.
5. Loading timeout.
6. Readiness confirmation.
7. Readiness unavailable.
8. Invalid API response.
9. Network interruption.
10. Duplicate loading request.

## 14.4 Eviction protection

Test:

1. Existing loaded model preserved.
2. Loading known to require eviction is blocked.
3. Runtime eviction uncertainty is reported.
4. Unexpected model disappearance is detected.
5. No automatic reload or unload occurs.

## 14.5 Regression

Run the complete LM-01, LM-02, LM-03A and LM-03B test suite.

Preserve existing functionality.

---

# 15. MCP protocol validation

Use an actual MCP stdio client.

Verify:

1. Server initialisation.
2. Tool discovery.
3. Loading eligibility.
4. Reservation validation.
5. `load_model` invocation with mocked loading.
6. Structured responses.
7. Structured errors.
8. stdout protocol integrity.

Do not claim MCP protocol PASS based solely on direct Python calls.

---

# 16. Live validation boundary

This prompt authorises implementation and offline validation only.

Do not perform live model loading without separate approval.

Read-only LM Studio API inspection is permitted.

## Proposed live test

After offline validation, prepare a controlled test proposal identifying:

- Instance ID.
- Exact model ID.
- Existing loaded models.
- Current model inventory.
- Reservation requirements.
- Expected loading behaviour.
- Eviction controls or limitations.
- Recovery procedure.
- Post-test inventory verification.

Do not execute the test automatically.

---

# 17. Documentation

Update relevant documentation to describe:

1. Operator-managed model provisioning.
2. Installed-model loading eligibility.
3. Unknown memory admission policy.
4. The 16 GB provisioning guideline.
5. Model-loading failure handling.
6. New model acquisition approval.
7. Automatic eviction prohibition.
8. Runtime eviction limitations.
9. Existing reservation safeguards.
10. Live-loading approval requirements.

Preserve unrelated architecture decisions.

---

# 18. Restrictions

Do not:

- Implement inference.
- Implement task scheduling.
- Implement task queuing.
- Introduce a database.
- Implement internal resource providers.
- Modify unrelated repositories.
- Change Windows security settings.
- Modify LM Studio configuration.
- Automatically download models.
- Automatically unload models.
- Implement LM-04.
- Commit or push.

Do not weaken LM-03A reservation safeguards.

Stop if a new architectural decision is required.

---

# 19. Required handback

## A. Verdict

PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL

## B. Files changed

Exact repository paths.

## C. Provisioning policy

Report:

- Installed-model eligibility.
- Unknown-memory behaviour.
- Model-size guideline.
- Operator acquisition requirements.

## D. Loading safeguards

Report:

- Reservation validation.
- Concurrency controls.
- Active-workload protection.
- Eviction prevention.
- Timeout recovery.
- Idempotency.

## E. API implementation

Report:

- API version.
- Loading endpoint.
- Readiness confirmation.
- Runtime capability limitations.

## F. Validation

Report:

- Pytest results.
- Ruff results.
- Python compilation.
- MCP protocol tests.
- Tests not run.

## G. Security

Confirm:

- No credentials logged.
- No unauthorised model-state changes.
- No network scanning.
- No silent model substitution.
- No automatic eviction.
- No automatic model downloads.

## H. Limitations

Identify:

- Unverified resource capacity.
- Runtime eviction uncertainty.
- Unsupported API capabilities.
- Any deferred implementation.

## I. Proposed live test

Provide the smallest safe live-loading test for separate approval.

Do not execute it.

---

# 20. Completion criteria

This policy revision is complete when:

1. Operator-managed provisioning is implemented.
2. Installed models are eligible candidates for loading.
3. Unknown memory alone does not block loading.
4. Explicit resource insufficiency still blocks loading.
5. The 16 GB guideline is documented.
6. New model acquisition requires operator approval.
7. LM-03A reservations remain mandatory.
8. Ownership credentials remain enforced.
9. Busy-instance protection remains effective.
10. Conflicting loads are prevented.
11. Already-loaded models are reused.
12. Runtime loading failures are reported accurately.
13. Inventory reconciliation is implemented.
14. Automatic eviction remains prohibited.
15. Existing MCP tools remain functional.
16. Offline tests pass.
17. MCP protocol tests pass.
18. No live loading occurs.
19. No inference occurs.

### Expected outcome

**LM-03B PROVISIONING POLICY: IMPLEMENTED**

**OPERATOR-MANAGED MODELS: IMPLEMENTED**

**UNKNOWN MEMORY ADMISSION: PERMITTED**

**RESERVATION SAFEGUARDS: PRESERVED**

**AUTOMATIC MODEL EVICTION: PROHIBITED**

**AUTOMATIC MODEL DOWNLOAD: PROHIBITED**

**OFFLINE VALIDATION: PASS**

**LIVE MODEL LOADING: NOT RUN**

**INFERENCE: NOT RUN**

**LIVE VALIDATION: REQUIRES SEPARATE APPROVAL**

END OF LM-03B POLICY REVISION.