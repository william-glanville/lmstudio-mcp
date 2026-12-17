# LM-03A: Instance Readiness, Capacity Management and Safe Workload Reservations

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-03A  
**Prerequisite:** LM-02 accepted  
**Implementation language:** Python 3.12+  
**MCP transport:** stdio  
**Execution environment:** Windows / VS Code / GitHub Copilot Agent  
**Status:** Offline implementation and validation authorised  
**Next gate:** LM-03B, requiring separate approval

---

# 0. Objective

Implement the operational safeguards required before GitHub Copilot can automatically load models or submit inference workloads to LM Studio instances.

The gateway must support multiple configured LM Studio instances, with independent readiness, capacity and reservation management.

For the initial implementation, instances may be explicitly configured as **TRUSTED_EXCLUSIVE**.

This means the administrator declares that the instance is dedicated to the MCP gateway.

The gateway may rely on that declaration for workload admission without independently proving that no external applications are using LM Studio.

However, it must not describe that exclusivity as technically verified.

## Required capabilities

1. Instance readiness reporting.
2. Explicit operating modes.
3. Administrator-declared exclusive use.
4. Readiness evidence and freshness.
5. Workload-capacity tracking.
6. Atomic workload reservations.
7. Secure reservation ownership.
8. Renewable reservation leases.
9. Safe expiration and recovery.
10. Model-loading eligibility.
11. Active-workload protection.
12. Automatic-eviction prevention.
13. Structured diagnostics.
14. Deterministic concurrency testing.

**Do not perform actual model loading, unloading or inference during LM-03A.**

---

# 1. Mandatory discovery and preflight

Before modifying files:

1. Read `AGENTS.md`.
2. Read `README.md`.
3. Read `docs/architecture.md`.
4. Read `docs/validation-matrix.md`.
5. Read `prompts/03-guarded-model-loading.md`.
6. Inspect the completed LM-01 implementation.
7. Inspect the completed LM-02 implementation.
8. Inspect existing configuration schemas.
9. Inspect MCP tool registrations.
10. Inspect the installed MCP SDK.
11. Inspect available LM Studio runtime APIs.
12. Inspect existing tests.
13. Record Git status.

Preserve validated LM-01 and LM-02 behaviour.

Use the installed MCP SDK rather than assuming an older API.

Do not recreate the project or replace working components unnecessarily.

---

# 2. Authoritative architectural decisions

## 2.1 GitHub Copilot remains the orchestrator

GitHub Copilot selects:

- Instance ID.
- Model ID.
- Task requirements.
- Output requirements.

The MCP gateway validates and executes authorised operations.

It must not silently:

- Select another model.
- Select another instance.
- Redirect a failed request.
- Unload another model.
- Override resource restrictions.

## 2.2 Health and readiness are independent

Health establishes whether the instance is reachable and functioning.

Readiness establishes whether the instance may accept a new workload under its configured operating policy.

An instance may be ONLINE but BUSY.

HTTP connectivity alone does not establish readiness.

## 2.3 Default capacity

Default to:

**One active workload per instance.**

The limit must remain configurable.

A reservation consumes one capacity slot.

Transitioning that reservation to ACTIVE must not consume a second slot.

## 2.4 No automatic eviction

Automatic unloading or eviction of another model is prohibited.

Model loading must not disrupt an existing gateway-managed workload.

---

# 3. Instance operating modes

Implement two operating modes for the initial release.

## 3.1 TRUSTED_EXCLUSIVE

The administrator declares that the LM Studio instance is dedicated to the MCP gateway.

The gateway trusts this declaration.

### Behaviour

Under TRUSTED_EXCLUSIVE:

1. The gateway tracks its own reservations.
2. The gateway tracks its own active workloads.
3. The gateway enforces configured concurrency limits.
4. The gateway prevents conflicting model-loading operations.
5. The gateway may report READY when all gateway-observable admission conditions are satisfied.
6. External workload detection is not required for admission.
7. External exclusivity must not be reported as technically verified.

### Required limitation

The gateway cannot guarantee that another application is not independently accessing LM Studio.

This limitation must appear in:

- Configuration documentation.
- Readiness responses.
- Operational diagnostics.
- Validation results.

### Important distinction

TRUSTED_EXCLUSIVE is an **administrator-declared operating assumption**.

It is not proof of exclusive network or process access.

## 3.2 SHARED_UNVERIFIED

The instance may be used by applications outside the gateway, and external workload activity cannot be reliably determined.

This is the default operating mode.

### Behaviour

- Health checks remain available.
- Model inventory remains available.
- Readiness information may be inspected.
- New workload admission is blocked.

Return:

- `readiness = UNKNOWN`
- `available = false`
- `reason_code = READINESS_UNKNOWN`

Do not silently upgrade an instance to TRUSTED_EXCLUSIVE.

## 3.3 Future operating modes

Reserve architectural flexibility for externally observable shared instances.

Do not implement that operating mode during LM-03A.

Do not introduce a shared scheduler or central reservation database.

---

# 4. Operating-mode configuration

Extend the existing instance configuration.

Required setting:

`operating_mode`

Allowed values:

- `TRUSTED_EXCLUSIVE`
- `SHARED_UNVERIFIED`

Default:

`SHARED_UNVERIFIED`

### Configuration requirements

1. Operating mode must be explicitly configured.
2. Unknown values must be rejected.
3. Missing values must default conservatively.
4. Existing LM-01 and LM-02 configuration must remain compatible.
5. Operating mode must be available through instance diagnostics.
6. Credentials must not be introduced.
7. No additional network endpoints may be created.

### TRUSTED_EXCLUSIVE acknowledgement

Document that selecting TRUSTED_EXCLUSIVE constitutes an administrator declaration that the instance is intended for exclusive gateway use.

The configuration must not claim that the gateway has verified this condition.

Do not require firewall changes, authentication changes or network isolation during LM-03A.

---

# 5. Instance readiness tool

Implement:

`instance_readiness(instance_id, model_id)`

Both identifiers are required.

## Response contract

Return:

- `instance_id`
- `model_id`
- `health`
- `readiness`
- `available`
- `operating_mode`
- `exclusivity_basis`
- `model_loaded`
- `active_tasks`
- `active_reservations`
- `max_concurrent_tasks`
- `loading_required`
- `loading_permitted`
- `reason_code`
- `observed_at`
- `valid_until`
- `evidence_source`
- `evidence_age_ms`

### Exclusivity basis

For TRUSTED_EXCLUSIVE, return:

`exclusivity_basis = ADMINISTRATOR_DECLARED`

For SHARED_UNVERIFIED, return:

`exclusivity_basis = UNVERIFIED`

Do not return VERIFIED unless a future implementation establishes actual technical verification.

## Health states

Preserve existing LM-01 health states:

- ONLINE
- OFFLINE
- DEGRADED
- AUTHENTICATION_FAILED
- INCOMPATIBLE
- UNKNOWN

## Readiness states

Use:

- READY
- BUSY
- LOADING
- BLOCKED
- OFFLINE
- UNKNOWN

---

# 6. Readiness evaluation

For TRUSTED_EXCLUSIVE, return READY only when:

1. Instance exists.
2. Instance is enabled.
3. Health is acceptable.
4. Requested model exists.
5. Gateway-managed capacity is available.
6. No conflicting gateway-managed workload exists.
7. No conflicting model-loading operation exists.
8. Required runtime information is available.
9. Readiness evidence is current.

Unknown external activity alone must not block admission in TRUSTED_EXCLUSIVE mode.

However, unknown internal reservation state, conflicting operations or uncertain model state must still block admission.

## Busy-instance behaviour

When gateway-managed capacity is exhausted:

- `readiness = BUSY`
- `available = false`
- `reason_code = INSTANCE_BUSY`

Do not admit another workload.

## SHARED_UNVERIFIED behaviour

Always reject workload admission while external activity remains unverified.

Do not treat the absence of gateway-managed tasks as proof of availability.

---

# 7. Readiness evidence and freshness

Return:

- Observation timestamp.
- Evidence source.
- Validity deadline.
- Evidence age.

Use UTC timestamps for reporting.

Use monotonic time internally for elapsed-time calculations.

A READY result is advisory.

It is not a reservation.

## Stale evidence

When readiness evidence becomes stale:

- `readiness = UNKNOWN`
- `available = false`
- `reason_code = READINESS_STALE`

Reservation acquisition must revalidate the relevant conditions.

Do not accept a previously cached READY result as permanent authorisation.

---

# 8. Capacity management

Maintain independent capacity state for each configured instance.

Track:

- Maximum concurrent tasks.
- Active reservations.
- Active gateway-managed workloads.
- Model-loading operations.
- Reserved capacity.
- Available capacity.

## Capacity rules

1. A granted reservation consumes capacity.
2. ACTIVE transition does not consume additional capacity.
3. Released reservations free capacity.
4. Expired, unstarted reservations may free capacity.
5. Uncertain ACTIVE workloads retain capacity.
6. Loading operations must not bypass capacity controls.

Default capacity:

`max_concurrent_tasks = 1`

Do not implement task queuing during LM-03A.

---

# 9. Atomic workload reservations

Implement:

- `reserve_instance`
- `renew_reservation`
- `release_reservation`

## Reservation request

Required inputs:

- Instance ID.
- Model ID.
- Task ID.
- Requested lease duration.

## Reservation response

Return:

- Reservation ID.
- Instance ID.
- Model ID.
- Task ID.
- Reservation state.
- Creation timestamp.
- Lease expiration timestamp.
- Admission evidence.
- Reason code.

Successful acquisition must also return a secure ownership credential.

## Atomic acquisition

Within an instance-specific protected critical section:

1. Revalidate operating mode.
2. Revalidate readiness evidence.
3. Check existing reservations.
4. Check active workloads.
5. Check loading conflicts.
6. Check capacity.
7. Create the reservation.
8. Commit the capacity claim.

Do not hold the lock across slow network operations.

Use current observations and verify their freshness before committing admission.

If evidence becomes invalid, reject or repeat the bounded check.

## Concurrency invariant

With capacity one:

**Two simultaneous reservation requests must not both succeed.**

The losing request must receive a structured rejection.

---

# 10. Reservation ownership

Generate a cryptographically secure, opaque ownership credential.

Bind it to the reservation.

Require it for:

- Renewal.
- Release.
- Future workload activation.

Do not use task ID alone as proof of ownership.

## Security requirements

- Credentials must be unpredictable.
- Credentials must not appear in logs.
- Credentials must not appear in inventory responses.
- Invalid credentials must be rejected.
- One reservation must not release another.
- Completed reservations must not be reactivated through replay.

The credential does not replace MCP client authentication.

Document that caller-level identity isolation is limited by the authentication capabilities of the configured MCP transport.

---

# 11. Reservation lifecycle

Use:

- RESERVED
- ACTIVE
- RELEASED
- EXPIRED
- REJECTED
- RECOVERY_REQUIRED

## RESERVED

Capacity is allocated, but execution has not begun.

## ACTIVE

Execution has begun under the reservation.

LM-03A must test this state transition using controlled fixtures.

Actual inference activation belongs to LM-04.

## RELEASED

The authorised owner has released the reservation.

## EXPIRED

An unstarted reservation has expired and has been safely reclaimed.

## REJECTED

Reservation acquisition was denied.

## RECOVERY_REQUIRED

The gateway cannot establish whether an associated workload remains active.

Capacity remains protected until the uncertainty is resolved.

---

# 12. Renewable leases

Implement:

`renew_reservation`

Required inputs:

- Reservation ID.
- Ownership credential.
- Requested extension.

## Requirements

1. Verify ownership.
2. Verify reservation state.
3. Enforce configured lease limits.
4. Update expiration atomically.
5. Return the new expiration.
6. Reject invalid or released reservations.

## Active-workload protection

**An ACTIVE workload must not lose its capacity reservation solely because its lease expires.**

If an ACTIVE workload exceeds its lease:

- Preserve its capacity claim.
- Require renewal or recovery.
- Do not admit another workload into that capacity slot.

## Expiration

An expired RESERVED lease may be reclaimed.

An ACTIVE or uncertain workload must not be reclaimed solely because its timestamp has expired.

---

# 13. Idempotency

Reservation operations must be deterministic.

## Repeated acquisition

Repeated acquisition for the same task must not allocate additional capacity.

Return the existing reservation when the request is compatible and ownership can be established.

Reject conflicting task-ID reuse.

## Repeated release

Repeated release must not free additional capacity or corrupt state.

## Repeated renewal

Duplicate renewal requests must not extend the lease repeatedly beyond the authorised operation.

Document the chosen idempotency mechanism.

---

# 14. Process and gateway limitations

The initial implementation may maintain reservation state in memory.

This provides concurrency guarantees only within one MCP gateway process.

## Required documentation

Explain:

- Single-process coordination.
- Process-restart limitations.
- Reservation recovery limitations.
- Multiple-gateway limitations.
- Administrator-declared exclusivity assumptions.

## Multiple gateway processes

TRUSTED_EXCLUSIVE does not automatically provide cross-process coordination.

If two independent MCP gateway processes connect to the same LM Studio instance, their in-memory reservations are not shared.

The initial deployment must therefore assume one authoritative gateway process per managed instance.

Document this operating requirement.

Do not claim network-wide reservation guarantees.

Do not introduce a central database or distributed lock service during LM-03A.

---

# 15. Model-loading eligibility

Implement:

`model_load_eligibility`

Required inputs:

- Instance ID.
- Model ID.
- Reservation ID.
- Reservation ownership credential.

This tool evaluates loading eligibility.

It must not load a model.

## Response

Return:

- Instance ID.
- Model ID.
- Reservation ID.
- Eligibility state.
- Model-loaded status.
- Loading-required status.
- Resource evidence.
- Conflicting workloads.
- Eviction requirement.
- Reason code.
- Evidence timestamp.

Eligibility states:

- ELIGIBLE
- BLOCKED
- UNKNOWN

## Preconditions

Verify:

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
11. No conflicting loading operation exists.
12. No gateway-managed workload would be disrupted.
13. Resource sufficiency is established.
14. No automatic eviction is required.

## Already-loaded model

If the selected model is already loaded:

- Report loading unnecessary.
- Do not reload it.
- Do not unload another model.

## Resource uncertainty

TRUSTED_EXCLUSIVE does not override model-loading resource safeguards.

If resource sufficiency cannot be established:

- Do not return ELIGIBLE.
- Return BLOCKED or UNKNOWN.
- Identify the missing evidence.

Do not treat model-file size as proof of runtime memory requirements.

## Eviction

If loading requires unloading another model:

- Return BLOCKED.
- Preserve the loaded model.
- Identify the conflict where known.

Automatic eviction remains prohibited.

---

# 16. Future execution workflow

The intended workflow is:

1. GitHub Copilot selects an instance and model.
2. GitHub Copilot requests readiness.
3. GitHub Copilot requests a reservation.
4. The gateway atomically validates admission.
5. A reservation is granted or rejected.
6. Loading eligibility is evaluated.
7. LM-03B performs authorised loading.
8. LM-04 executes inference.
9. The reservation becomes ACTIVE.
10. Execution completes or fails.
11. The gateway confirms execution has stopped.
12. Capacity is safely released.

LM-03A implements only the readiness, reservation and eligibility foundations.

---

# 17. Structured errors

Use structured error codes.

Required examples:

- INSTANCE_NOT_FOUND
- INSTANCE_DISABLED
- INSTANCE_OFFLINE
- INSTANCE_BUSY
- MODEL_NOT_FOUND
- MODEL_LOADING
- MODEL_LOAD_BLOCKED
- RESOURCE_UNAVAILABLE
- READINESS_UNKNOWN
- READINESS_STALE
- RESERVATION_CONFLICT
- RESERVATION_NOT_FOUND
- RESERVATION_EXPIRED
- RESERVATION_OWNER_MISMATCH
- RESERVATION_RECOVERY_REQUIRED
- UNSUPPORTED_OPERATION

Preserve existing LM-01 and LM-02 error conventions.

Each rejection must identify:

- Operation.
- Instance.
- Model, where applicable.
- Error code.
- Explanation.
- Whether retrying is appropriate.

Do not expose credentials.

---

# 18. Automated validation

Use deterministic offline tests.

Do not load models or execute inference.

## 18.1 Operating-mode tests

Test:

1. TRUSTED_EXCLUSIVE explicitly configured.
2. SHARED_UNVERIFIED default.
3. Unknown operating mode rejected.
4. Missing operating mode defaults conservatively.
5. TRUSTED_EXCLUSIVE allows admission when gateway conditions pass.
6. SHARED_UNVERIFIED blocks admission.
7. Administrator-declared exclusivity is reported accurately.
8. Exclusivity is not reported as technically verified.

## 18.2 Readiness tests

Test:

1. Healthy instance.
2. Offline instance.
3. Busy instance.
4. Disabled instance.
5. Installed but unloaded model.
6. Already-loaded model.
7. Loading operation in progress.
8. Stale readiness evidence.
9. Unknown internal workload state.
10. Gateway-managed capacity available.

## 18.3 Capacity tests

Test:

1. Capacity available.
2. Capacity exhausted.
3. Reservation consumes capacity.
4. ACTIVE transition does not double-count capacity.
5. Independent capacity across instances.
6. Conflicting loading operation.
7. Readiness changes before reservation.
8. Two simultaneous reservation requests.

## 18.4 Reservation tests

Test:

1. Successful reservation.
2. Reservation conflict.
3. Duplicate acquisition.
4. Conflicting task-ID reuse.
5. Valid release.
6. Duplicate release.
7. Invalid ownership credential.
8. Unknown reservation.
9. Expiration before execution.
10. Lease renewal.
11. Failed renewal.
12. Duplicate renewal.
13. ACTIVE workload exceeds lease.
14. ACTIVE workload remains protected.
15. Uncertain cancellation.
16. Process-restart limitation.
17. Reservation state consistency.

## 18.5 Loading eligibility tests

Test:

1. Eligible installed model.
2. Already-loaded model.
3. Loading disabled.
4. Unsupported loading API.
5. Missing model.
6. Invalid reservation.
7. Invalid reservation ownership.
8. Active workload conflict.
9. Insufficient resources.
10. Unknown resources.
11. Eviction required.
12. Stale eligibility evidence.

## 18.6 Regression tests

Run the complete LM-01 and LM-02 test suite.

Preserve existing functionality.

---

# 19. MCP protocol validation

Use the installed MCP SDK.

Validate:

1. MCP server startup.
2. MCP initialisation.
3. Tool discovery.
4. Tool invocation.
5. Structured responses.
6. Error responses.
7. stdout protocol integrity.

Required new tools:

- `instance_readiness`
- `reserve_instance`
- `renew_reservation`
- `release_reservation`
- `model_load_eligibility`

Preserve existing tools:

- `list_instances`
- `instance_health`
- `list_models`
- `model_info`

Do not claim MCP protocol PASS based solely on direct Python function calls.

---

# 20. Implementation milestones

Complete LM-03A through three internal milestones.

These are not separate approval gates.

## LM-03A.1: Readiness and operating modes

Implement:

- TRUSTED_EXCLUSIVE.
- SHARED_UNVERIFIED.
- Health/readiness distinction.
- Readiness evidence.
- Freshness.
- Busy-instance handling.

## LM-03A.2: Reservations and capacity

Implement:

- Capacity accounting.
- Atomic reservations.
- Secure ownership.
- Renewable leases.
- Expiration.
- Idempotency.
- Recovery states.

## LM-03A.3: Loading eligibility

Implement:

- Model-loading eligibility.
- Resource safeguards.
- Active-workload protection.
- Eviction prevention.
- Structured diagnostics.

Validate the complete gate before handback.

---

# 21. Restrictions

Do not:

- Load models.
- Unload models.
- Download models.
- Execute inference.
- Modify LM Studio settings.
- Introduce network scanning.
- Implement task queuing.
- Introduce a database.
- Implement internal resource providers.
- Modify unrelated repositories.
- Change Windows security settings.
- Implement LM-03B.
- Implement LM-04.
- Commit or push.

Do not automatically proceed to another gate.

Stop if safe implementation requires an architectural decision not established by this specification.

---

# 22. Required handback

## A. Verdict

PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL

## B. Files changed

List exact repository paths.

## C. Operating modes

Report:

- TRUSTED_EXCLUSIVE implementation.
- SHARED_UNVERIFIED implementation.
- Configuration defaults.
- Administrator-declared exclusivity handling.
- Limitations.

## D. Readiness

Report:

- Health/readiness distinction.
- Capacity evidence.
- Freshness.
- Busy-instance behaviour.
- Unknown-state handling.

## E. Reservations

Report:

- Atomicity mechanism.
- Ownership credentials.
- Lease duration and renewal.
- Expiration.
- ACTIVE workload protection.
- Idempotency.
- Process-restart limitations.
- Cross-process limitations.

## F. Loading eligibility

Report:

- Preconditions.
- Resource evidence.
- Active-workload protection.
- Eviction prevention.

## G. Validation

Report:

- Pytest results.
- Ruff results.
- Python compilation.
- MCP protocol tests.
- Concurrency tests.
- Tests not run.

## H. Security

Confirm:

- No credentials logged.
- No unauthorised model state changes.
- No network scanning.
- No repository access granted to local models.
- No unsupported exclusivity claims.

## I. Next action

Identify the smallest remaining action before LM-03B.

Do not begin live model loading.

---

# 23. Completion criteria

LM-03A is complete when:

1. TRUSTED_EXCLUSIVE is implemented.
2. SHARED_UNVERIFIED remains the default.
3. Administrator-declared exclusivity is clearly identified.
4. Health and readiness are distinct.
5. Busy instances reject admission.
6. Readiness freshness is enforced.
7. Capacity accounting is correct.
8. Reservations are atomic within their documented scope.
9. Ownership credentials are enforced.
10. Leases can be renewed.
11. ACTIVE workloads remain protected.
12. Expiration is safe.
13. Idempotency is implemented.
14. Recovery uncertainty is explicit.
15. Loading eligibility is implemented.
16. Automatic eviction remains prohibited.
17. Existing MCP tools remain functional.
18. Offline tests pass.
19. MCP protocol tests pass.
20. No live model loading or inference occurs.

### Expected outcome

**LM-03A READINESS: IMPLEMENTED**

**TRUSTED_EXCLUSIVE: IMPLEMENTED**

**SHARED_UNVERIFIED: IMPLEMENTED**

**CAPACITY MANAGEMENT: IMPLEMENTED**

**ATOMIC RESERVATIONS: IMPLEMENTED**

**SECURE OWNERSHIP: IMPLEMENTED**

**RENEWABLE LEASES: IMPLEMENTED**

**MODEL-LOADING ELIGIBILITY: IMPLEMENTED**

**AUTOMATIC EVICTION: PROHIBITED**

**LIVE MODEL LOADING: NOT RUN**

**INFERENCE: NOT RUN**

**LM-03B: REQUIRES EXPLICIT APPROVAL**

END OF LM-03A.