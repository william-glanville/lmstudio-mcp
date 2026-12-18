# LM-06 Revision 4: Operational Hardening and Offline Acceptance

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-06  
**Revision:** 4  
**Type:** Verification-first operational hardening, targeted corrections and offline acceptance  
**Repository:** `D:\GitHub\lmstudio-mcp`  
**Environment:** Windows / VS Code / GitHub Copilot Agent  
**MCP transport:** stdio  
**Prerequisites:** LM-03B and LM-04 accepted with documented limitations; LM-05 offline implementation accepted  
**Live inference:** NOT AUTHORISED  
**Live model loading/unloading:** NOT AUTHORISED  
**Live Skill invocation:** NOT AUTHORISED  
**Production deployment changes:** NOT AUTHORISED  
**Next gate:** LM-06.V or LM-07, subject to the acceptance decision and separate approval

---

# 0. Objective

Perform operational hardening and offline acceptance of the existing LM Studio MCP gateway.

Establish predictable behaviour under normal operation, contention, failure, recovery and simulated multi-instance execution.

Verify:

1. Instance registry and configuration.
2. Health and readiness.
3. Reservation admission and ownership.
4. Capacity accounting.
5. Concurrent requests.
6. Managed model loading.
7. Managed idle-model eviction.
8. Protected workload preservation.
9. Task execution.
10. Task identity and idempotency.
11. Definitive failure handling.
12. Uncertain-operation recovery.
13. Instance-level failure isolation.
14. Multi-instance coordination.
15. Logging and observability.
16. Security boundaries.
17. Offline network isolation.
18. Environment reproducibility.
19. Isolated gateway startup and shutdown.
20. Operational documentation and troubleshooting.

Preserve the accepted LM-03B, LM-04 and LM-05 architectural decisions.

Do not introduce additional infrastructure merely to satisfy operational testing.

## Central operating principle

**Fail the operation when necessary. Isolate the instance when necessary. Never fail the entire gateway merely because one model or endpoint failed.**

Safety restrictions remain mandatory.

Non-blocking operation does not authorise unsafe continuation.

---

# 1. Prerequisites and Gate Sequencing

## 1.1 Required accepted gates

Before LM-06 implementation:

- LM-03B lifecycle implementation and verification must be accepted.
- LM-04 task execution and live verification must be accepted.
- LM-05 offline Skill implementation must be accepted.

Verify the actual acceptance evidence.

**If LM-05 offline implementation has not been accepted, do not begin LM-06 implementation.**

Return BLOCKED and identify the missing prerequisite.

## 1.2 Missing historical documentation

If LM-05 is accepted but its handback file is unavailable:

1. Use available acceptance evidence.
2. Record the missing documentation.
3. Continue with current source and test inspection.
4. Do not invent historical results.

Missing documentation is not equivalent to an unaccepted prerequisite.

## 1.3 LM-05.V boundary

LM-05.V actual GitHub Copilot Skill invocation is not a prerequisite unless a separately approved dependency explicitly requires it.

If LM-05.V has not been executed:

- Record actual Skill invocation as NOT VERIFIED.
- Continue LM-06 offline validation.
- Do not execute LM-05.V.
- Do not claim live Skill triggering has been verified.

## 1.4 No automatic progression

LM-06 does not authorise:

- LM-05.V.
- LM-06.V.
- LM-07.
- Production deployment.

Each requires separate approval.

---

# 2. Mandatory Preflight

Before making changes:

1. Read `AGENTS.md`.
2. Read `README.md`.
3. Read `docs/architecture.md`.
4. Read `docs/validation-matrix.md`.
5. Read `prompts/06-operational-validation.md`.
6. Read accepted LM-03B lifecycle handbacks.
7. Read the LM-04 acceptance record.
8. Read the LM-04.F2.V1 offline-isolation handback.
9. Read the LM-04.V.D1 MCP interface-contract diagnostic.
10. Read the LM-04.V Revision 2 live-verification handback.
11. Read the LM-05 implementation handback.
12. Record Git status.
13. Identify existing modified and untracked files.
14. Inspect installed Python and dependency versions.
15. Inspect the current MCP SDK.
16. Inspect relevant LM Studio API contracts.
17. Inspect current source modules.
18. Inspect existing tests.
19. Inspect operational documentation.
20. Identify accepted architectural limitations.

Inspect:

- `src/lmstudio_mcp/server.py`
- `src/lmstudio_mcp/registry.py`
- `src/lmstudio_mcp/health.py`
- `src/lmstudio_mcp/inventory.py`
- `src/lmstudio_mcp/lifecycle.py`
- `src/lmstudio_mcp/loading.py`
- `src/lmstudio_mcp/reservations.py`
- `src/lmstudio_mcp/tasks.py`
- `src/lmstudio_mcp/inference.py`
- `src/lmstudio_mcp/auth.py`

Inspect relevant tests:

- `tests/test_instance_registry.py`
- `tests/test_readiness_reservations.py`
- `tests/test_model_inventory.py`
- `tests/test_model_loading.py`
- `tests/test_model_lifecycle.py`
- `tests/test_task_execution.py`
- `tests/test_mcp_protocol.py`
- `tests/test_offline_isolation.py`

Inspect isolation infrastructure:

- `tests/conftest.py`
- `tests/offline_network_guard.py`
- `tests/offline_mcp_server.py`

Inspect LM-05 Skill files and validation tests where available.

## Worktree protection

Preserve unrelated modified and untracked files.

Do not automatically revert existing work.

Do not commit or push.

---

# 3. Baseline Assessment

Before implementing corrections, establish the current operational baseline.

Classify each requirement as:

- IMPLEMENTED
- VERIFIED
- INCOMPLETE
- MISSING
- BLOCKED
- ACCEPTED_LIMITATION

For each requirement, identify:

1. Existing implementation.
2. Source file and function.
3. Existing test coverage.
4. Observed behaviour.
5. Missing evidence.
6. Operational risk.
7. Whether correction is necessary.

Do not assume functionality is absent merely because documentation is incomplete.

## Preserve accepted functionality

Preserve:

- LM-03B model lifecycle.
- LM-04 synchronous task execution.
- Task-level lifecycle restrictions.
- Reservation ownership.
- Capacity-one admission.
- MCP tool contracts.
- Offline network isolation.
- Structured output validation.
- LM-05 Skill delegation boundaries.

Do not weaken working safeguards to obtain passing tests.

---

# 4. Authoritative Responsibility Boundaries

## GitHub Copilot

Responsible for:

- Task selection.
- Model selection.
- Instance selection.
- Delegation suitability.
- Task preparation.
- Result review.
- Independent validation.
- Deciding whether another model or instance should be attempted after definitive failure.

## MCP gateway

Responsible for:

- Instance registry.
- Health and readiness.
- Reservations.
- Capacity accounting.
- Model residency.
- Loading and unloading.
- Workload protection.
- Lifecycle coordination.
- Inference execution.
- Task state.
- Structured-output validation.
- Runtime reconciliation.
- Failure diagnostics.

## LM Studio

Responsible for:

- Hosting installed models.
- Performing inference.
- Reporting runtime state and failures.

## Operator

Responsible for:

- Model provisioning.
- Instance configuration.
- Runtime maintenance.
- Authorised administrative intervention.

The gateway must not silently substitute models or instances.

---

# 5. Approved Operating Model

## 5.1 Operating mode

The initial deployment uses:

`TRUSTED_EXCLUSIVE`

This is an administrator-declared exclusivity assumption.

The gateway cannot technically guarantee that external applications are absent.

Do not introduce external workload detection as a prerequisite.

## 5.2 Capacity

Preserve configured capacity limits.

The initial default is:

`max_concurrent_tasks: 1`

When occupied:

- Return BUSY.
- Preserve existing reservations.
- Do not silently queue work.
- Do not promise later execution.
- Do not automatically reroute.

A durable task queue remains outside scope.

## 5.3 Lifecycle policy

Preserve:

- `MANAGED_IDLE_EVICTION`
- `RETAIN_LOADED`
- Explicit automatic-loading configuration.
- Explicit automatic-unloading configuration.
- Active workload protection.
- Reservation protection.
- Uncertain-operation protection.

Do not restore the obsolete unconditional prohibition on automatic eviction.

---

# 6. Instance Registry and Configuration

Verify:

1. Multiple instance definitions load correctly.
2. Instance identifiers are unique.
3. Invalid configuration is rejected.
4. Disabled instances reject new admission.
5. Authentication settings are interpreted correctly.
6. Connection timeouts are bounded.
7. Inference timeouts are bounded.
8. Capacity limits are valid.
9. Lifecycle policies are valid.
10. Operating modes are valid.

## 6.1 Effective configuration

Inspect the actual registry-loading mechanism.

Determine precedence between:

- `config/instances.yaml`
- `config/instances.example.yaml`
- Any other documented supported source.

Do not assume the example file is always effective.

Do not modify production configuration during LM-06.

## 6.2 Configuration validation versus runtime availability

Preserve the existing registry contract.

| Condition | Required behaviour |
|---|---|
| Malformed configuration document | Existing fail-closed validation |
| Duplicate instance ID | Reject according to registry contract |
| Invalid security configuration | Reject according to existing policy |
| Valid instance currently OFFLINE | Other healthy instances remain usable |
| Instance authentication failure | Isolate where the existing contract permits |

Do not weaken configuration validation to achieve partial availability.

An unavailable runtime instance is not equivalent to malformed gateway configuration.

---

# 7. Health, Readiness and Eligibility

Preserve separate assessments for:

1. Instance health.
2. Admission readiness.
3. Model-loading eligibility.
4. Task execution state.
5. Lifecycle recovery state.

Verify:

- ONLINE does not automatically mean AVAILABLE.
- A healthy instance may be BUSY.
- An installed model may not be loaded.
- A loaded model may be protected.
- An unloaded instance may remain healthy.
- A definitive loading failure does not automatically mark the instance OFFLINE.
- An uncertain operation may block affected-instance admission.
- Other healthy instances remain usable.

Use existing public states and reason codes.

Do not introduce incompatible new state values.

---

# 8. Reservation Concurrency and Ownership

Verify the existing reservation manager using deterministic mocked tests.

## R01: Capacity-one contention

Two simultaneous requests target capacity one.

Expected:

- One request may acquire capacity.
- The other receives BUSY or an equivalent rejection.
- No oversubscription.

## R02: Ownership enforcement

Verify:

- Valid credentials succeed.
- Invalid credentials fail.
- Another task cannot release the reservation.
- Credentials are not logged.

## R03: RESERVED to ACTIVE

Verify:

- Transition succeeds under valid ownership.
- ACTIVE does not consume an additional capacity slot.
- Accounting remains consistent.

## R04: Lease renewal

Verify:

- Valid renewal.
- Invalid ownership rejection.
- Bounded extension.
- No unauthorised renewal.

## R05: Lease expiry and ACTIVE protection

Execute the following deterministic scenario:

1. Acquire a reservation.
2. Transition it to ACTIVE.
3. Begin mocked inference.
4. Advance the test clock beyond lease expiry.
5. Confirm capacity remains protected.
6. Complete inference definitively.
7. Apply the existing authorised cleanup contract.
8. Confirm capacity becomes available.

**Lease expiry does not itself terminate ACTIVE inference or establish that runtime execution stopped.**

Acceptance requires:

- No premature capacity release.
- No indefinite capacity retention after definitive resolution and authorised cleanup.

## R06: Duplicate release

Verify:

- Existing idempotency or rejection contract.
- No negative capacity.
- No unrelated reservation release.

## R07: Concurrent reservation operations

Verify:

- Atomic claims.
- No ownership bypass.
- No inconsistent accounting.

## R08: Gateway-owned versus caller-owned reservations

Verify:

- Gateway-owned cleanup after definitive completion.
- Caller-owned reservation preservation.
- No unnecessary duplicate reservation.

---

# 9. Model Lifecycle Concurrency

Verify the accepted LM-03B lifecycle manager.

## L01: Already-loaded selected model

Expected:

- Reuse exact model.
- No unnecessary load.

## L02: Installed model requires loading

Expected:

- Loading follows configured policy.
- Exact model loaded.
- Readiness confirmed.

## L03: Managed idle eviction

Under:

- TRUSTED_EXCLUSIVE.
- MANAGED_IDLE_EVICTION.
- Automatic unloading enabled.

Expected:

- Eligible idle model may be unloaded.
- Selected model loaded.
- Operations recorded independently.
- Inventory reconciled.

## L04: Active-model protection

Expected:

- No unload.
- No conflicting lifecycle operation.

## L05: Reserved-model protection

Expected:

- No unload.
- Ownership preserved.

## L06: Uncertain-workload protection

Expected:

- No unsafe eviction.
- Recovery protection retained.

## L07: RETAIN_LOADED

Expected:

- Automatic idle eviction prohibited.

## L08: Concurrent switching

Expected:

- No duplicate lifecycle requests.
- No conflicting operations.
- No oversubscription.

## L09: Successful unload followed by failed load

Expected:

- Unload remains recorded as successful.
- Load failure reported independently.
- No automatic restoration.
- No automatic substitution.
- Safe reservation handling.

## L10: Runtime-managed eviction

Expected:

- Gateway-directed unloading distinguished from observed runtime disappearance.
- No fabricated attribution.
- Observable protected-model disappearance detected.

## L11: Resource telemetry

Expected:

- Unknown RAM/VRAM alone does not block operator-provisioned installed models when policy permits loading.
- Explicit insufficiency remains blocking.

## L12: Task-level lifecycle restriction

With:

`allow_model_lifecycle_changes=false`

Expected:

- No task-initiated loading.
- No task-initiated unloading.
- Exact selected model already loaded.
- ACTIVE protection established before inference.
- Fresh residency check after ACTIVE protection.
- No gateway-directed eviction of the protected model.

---

# 10. Task Execution and Idempotency

Verify the accepted LM-04 synchronous task manager.

## T01: Successful bounded task

Verify:

- Explicit instance and model.
- Valid reservation.
- Correct inference request.
- Terminal result.
- Safe cleanup.

## T02: Duplicate task while executing

Expected:

- No duplicate inference.
- Existing state returned or appropriate conflict reported.

## T03: Duplicate completed task

Expected:

- No re-execution.
- Existing recorded result returned according to contract.

## T04: Same task ID, different request

Expected:

- Conflict.
- No execution.

## T05: Invalid input

Expected:

- Rejected before inference.
- No unnecessary reservation.

## T06: Invalid structured output

Expected:

- Explicit validation failure.
- No silent repair.
- No automatic regeneration.

## T07: Truncated reasoning output

Expected:

- `finish_reason: length` classified as truncation.
- Empty final content not accepted as valid output.
- Reasoning content not substituted for final content.

## T08: Unsupported cancellation

Expected:

- Truthful unsupported result.
- No claim inference stopped.
- No premature release.

## T09: Task timeout

Expected:

- Definitive versus uncertain outcome distinguished.
- No automatic retry.
- Protection retained where necessary.

## T10: Task-level lifecycle flag

Verify:

- Omitted defaults to true.
- Explicit true preserves normal behaviour.
- Explicit false prohibits task-initiated lifecycle mutations.
- Invalid Boolean types rejected.
- Flag included in task identity.

## T11: Input and output limits

Verify:

- Prompt size.
- Output-token limit.
- Response-size limit.
- Overall task deadline.
- No silent truncation reported as success.

## T12: Process-local task history

Verify:

- Task state truthful within process.
- No claim of restart persistence.
- No fabricated background execution.

---

# 11. Failure Handling and Recovery

Distinguish:

1. Definitive operation failure.
2. Uncertain operation.
3. Instance unavailability.
4. Gateway-wide failure.

## 11.1 Definitive failure

A definitive load or inference failure must:

1. Be recorded.
2. Be reported with an actionable reason.
3. Preserve independently successful operations.
4. Permit authorised cleanup.
5. Avoid unnecessary instance-wide blocking.
6. Leave unrelated instances available.

Do not automatically retry or substitute another model.

## 11.2 Uncertain operation

Examples:

- Timeout after request submission.
- Connection loss.
- Inconsistent inventory.
- Unresolved loading.
- Unresolved unloading.
- Uncertain inference execution.

Expected:

1. Preserve affected operation state.
2. Preserve relevant reservation protection.
3. Prevent conflicting work on the affected instance.
4. Attempt bounded reconciliation where supported.
5. Stop automatic reconciliation attempts when the bound is reached.
6. Return RECOVERY_REQUIRED where appropriate.
7. Continue serving unrelated instances.

Do not clear uncertainty solely because time elapsed.

Do not infer model idleness from inventory absence.

## 11.3 Recovery completion

When authoritative evidence establishes a terminal outcome:

- Record final status.
- Reconcile inventory.
- Remove only relevant unresolved protection.
- Restore normal reservation handling.
- Recalculate readiness.
- Preserve available operation diagnostics.

Do not force-release uncertain reservations.

---

# 12. Multi-Instance Offline Validation

Use at least two deterministic mocked instances:

- `test-primary`
- `test-secondary`

Do not add them to effective production configuration.

## M01: Independent health

One instance ONLINE, one OFFLINE.

Expected: healthy instance remains usable.

## M02: Independent capacity

One BUSY, one READY.

Expected: independent accounting.

## M03: Independent reservations

One instance's reservations do not consume another's capacity.

## M04: Instance-local loading failure

Expected: unrelated instance remains operational.

## M05: Instance-local RECOVERY_REQUIRED

Expected: conflicting admission blocked only on affected instance.

## M06: Concurrent mocked inference

Expected:

- Correct model/instance association.
- No cross-instance reservation corruption.
- No silent rerouting.

## M07: Mixed operations

One instance performs mocked loading.

Another performs mocked inference.

Expected: independent coordination.

## M08: Disabled instance

Expected: admission rejected without disabling healthy instances.

## M09: Authentication failure

Expected: instance-local runtime rejection where the contract permits.

Distinguish:

- Missing instance credential.
- Invalid instance credential.
- Unsupported authentication configuration.
- Invalid gateway-wide configuration.

Do not convert a valid fail-closed configuration error into an instance-local warning.

## M10: Model unavailable

Expected:

- Structured failure.
- No substitution.
- Other instances remain independently discoverable.

## M11: Combined simultaneous failures

Simulate:

- `test-primary`: inference times out and remains uncertain.
- `test-secondary`: model loading fails definitively.

Verify:

1. Primary retains appropriate recovery protection.
2. Secondary reports definitive failure.
3. Secondary permits safe authorised cleanup.
4. Neither failure disables the gateway.
5. No reservation state crosses instance boundaries.
6. Subsequent authorised work remains possible on a healthy instance.

Do not introduce automatic failover.

## Evidence boundary

Classify these tests as MOCK.

**Mocked multi-instance concurrency does not establish physical multi-instance live readiness.**

Record:

- Physical multi-instance connectivity: NOT VERIFIED unless supported by actual prior live evidence.
- Cross-process reservation coordination: NOT IMPLEMENTED.

---

# 13. Process Restart and State-Loss Behaviour

The accepted architecture uses process-local state.

## 13.1 Observable after restart

The gateway may establish:

- Configured instances.
- Current health.
- Current model inventory.
- New reservations.
- Current readiness based on observable runtime state.

## 13.2 Not reliably recoverable

The gateway cannot automatically reconstruct:

- Previous task history.
- Previous reservation ownership.
- Whether interrupted inference remains active.
- Historical lifecycle-operation attribution.
- All pre-restart recovery conditions.

**A newly started gateway cannot assume ownership of, cancel or safely release an operation initiated by a previous process.**

Fresh inventory and health establish current observable runtime state only.

They do not establish whether interrupted inference has stopped.

## 13.3 Required validation

Use isolated MCP subprocesses and mocked runtime dependencies.

Verify:

1. Startup.
2. MCP initialisation.
3. Tool discovery.
4. Process-local state creation.
5. Isolated process termination.
6. Loss of process-local task and reservation history.
7. Fresh runtime inventory inspection.
8. Truthful reporting of unavailable historical state.
9. No automatic replay of uncertain operations.
10. No stdout protocol contamination.

**Restart simulation must demonstrate truthful loss-of-state reporting, not automatic recovery.**

Do not introduce persistence.

Do not restart a production gateway or LM Studio.

---

# 14. Logging and Observability

Review existing logging before adding instrumentation.

Use existing Python logging and MCP-compatible stderr diagnostics.

## Permitted metadata

Where already available or narrowly necessary:

- Timestamp.
- Instance ID.
- Model ID.
- Task ID.
- Operation type.
- Operation status.
- State transition.
- Duration.
- Failure category.
- Recovery requirement.
- Reservation state without credentials.

## Prohibited default logging

Do not log:

- Prompts.
- Full model responses.
- Reasoning content.
- Reservation ownership credentials.
- Authentication tokens.
- Private keys.
- Sensitive environment variables.
- Secret-bearing connection strings.

## Required checks

1. MCP stdout remains protocol-only.
2. Operational diagnostics use appropriate logging channels.
3. Sensitive values are redacted.
4. Exceptions do not expose credentials.
5. Timeouts produce useful diagnostics.
6. Instance-local failures identify the affected instance.
7. Gateway-wide failures are not fabricated from local failures.
8. Logging remains bounded.
9. Existing log levels remain compatible.
10. No persistent logging infrastructure is introduced.

## Exception sanitisation tests

Use synthetic secret-bearing failures containing:

- A fake bearer token.
- A fake reservation ownership credential.
- A secret-bearing connection string.
- A prompt fragment.

Verify these values do not appear in:

1. stderr diagnostics.
2. Exception responses.
3. MCP tool results.
4. Task failure metadata.

Do not use real credentials.

Preserve useful non-sensitive diagnostics.

## Implementation boundary

Add only narrowly necessary metadata or redaction corrections.

Do not introduce:

- A telemetry database.
- A monitoring service.
- Persistent event storage.
- Operator notifications.
- A web dashboard.

---

# 15. Security Validation

Verify:

1. Explicit instance and model selection.
2. Reservation credential protection.
3. Invalid ownership rejection.
4. Disabled-instance admission rejection.
5. Authentication configuration enforcement.
6. No arbitrary shell tools exposed to delegated models.
7. No unrestricted filesystem access.
8. No repository-write tools.
9. No database execution tools.
10. No network-scanning tools.
11. No unrestricted internal-resource access.
12. No automatic model downloads.
13. No silent model or instance substitution.
14. No prompt or response logging by default.
15. Invalid MCP argument rejection.
16. Truthful cancellation reporting.

## Data handling

Preserve LM-05 guidance:

- Establish delegation authorisation.
- Do not delegate restricted material without permission.
- Do not infer authorisation from local execution alone.
- Independently review model-generated claims.

Do not implement a new data-classification engine.

## Skill evidence boundary

If LM-05.V has not been executed:

- Skill structure may be classified STATIC.
- Skill-to-MCP compatibility may be classified MOCK.
- Actual GitHub Copilot Skill invocation remains NOT VERIFIED.

Do not execute the Skill live during LM-06.

---

# 16. Offline Network Isolation

**Mandatory before executing any operational tests.**

Reuse:

- `tests/conftest.py`
- `tests/offline_network_guard.py`
- `tests/offline_mcp_server.py`
- `tests/test_offline_isolation.py`

Verify:

1. Fail-closed guard is active in the parent pytest process.
2. The MCP stdio subprocess installs its guard before importing production gateway modules.
3. Unmocked asynchronous HTTPX requests are blocked.
4. Unmocked synchronous HTTPX requests are blocked.
5. Direct socket connections are blocked.
6. DNS lookups are blocked where required.
7. Mocked HTTP requests remain functional.
8. MCP subprocesses use isolated registries.
9. No production-configured gateway is started.
10. No real LM Studio inference occurs.
11. No live loading or unloading occurs.
12. No downloads occur.

## Isolation verification sequence

Before the full test suite:

1. Verify guard installation.
2. Verify local rejection of an unmocked request.
3. Verify mocked HTTP transport.
4. Verify isolated MCP startup.
5. Verify empty or explicitly injected test registry.
6. Verify no unexpected outbound network attempts.

**Do not claim complete operating-system-level network isolation.**

The requirement is verified isolation of the supported Python test execution paths.

If isolation cannot be established, stop before potentially unsafe tests.

Do not weaken the guard to obtain passing tests.

---

# 17. Operational Deployment Documentation

Produce or update practical Windows operating instructions.

## Environment setup

Document:

- Python 3.12 compatibility baseline.
- Actual tested interpreter version.
- Virtual environment creation.
- Dependency installation.
- Dependency restoration.
- Version verification.

## Gateway startup

Document:

- MCP stdio command.
- Working directory.
- Interpreter path.
- Configuration resolution.
- Required environment variables.
- Startup diagnostics.

## Instance configuration

Document:

- Instance ID.
- Endpoint URL.
- Authentication settings.
- Operating mode.
- Lifecycle policy.
- Automatic loading/unloading.
- Capacity limits.
- Timeouts.

## GitHub Copilot integration

Document:

- MCP connection configuration.
- Tool discovery.
- Skill discovery.
- Task submission.
- Task status.
- Known limitations.

## Troubleshooting

Cover:

- Instance OFFLINE.
- Instance BUSY.
- Model not installed.
- Model loading failure.
- Protected-model eviction rejection.
- Inference timeout.
- RECOVERY_REQUIRED.
- Invalid structured output.
- MCP disconnection.
- Missing Skill discovery.
- Unsupported cancellation.

## Recovery and rollback

Document:

- Safe inspection.
- Reservation diagnostics.
- Inventory reconciliation.
- Restart limitations.
- Operator intervention boundaries.
- Configuration backup.
- Reverting authorised configuration changes.
- Verifying effective configuration after rollback.

## Documentation accuracy

Distinguish:

### IMPLEMENTED PROCEDURE

Supported by existing gateway functionality.

### MANUAL OPERATOR PROCEDURE

Requires an authorised operator action outside the gateway.

### FUTURE CAPABILITY

Not currently implemented.

Do not document nonexistent controls as operational instructions.

In particular, do not imply support for:

- Force-releasing uncertain reservations.
- Recovering historical task ownership after restart.
- Automatically restarting interrupted inference.
- Administrative endpoint withdrawal through a nonexistent UI.

## Executable documentation validation

For every documented command:

1. Verify the path against the actual repository layout.
2. Verify the command syntax.
3. Verify referenced configuration keys exist.
4. Verify the required interpreter or executable.
5. Verify expected output or result.
6. Execute safe offline commands where authorised.
7. Mark live-operation commands NOT RUN.
8. Identify the approval required for live commands.

Do not present placeholder paths or unsupported configuration keys as working instructions.

Do not execute production deployment or rollback during LM-06.

---

# 18. Dependency and Compatibility Validation

Inspect:

- `pyproject.toml`
- `requirements.lock`
- Installed packages.
- Python interpreter.
- MCP SDK.
- HTTPX.
- Pydantic.
- pytest.
- Respx.
- JSON Schema validator.
- Ruff.

Record actual installed versions.

## Python compatibility

Python 3.12 remains the initial compatibility baseline.

Previous LM-04 validation used Python 3.15.2.

Do not claim Python 3.12 compatibility without actual testing.

Do not install another interpreter during LM-06.

## Offline dependency validation

Verify using existing local evidence:

1. Installed package versions.
2. Lockfile consistency.
3. Importability.
4. Available local dependency artifacts.
5. Supported interpreter metadata.

Do not download or upgrade packages.

Do not run network-dependent dependency restoration.

Document restoration instructions separately.

## Compatibility classifications

Use:

- VERIFIED
- NOT VERIFIED
- INCOMPATIBLE
- ACCEPTED LIMITATION

Do not infer compatibility from version numbers alone.

---

# 19. Corrective Implementation Control

LM-06 is verification-first.

**Production-code changes require a demonstrated defect.**

## Permitted correction areas

- Reservation concurrency.
- Lifecycle coordination.
- Task idempotency.
- Failure classification.
- Recovery-state handling.
- Instance-level isolation.
- Logging redaction.
- MCP protocol compatibility.
- Offline-test isolation.
- Directly affected documentation.

## Mandatory correction sequence

Before changing production code:

1. Identify the failed requirement.
2. Demonstrate the defect through source evidence or a failing isolated test.
3. Identify the exact affected file and function.
4. Determine the smallest correction.
5. Confirm that existing public contracts can be preserved.
6. Confirm the correction does not require a new architectural decision.
7. Implement only the demonstrated correction.
8. Add a targeted regression test.
9. Run targeted validation.
10. Run the complete regression suite.
11. Record the correction and evidence.

Do not make speculative changes.

Do not redesign unrelated components.

## Stop conditions

If a correction requires:

- A public MCP contract change.
- New persistence.
- Distributed coordination.
- A new scheduling model.
- Automatic failover.
- New administrative authority.
- A broader architecture decision.

Stop that correction and report it for separate approval.

Continue unrelated safe verification where possible.

---

# 20. Authoritative Acceptance Matrix

Maintain **one authoritative requirement-to-evidence matrix**.

Do not duplicate detailed evidence across multiple handback sections.

The matrix must cover:

- R01–R08: Reservation scenarios.
- L01–L12: Lifecycle scenarios.
- T01–T12: Task scenarios.
- M01–M11: Multi-instance scenarios.
- Configuration.
- Health and readiness.
- Failure recovery.
- Logging and exception sanitisation.
- Security.
- Offline isolation.
- Deployment documentation.
- Dependency compatibility.
- LM-05 integration boundaries.

**Total explicitly identified operational scenarios: 43.**

## Required fields

For each requirement:

1. Requirement ID.
2. Description.
3. Source file and function.
4. Test function or inspection.
5. Evidence category.
6. Actual result.
7. Status.
8. Limitation.
9. Corrective action, if needed.

## Evidence categories

Use:

- STATIC
- MOCK
- LIVE_CONNECTION
- LIVE_INFERENCE
- SKILL
- SECURITY

## Evidence status

Use:

- PASS
- FAIL
- NOT VERIFIED
- NOT RUN
- ACCEPTED LIMITATION

## Mandatory safety coverage rule

**Every mandatory safety scenario must have executed evidence supporting PASS.**

The R01–R08, L01–L12, T01–T12 and M01–M11 scenarios are mandatory offline coverage requirements.

For scenarios involving unsupported or deferred functionality, verify truthful rejection or limitation reporting rather than implementing the capability.

NOT VERIFIED is acceptable only for explicitly identified non-blocking limitations.

An unverified mandatory safety requirement prevents PASS or PASS_WITH_LIMITATIONS.

Missing test coverage must not be converted into an accepted limitation without justification and approval.

## Evidence rules

- Mocked tests must not be classified as live evidence.
- Previously accepted live results may be referenced as historical evidence.
- Historical live evidence must be labelled as previously reported, not newly executed.
- Static Skill review does not establish actual GitHub Copilot invocation.
- Do not fabricate missing tests or evidence.
- Do not classify a requirement as PASS solely because the full pytest suite passes.

---

# 21. Validation Sequence

Execute in the following order.

## Stage A: Static preflight

1. Verify prerequisites.
2. Record repository status.
3. Inspect source.
4. Inspect configuration.
5. Inspect dependencies.
6. Inventory existing tests.
7. Review accepted limitations.

## Stage B: Isolation preflight

1. Confirm offline network guard.
2. Confirm isolated MCP subprocess.
3. Confirm mocked HTTP transport.
4. Confirm no live endpoint access.

If isolation fails, stop before unsafe tests.

## Stage C: Operational scenarios

Run:

- R01–R08.
- L01–L12.
- T01–T12.
- M01–M11.

Use existing tests where sufficient.

Add targeted tests only for missing mandatory coverage.

## Stage D: Security and observability

Run:

- Credential-redaction checks.
- Synthetic exception-sanitisation tests.
- Logging checks.
- MCP argument-validation checks.
- Tool-exposure checks.
- Failure-isolation tests.

## Stage E: Regression

Run:

1. Targeted LM-06 tests.
2. Existing LM-05 Skill tests.
3. Existing LM-04 tests.
4. Existing LM-03B tests.
5. MCP protocol tests.
6. Complete pytest suite.
7. Ruff.
8. Python compilation.
9. `git diff --check`.

## Stage F: Documentation and evidence

1. Validate operational commands.
2. Update operational documentation.
3. Complete the authoritative acceptance matrix.
4. Record limitations.
5. Produce the handback.
6. Stop.

Do not execute LM-06.V.

---

# 22. Permitted Changes

LM-06 authorises:

- Source inspection.
- Deterministic offline testing.
- Targeted regression tests.
- Demonstrated narrow production corrections.
- Logging and redaction corrections.
- Offline-isolation corrections.
- Operational documentation.
- Acceptance evidence.

Preserve existing validated functionality.

Do not modify unrelated files.

---

# 23. Prohibited Changes

Do not:

- Execute live inference.
- Load or unload live models.
- Download or install models.
- Restart production LM Studio.
- Restart a production gateway.
- Modify effective production configuration.
- Implement gateway-side automatic model selection.
- Implement automatic instance failover.
- Implement persistent task queues.
- Introduce a database.
- Implement distributed locking.
- Implement durable asynchronous execution.
- Implement operator notifications.
- Implement the administration web interface.
- Implement administrative endpoint withdrawal.
- Implement internal-resource access.
- Grant local models shell or filesystem-write capabilities.
- Modify unrelated repositories.
- Modify unrelated Skills.
- Publish or install the Skill globally.
- Commit or push.
- Begin LM-06.V.
- Begin LM-07.

Do not automatically proceed to another gate.

---

# 24. Required Handback

## A. Verdict

PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL

## B. Baseline assessment

Summarise:

- Existing implementation.
- Existing tests.
- Accepted limitations.
- Missing requirements.
- Demonstrated defects.

## C. Corrective changes

List exact files and functions changed.

Distinguish:

- New tests.
- Production corrections.
- Documentation changes.
- Preserved unrelated files.

## D. Operational verification

Summarise:

- Reservation concurrency.
- Lifecycle protection.
- Task execution.
- Multi-instance isolation.
- Failure recovery.

Reference the authoritative acceptance matrix.

Do not duplicate all 43 scenario records.

## E. Observability

Report:

- Logging channels.
- Redaction.
- Exception sanitisation.
- Diagnostic completeness.

## F. Security

Report:

- Ownership enforcement.
- Authentication.
- Tool restrictions.
- Data-handling boundaries.
- Offline network isolation.

## G. Compatibility

Report:

- Actual interpreter.
- Dependency versions.
- Verified compatibility.
- Untested compatibility.

## H. Operational documentation

List updated files and procedures.

Distinguish implemented procedures from future capabilities.

Report which commands were executed offline and which remain NOT RUN.

## I. Acceptance matrix

Provide the location of the single authoritative matrix.

Summarise failed or unverified requirements.

## J. Validation

Report:

- Exact commands.
- Exit codes.
- Test counts.
- Failed tests.
- Tests not run.
- Offline isolation evidence.

## K. Remaining limitations

Identify:

- Process-local reservations.
- Process-local task history.
- Administrator-declared exclusivity.
- Unsupported durable asynchronous execution.
- Unsupported cancellation.
- Untested physical multi-instance concurrency.
- Untested Python 3.12 compatibility.
- Pending LM-05.V invocation, if applicable.
- Any unresolved operational defects.

## L. LM-06.V decision

Explicitly determine whether live operational verification is required.

Use the decision rules in Section 26.

## M. Next action

State exactly one:

- READY_FOR_LM-06.V
- READY_FOR_LM-07_WITH_LIMITATIONS
- CORRECTION_REQUIRED
- ADDITIONAL_EVIDENCE_REQUIRED

Do not execute another gate.

---

# 25. Acceptance Criteria

LM-06 Revision 4 passes offline when:

1. Required prerequisites are accepted.
2. Existing operational implementation has been inspected.
3. Accepted LM-03B and LM-04 behaviour is preserved.
4. LM-05 integration boundaries remain intact.
5. LM-05.V status is accurately recorded.
6. Instance registry validation remains fail-closed.
7. Runtime instance failures remain isolated where safe.
8. Health, readiness and eligibility remain distinct.
9. Reservation ownership is enforced.
10. Capacity accounting remains correct.
11. Capacity-one contention is deterministic.
12. ACTIVE inference remains protected despite lease expiry.
13. Capacity is recoverable after definitive completion and authorised cleanup.
14. No silent task queue is introduced.
15. Concurrent lifecycle operations are coordinated.
16. Managed idle eviction remains permitted under approved policy.
17. Protected models cannot be deliberately evicted.
18. RETAIN_LOADED remains enforced.
19. Task-level lifecycle restrictions remain enforced.
20. Task idempotency prevents duplicate inference.
21. Structured-output validation remains correct.
22. Definitive failures are accurately reported.
23. Uncertain operations retain appropriate protection.
24. Instance-local failures do not disable unrelated instances.
25. Combined multi-instance failures remain isolated.
26. Mandatory operational scenarios have executed PASS evidence.
27. Logging does not expose sensitive content.
28. Synthetic secret-bearing exceptions are sanitised.
29. MCP stdout protocol integrity is preserved.
30. Security boundaries remain enforced.
31. Offline network isolation is verified across supported Python execution paths.
32. Isolated startup and shutdown are verified.
33. Process-local restart limitations are accurately documented.
34. Operational documentation is complete and truthful.
35. Documented safe commands have been validated.
36. Dependency compatibility evidence is recorded.
37. All 43 operational scenarios have traceable evidence.
38. Production changes are supported by demonstrated defects.
39. Targeted tests pass.
40. Regression tests pass.
41. MCP protocol tests pass.
42. No live model operations occur.
43. No unauthorised changes occur.

## Verdict rules

### PASS

All mandatory implementation, security and offline-validation requirements are verified.

### PASS_WITH_LIMITATIONS

All mandatory safety and implementation requirements are verified, with documented non-blocking limitations.

### BLOCKED

Required prerequisites or safe validation conditions are unavailable.

### FAIL

A mandatory operational or security requirement fails.

### NOT VERIFIED

Use for individual requirements lacking sufficient evidence.

**An unverified mandatory safety requirement cannot receive PASS_WITH_LIMITATIONS.**

An ordinary model-loading or inference failure is not automatically a gateway-wide showstopper.

---

# 26. LM-06.V Decision Rules

LM-06 does not authorise live operational testing.

## 26.1 LM-06.V is required when

One or more of the following applies:

1. A production-code correction materially changes previously live-verified operational behaviour.
2. A mandatory acceptance requirement cannot be established offline and requires live evidence.
3. A new runtime integration capability requires operational verification.
4. A demonstrated runtime-specific defect requires controlled live confirmation.

In these cases, recommend:

`READY_FOR_LM-06.V`

only when offline safety prerequisites pass.

If a mandatory safety requirement remains unverified, use:

`CORRECTION_REQUIRED`

or:

`ADDITIONAL_EVIDENCE_REQUIRED`

as appropriate.

Do not authorise live execution merely by recommending it.

## 26.2 LM-06.V may be deferred when

All of the following apply:

1. Mandatory safety requirements pass offline.
2. No previously live-verified behaviour has been materially changed.
3. No new runtime capability requires live confirmation.
4. Remaining limitations are documented.
5. The accepted deployment scope remains unchanged.

In this case, recommend:

`READY_FOR_LM-07_WITH_LIMITATIONS`

if packaging prerequisites are satisfied.

LM-07 still requires separate approval.

## 26.3 Live verification proposal

If LM-06.V is required, prepare a separate proposal specifying:

1. Exact instance IDs.
2. Exact model IDs.
3. Authorised lifecycle operations.
4. Authorised inference operations.
5. Maximum request counts.
6. Timeouts.
7. Reservation ownership.
8. Expected final state.
9. Failure and recovery handling.
10. Stop conditions.
11. Evidence requirements.
12. Rollback or recovery expectations.

Do not execute the proposal.

If only one physical LM Studio instance is available, do not fabricate multi-instance live evidence.

Physical multi-instance verification may remain an accepted limitation.

---

# 27. Expected Outcome

Report actual verified results rather than assume success.

The intended outcome is:

- LM-06 operational hardening: COMPLETE.
- Reservation concurrency: VERIFIED OFFLINE.
- Managed lifecycle protection: VERIFIED OFFLINE.
- Task execution and idempotency: VERIFIED OFFLINE.
- Failure isolation: VERIFIED OFFLINE.
- Multi-instance behaviour: VERIFIED WITH MOCKS.
- Logging and exception sanitisation: VERIFIED.
- Security boundaries: PRESERVED.
- Offline network isolation: PASS.
- Operational documentation: COMPLETE.
- Dependency compatibility: RECORDED ACCURATELY.
- Mandatory scenario coverage: PASS.
- Regression tests: PASS.
- Live operational testing: NOT RUN.
- LM-06.V: REQUIRED OR DEFERRED BASED ON EVIDENCE.
- LM-07: NOT STARTED.

**Do not begin LM-06.V or LM-07 without separate approval.**

END OF LM-06 REVISION 4.