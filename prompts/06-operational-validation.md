# LM-06 Revision 4: Operational Hardening and Offline Acceptance

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-06  
**Revision:** 4  
**Repository:** `D:\GitHub\lmstudio-mcp`  
**Execution environment:** Windows / VS Code / GitHub Copilot Agent  
**MCP transport:** stdio

**Execution authority:** Offline operational hardening and validation only.

---

## 1. Objective

Execute the complete LM-06 Revision 4 operational-hardening specification already established in this repository.

The authoritative specification is:

`prompts/06-operational-validation.md`

Read that file in full before beginning.

Do not substitute an earlier revision, abbreviated summary or independently redesigned implementation plan.

The objective is to verify the accepted MCP gateway's operational safety, concurrency, lifecycle management, failure isolation, recovery behaviour, security and deployment documentation.

Implement only narrowly scoped corrections supported by demonstrated defects.

---

## 2. Updated Acceptance Baseline

The following gates are accepted:

| Gate | Status |
|---|---|
| LM-03B | ACCEPTED_WITH_LIMITATIONS |
| LM-04 | ACCEPTED_WITH_LIMITATIONS |
| LM-05 Revision 3 | ACCEPTED_WITH_LIMITATIONS |
| LM-05.V | ACCEPTED_WITH_LIMITATIONS |
| LM-05.V.E1 | PASS |

LM-05.V demonstrated successful GitHub Copilot Skill-driven delegation through the MCP gateway.

The historical HTTP inference POST count could not be independently reconstructed.

William Glanville approved this evidence limitation for the LM-05.V task only.

**Do not reopen LM-05.V or repeat its inference task.**

The accepted exception does not waive future request-count evidence requirements.

---

## 3. Mandatory Preflight

Before modifying any files:

1. Read `AGENTS.md`.
2. Read the complete LM-06 Revision 4 specification.
3. Read `README.md`.
4. Read `docs/architecture.md`.
5. Read `docs/validation-matrix.md`.
6. Read the LM-04 acceptance record.
7. Read the LM-05 acceptance record.
8. Inspect the accepted LM-05 Skill.
9. Inspect the existing offline network-isolation infrastructure.
10. Inspect relevant production modules and tests.
11. Record Git status.
12. Identify pre-existing modified and untracked files.
13. Record the actual Python and dependency versions.
14. Identify existing operational test coverage.
15. Identify demonstrated gaps before proposing corrections.

If the LM-05 acceptance record has not yet been saved in the repository, use the operator-approved acceptance evidence supplied in the current task context.

Do not treat the absence of a saved acceptance document as evidence that LM-05 is unaccepted.

Preserve unrelated worktree changes.

---

## 4. Authoritative Architecture

Preserve these decisions:

### Model selection

GitHub Copilot selects the model and instance.

The MCP gateway validates and admits the selected operation.

No silent model or instance substitution is permitted.

### Model lifecycle

The gateway manages:

- Model residency.
- Loading installed models.
- Managed idle eviction.
- Reservation protection.
- Active workload protection.
- Uncertain-operation protection.
- Runtime reconciliation.

Preserve MANAGED_IDLE_EVICTION and RETAIN_LOADED behaviour.

Do not restore obsolete blanket no-eviction restrictions.

### Task execution

Preserve:

- Bounded synchronous inference.
- Task identity and idempotency.
- Structured output validation.
- Explicit lifecycle restrictions.
- Gateway-managed reservations.
- Definitive versus uncertain outcomes.

### Failure isolation

Ordinary model or endpoint failures must remain instance-local where safe.

Do not convert a single-instance failure into an unnecessary gateway-wide showstopper.

### Process-local limitations

Do not introduce persistent task storage or distributed reservation coordination.

Preserve truthful restart and recovery limitations.

---

## 5. Required Operational Coverage

Execute the complete LM-06 Revision 4 scenario matrix.

### Reservation scenarios

R01 through R08.

Cover:

- Capacity-one contention.
- Ownership enforcement.
- RESERVED-to-ACTIVE transitions.
- Lease renewal.
- Lease expiry during ACTIVE inference.
- Definitive completion and capacity restoration.
- Duplicate release.
- Concurrent operations.
- Gateway-owned and caller-owned reservations.

### Lifecycle scenarios

L01 through L12.

Cover:

- Already-loaded models.
- Authorised model loading.
- Managed idle eviction.
- Active-model protection.
- Reserved-model protection.
- Uncertain-workload protection.
- RETAIN_LOADED.
- Concurrent switching.
- Partial lifecycle success and failure.
- Runtime-managed eviction.
- Resource telemetry.
- Task-level lifecycle restrictions.

### Task scenarios

T01 through T12.

Cover:

- Successful execution.
- Duplicate task prevention.
- Idempotency.
- Invalid input.
- Invalid structured output.
- Reasoning-output truncation.
- Unsupported cancellation.
- Timeout and uncertain execution.
- Strict lifecycle Boolean validation.
- Input and output limits.
- Process-local task history.

### Multi-instance scenarios

M01 through M11.

Use at least two mocked instances.

Verify:

- Independent health.
- Independent capacity.
- Independent reservations.
- Instance-local failures.
- Recovery isolation.
- Concurrent inference.
- Mixed lifecycle operations.
- Disabled-instance behaviour.
- Authentication failures.
- Model unavailability.
- Simultaneous failures across separate instances.

**Total: 43 operational scenarios.**

Each mandatory scenario must have executed PASS evidence.

Do not convert missing mandatory safety coverage into an accepted limitation.

---

## 6. Mandatory Offline Isolation

Before running operational tests:

1. Inspect `tests/conftest.py`.
2. Inspect `tests/offline_network_guard.py`.
3. Inspect `tests/offline_mcp_server.py`.
4. Inspect `tests/test_offline_isolation.py`.
5. Confirm the fail-closed guard is active.
6. Confirm parent and subprocess isolation.
7. Confirm mocked HTTP requests remain functional.
8. Confirm unmocked outbound requests are blocked.
9. Confirm no production-configured gateway is launched.

If isolation cannot be established, stop before potentially unsafe tests.

Do not weaken the guard to make tests pass.

---

## 7. Logging and Security

Verify:

- MCP stdout remains protocol-only.
- Diagnostics use supported logging channels.
- Prompts and responses are not logged by default.
- Credentials and reservation ownership secrets are protected.
- Exception messages are sanitised.
- Failure diagnostics remain useful.
- No unrestricted shell, filesystem-write, database or network-scanning tools are exposed to delegated models.

Use synthetic secrets for redaction tests.

Do not introduce persistent telemetry infrastructure.

---

## 8. Corrective Implementation Authority

LM-06 is verification-first.

Before changing production code:

1. Identify the failed requirement.
2. Demonstrate the defect.
3. Identify the affected file and function.
4. Determine the smallest correction.
5. Confirm public MCP contracts remain unchanged.
6. Confirm no new architectural decision is required.
7. Implement the correction.
8. Add a regression test.
9. Run targeted validation.
10. Run the full regression suite.

If a correction requires persistence, distributed coordination, automatic failover, new administrative authority or a public contract change, stop that correction and request separate approval.

Continue unrelated safe verification where possible.

---

## 9. Operational Documentation

Produce or update practical Windows operating documentation.

Cover:

1. Environment setup.
2. Dependency restoration.
3. MCP stdio startup.
4. Effective instance configuration.
5. Authentication.
6. Lifecycle policies.
7. Capacity and reservations.
8. Task execution.
9. Health and readiness.
10. Failure diagnostics.
11. RECOVERY_REQUIRED handling.
12. Restart limitations.
13. Configuration backup.
14. Rollback.
15. GitHub Copilot integration.
16. Skill discovery.
17. Troubleshooting.

Validate safe commands against the actual repository.

Mark commands requiring live operations as NOT RUN.

Do not document unsupported recovery controls as implemented.

---

## 10. Acceptance Evidence

Maintain one authoritative requirement-to-evidence matrix.

For each requirement record:

- Requirement ID.
- Source file and function.
- Test or inspection.
- Evidence category.
- Actual result.
- PASS / FAIL / NOT VERIFIED.
- Limitation.
- Corrective action, if required.

Distinguish:

- STATIC.
- MOCK.
- SECURITY.
- SKILL.
- Previously reported LIVE_CONNECTION.
- Previously reported LIVE_INFERENCE.

Do not represent historical live evidence as newly executed.

Do not repeat the complete matrix in the handback.

---

## 11. Validation

Run the validation sequence specified in LM-06 Revision 4.

At minimum:

1. Isolation preflight.
2. Targeted operational scenarios.
3. Security and logging tests.
4. Existing LM-05 Skill tests.
5. Existing LM-04 tests.
6. Existing LM-03B tests.
7. MCP protocol tests.
8. Complete pytest suite.
9. Ruff.
10. Python compilation.
11. `git diff --check`.

Record exact commands, exit codes and test counts.

Do not claim Python 3.12 compatibility unless actually tested.

---

## 12. Prohibited Operations

Do not:

- Execute live inference.
- Load or unload live models.
- Download models.
- Restart LM Studio.
- Restart the production gateway.
- Change effective instance configuration.
- Implement automatic failover.
- Implement persistent queues.
- Introduce a database.
- Implement distributed locking.
- Implement durable asynchronous execution.
- Implement operator notifications.
- Implement the administration interface.
- Implement internal-resource access.
- Modify unrelated repositories.
- Install or publish the Skill.
- Commit or push.
- Begin LM-06.V.
- Begin LM-07.

No automatic progression to another gate is authorised.

---

## 13. Required Handback

Provide:

### A. Verdict

PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL.

### B. Baseline

Existing functionality, accepted limitations and demonstrated defects.

### C. Changes

Exact files and functions changed, with justification.

### D. Operational verification

Summary of R01–R08, L01–L12, T01–T12 and M01–M11.

Reference the authoritative evidence matrix.

### E. Security and observability

Logging, redaction, ownership enforcement and tool restrictions.

### F. Compatibility

Interpreter, dependency versions and unverified compatibility.

### G. Documentation

Files updated and procedures validated.

### H. Validation

Exact commands, test counts, exit codes and isolation evidence.

### I. Remaining limitations

Identify unresolved operational limitations without concealing missing mandatory evidence.

### J. LM-06.V decision

Determine whether separate live operational verification is required.

Recommend LM-06.V when:

- Production corrections materially affect previously live-verified behaviour.
- A mandatory criterion requires live evidence.
- A new runtime integration capability needs verification.
- A runtime-specific defect requires controlled confirmation.

LM-06.V may be deferred when all mandatory safety requirements pass offline, previously live-verified behaviour remains materially unchanged, and the accepted deployment scope is preserved.

### K. Next action

State exactly one:

- READY_FOR_LM-06.V
- READY_FOR_LM-07_WITH_LIMITATIONS
- CORRECTION_REQUIRED
- ADDITIONAL_EVIDENCE_REQUIRED

Do not execute the next action.

---

# 14. Acceptance Requirements

LM-06 may receive PASS or PASS_WITH_LIMITATIONS only when:

1. All mandatory safety scenarios have executed PASS evidence.
2. Accepted lifecycle and reservation behaviour is preserved.
3. Failure isolation remains correct.
4. Uncertain operations retain appropriate protection.
5. No unsafe retries or duplicate inference are introduced.
6. Logging and credential protection pass.
7. Offline network isolation passes.
8. Operational documentation is accurate.
9. Regression tests pass.
10. No unauthorised live operations or repository changes occur.

Accepted architectural limitations may remain documented.

Unverified mandatory safety requirements cannot be waived implicitly.

---

# 15. Expected Outcome

Report actual evidence rather than assume success.

The intended outcome is:

- LM-06 operational hardening: COMPLETE.
- Reservation concurrency: VERIFIED OFFLINE.
- Lifecycle protection: VERIFIED OFFLINE.
- Task idempotency: VERIFIED OFFLINE.
- Failure isolation: VERIFIED OFFLINE.
- Multi-instance behaviour: VERIFIED WITH MOCKS.
- Logging and redaction: VERIFIED.
- Offline network isolation: PASS.
- Operational documentation: COMPLETE.
- Regression tests: PASS.
- LM-06.V: REQUIRED OR DEFERRED BASED ON EVIDENCE.
- LM-07: NOT STARTED.

**Do not execute live operational verification or packaging without separate approval.**

END OF LM-06 REVISION 4 EXECUTION PROMPT.