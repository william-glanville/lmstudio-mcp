# LM-06 Acceptance Record
## Operational Hardening and Offline Acceptance

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-06  
**Implementation revision:** 4  
**Final status:** ACCEPTED_WITH_LIMITATIONS  
**Acceptance authority:** William Glanville  
**Acceptance date:** 19 December 2026  
**Verification scope:** Offline operational hardening and validation  
**Live operational verification:** LM-06.V DEFERRED  
**Next development gate:** LM-07 Revision 3

---

# 1. Formal Acceptance Decision

**LM-06 Revision 4 is formally ACCEPTED_WITH_LIMITATIONS.**

William Glanville approved this disposition following review of the GitHub Copilot Agent operational-hardening handback.

The accepted scope covers offline verification of the LM Studio MCP Gateway's:

1. Instance configuration and readiness.
2. Reservation ownership and concurrency.
3. Capacity accounting.
4. Managed model lifecycle.
5. Protected workload preservation.
6. Task execution and idempotency.
7. Definitive and uncertain failure handling.
8. Instance-level failure isolation.
9. Mocked multi-instance operation.
10. Logging and credential safety.
11. Offline network isolation.
12. Operational documentation.

The gate completed without production-code changes or live runtime operations.

Acceptance is based on the agent-reported validation results and operational evidence matrix. The acceptance review did not independently rerun the tests.

---

# 2. Prerequisite Acceptance Baseline

LM-06 builds upon the following accepted gates.

| Gate | Disposition |
|---|---|
| LM-03B | ACCEPTED_WITH_LIMITATIONS |
| LM-04 | ACCEPTED_WITH_LIMITATIONS |
| LM-05 Revision 3 | ACCEPTED_WITH_LIMITATIONS |
| LM-05.V | ACCEPTED_WITH_LIMITATIONS |
| LM-05.V.E1 | PASS |

The LM-05.V acceptance includes an approved evidence exception concerning the historical inference HTTP request count.

That exception applies only to the LM-05.V verification task.

It does not waive request-count evidence requirements for future live verification.

LM-06 did not reopen or modify the accepted LM-05 implementation.

---

# 3. Operational Verification Scope

## 3.1 Reservation management

**Evidence classification: OFFLINE VERIFIED**

The operational evidence matrix covers:

| ID | Scenario |
|---|---|
| R01 | Capacity-one contention |
| R02 | Reservation ownership enforcement |
| R03 | RESERVED-to-ACTIVE transitions |
| R04 | Lease renewal |
| R05 | Lease expiry during ACTIVE inference and subsequent capacity restoration |
| R06 | Duplicate reservation release |
| R07 | Concurrent reservation operations |
| R08 | Gateway-owned and caller-owned reservation handling |

**Reported outcome: PASS**

The accepted behaviour preserves reservation ownership, capacity accounting and protection of active or uncertain workloads.

Lease expiry must not be interpreted as proof that active inference has stopped.

Capacity restoration follows definitive completion and authorised cleanup.

---

## 3.2 Model lifecycle management

**Evidence classification: OFFLINE VERIFIED**

The operational evidence matrix covers:

| ID | Scenario |
|---|---|
| L01 | Reuse of an already-loaded model |
| L02 | Authorised loading of an installed model |
| L03 | Managed idle-model eviction |
| L04 | Active-model protection |
| L05 | Reserved-model protection |
| L06 | Uncertain-workload protection |
| L07 | RETAIN_LOADED policy enforcement |
| L08 | Concurrent model-switching coordination |
| L09 | Successful unload followed by failed load |
| L10 | Runtime-managed eviction attribution |
| L11 | Resource-telemetry handling |
| L12 | Task-level lifecycle restriction |

**Reported outcome: PASS**

The accepted architecture retains:

- MANAGED_IDLE_EVICTION.
- RETAIN_LOADED.
- Explicit automatic-loading controls.
- Explicit automatic-unloading controls.
- Active workload protection.
- Reservation protection.
- Recovery-state protection.

The gateway remains responsible for model residency.

GitHub Copilot remains responsible for explicit model and instance selection.

No live loading or unloading occurred during LM-06.

---

## 3.3 Task execution and idempotency

**Evidence classification: OFFLINE VERIFIED**

The operational evidence matrix covers:

| ID | Scenario |
|---|---|
| T01 | Successful bounded task execution |
| T02 | Duplicate task submission during execution |
| T03 | Duplicate completed-task handling |
| T04 | Same task ID with different request |
| T05 | Invalid task input |
| T06 | Invalid structured output |
| T07 | Truncated reasoning-model output |
| T08 | Unsupported cancellation |
| T09 | Task timeout and uncertain execution |
| T10 | Task-level lifecycle Boolean validation |
| T11 | Input, output and deadline limits |
| T12 | Process-local task history |

**Reported outcome: PASS**

The accepted implementation preserves:

- Bounded synchronous inference.
- Explicit model and instance selection.
- Task identity and idempotency.
- Structured JSON validation.
- Truncation detection.
- No silent output repair.
- No automatic inference regeneration.
- Truthful cancellation limitations.
- Appropriate protection of uncertain execution.

No persistent task queue or durable asynchronous execution capability was introduced.

---

## 3.4 Multi-instance failure isolation

**Evidence classification: MOCK**

The operational evidence matrix covers:

| ID | Scenario |
|---|---|
| M01 | Independent instance health |
| M02 | Independent instance capacity |
| M03 | Independent reservations |
| M04 | Instance-local model-loading failure |
| M05 | Instance-local RECOVERY_REQUIRED state |
| M06 | Concurrent mocked inference |
| M07 | Mixed lifecycle and inference operations |
| M08 | Disabled-instance admission |
| M09 | Authentication failure isolation |
| M10 | Requested model unavailable |
| M11 | Simultaneous failures across separate instances |

**Reported outcome: PASS**

The tests support the accepted principle:

**An ordinary failure affecting one model or instance must not unnecessarily disable unrelated healthy instances.**

Uncertain operations retain appropriate protection on the affected instance.

The gateway must not automatically substitute another model or instance.

These results establish mocked multi-instance behaviour.

They do not establish live concurrent inference across multiple physical LM Studio installations.

---

# 4. Mandatory Scenario Coverage

The LM-06 Revision 4 specification requires 43 operational scenarios.

| Category | Scenarios | Reported result |
|---|---:|---|
| Reservations | 8 | PASS |
| Lifecycle | 12 | PASS |
| Task execution | 12 | PASS |
| Multi-instance | 11 | PASS |
| **Total** | **43** | **PASS, offline** |

The agent reported that no mandatory safety scenario failed.

The authoritative scenario-to-evidence mapping is retained in:

`docs/lm06-operational-evidence-matrix.md`

This matrix is the supporting acceptance artifact for individual scenario coverage.

The handback's PASS results are accepted as agent-reported evidence. Individual test references have not been independently audited during preparation of this record.

---

# 5. Security and Observability

**Evidence classification: SOURCE INSPECTION AND OFFLINE VALIDATION**

The agent reported successful inspection of:

- MCP stdout protocol integrity.
- Credential-handling boundaries.
- Existing logging mechanisms.
- Reservation ownership protections.
- Delegated-model tool restrictions.
- Offline network-isolation safeguards.

The accepted security boundaries remain:

1. No unrestricted shell execution exposed to delegated models.
2. No unrestricted filesystem access.
3. No repository-write tools granted to delegated models.
4. No database execution tools granted to delegated models.
5. No unrestricted internal-resource access.
6. No automatic model downloads.
7. No silent model or instance substitution.
8. No unauthorised reservation ownership bypass.
9. No prompt or response logging by default.
10. No intentional disclosure of authentication or reservation credentials.

**Evidence qualification:** The supplied handback identifies MCP/stdout and credential-safety source inspection as passing. It does not separately establish that every synthetic secret-bearing exception scenario was executed. Those specific tests should be distinguished from source inspection in the evidence matrix.

No persistent telemetry service, monitoring database or operator-notification infrastructure was introduced.

---

# 6. Offline Network Isolation

**Reported result: PASS**

LM-06 reused the accepted fail-closed offline isolation infrastructure.

Relevant components include:

- `tests/conftest.py`
- `tests/offline_network_guard.py`
- `tests/offline_mcp_server.py`
- `tests/test_offline_isolation.py`

The isolation boundary protects supported Python test execution paths against unintended outbound network activity.

It does not constitute operating-system-wide network isolation.

No production-configured gateway was intentionally started for operational testing.

No live inference or model lifecycle operation was performed.

---

# 7. Regression Validation

The GitHub Copilot Agent reported:

| Validation | Result |
|---|---|
| Isolation/MCP/Skill preflight | 12 passed |
| Targeted operational suites | 101 passed |
| Complete pytest suite | 172 passed |
| Ruff | PASS |
| Python compilation | PASS |
| LM-06 documentation diff check | PASS |
| Repository-wide `git diff --check` | BLOCKED by pre-existing whitespace |

The repository-wide diff check identified trailing whitespace in:

`prompts/06-operational-validation.md`

The handback attributes this to pre-existing modifications.

The agent did not alter unrelated prompt content solely to obtain a clean diff check.

The LM-06 documentation changes passed their scoped diff validation.

**Disposition:** ACCEPTED NON-BLOCKING WORKTREE LIMITATION.

The test counts represent separate validation runs and must not be added together as a count of unique tests.

---

# 8. Files Changed

LM-06 reported the following documentation changes.

| File | Change |
|---|---|
| `README.md` | Updated current project and gate status |
| `docs/setup-windows.md` | Updated native MCP setup and operational safeguards |
| `docs/lm06-operational-evidence-matrix.md` | Added authoritative operational scenario evidence matrix |

No production Python modules were modified.

No MCP tool contracts were changed.

No instance configuration was changed.

No repository commit or push occurred.

Pre-existing unrelated worktree modifications were preserved.

---

# 9. Operational Documentation

The accepted documentation baseline includes:

- Windows environment setup.
- Native MCP configuration.
- Gateway startup.
- Effective instance configuration.
- Model lifecycle policies.
- Reservation and capacity safeguards.
- Task execution.
- Operational troubleshooting.
- Failure and recovery limitations.

The operational instructions must continue to distinguish:

**IMPLEMENTED PROCEDURES**

Supported by the current gateway.

**MANUAL OPERATOR PROCEDURES**

Require separately authorised operator intervention.

**FUTURE CAPABILITIES**

Not currently implemented.

Documentation must not imply support for persistent task recovery, unrestricted administrative intervention or reliable cancellation.

---

# 10. Accepted Architectural Limitations

## L-01: Process-local reservations

Reservations are maintained within one authoritative gateway process.

Cross-process reservation coordination is not implemented.

**Disposition:** ACCEPTED LIMITATION.

## L-02: Process-local task history

Task state and history are not persistent across gateway restarts.

Historical execution ownership cannot always be reconstructed.

**Disposition:** ACCEPTED LIMITATION.

## L-03: Administrator-declared exclusivity

TRUSTED_EXCLUSIVE relies on the operator's assurance that configured LM Studio instances are dedicated to the gateway.

The gateway does not technically exclude external clients.

**Disposition:** ACCEPTED LIMITATION.

## L-04: Durable asynchronous execution

The accepted task manager supports bounded synchronous execution.

Durable background execution is not implemented.

**Disposition:** DEFERRED.

## L-05: Runtime cancellation

Reliable cancellation of active inference remains unsupported.

A disconnected client does not prove that inference has stopped.

**Disposition:** ACCEPTED LIMITATION.

## L-06: Python 3.12 compatibility

The project retains Python 3.12 as its initial compatibility baseline.

LM-06 validation used Python 3.15.2.

Python 3.12 compatibility was not independently tested.

**Disposition:** NOT VERIFIED.

## L-07: Physical multi-instance concurrency

Multi-instance behaviour was verified using deterministic mocks.

Concurrent inference across multiple physical LM Studio instances remains unverified.

**Disposition:** NOT VERIFIED.

## L-08: Restart recovery

A new gateway process cannot automatically reconstruct all reservations, task history or uncertain runtime operations from a previous process.

Fresh inventory does not prove interrupted inference has stopped.

**Disposition:** ACCEPTED LIMITATION.

## L-09: Repository-wide whitespace

The repository-wide diff check remained blocked by reported pre-existing whitespace in the LM-06 prompt.

Scoped LM-06 documentation checks passed.

**Disposition:** ACCEPTED NON-BLOCKING WORKTREE LIMITATION.

---

# 11. LM-06.V Decision

**Decision: DEFERRED**

LM-06.V live operational verification was not performed.

Deferral is accepted because:

1. LM-06 made no production-code changes.
2. The accepted MCP contracts were preserved.
3. Mandatory operational scenarios were reported as passing offline.
4. Existing LM-04 and LM-05 live-verification evidence remains applicable to the unchanged implementation.
5. No new runtime integration capability was introduced.
6. The accepted deployment scope remains unchanged.

The deferral does not establish physical multi-instance readiness or additional live failure-recovery capabilities.

Future material changes to previously live-verified behaviour may require a separately authorised live verification gate.

---

# 12. Deferred Development Scope

LM-06 acceptance does not authorise or establish implementation of:

- Persistent task storage.
- Distributed reservation coordination.
- Durable task queues.
- Automatic instance failover.
- Automatic model selection by the gateway.
- Reliable runtime cancellation.
- Operator notifications.
- Administrative endpoint withdrawal.
- Web-based administration.
- Internal-resource access.
- Docker deployment.
- Additional inference-provider integrations.

These capabilities remain subject to separate design and approval.

---

# 13. Final Acceptance Disposition

| Item | Disposition |
|---|---|
| LM-06 Revision 4 | **ACCEPTED_WITH_LIMITATIONS** |
| Reservation concurrency | PASS, offline |
| Managed lifecycle protection | PASS, offline |
| Task execution and idempotency | PASS, offline |
| Failure isolation | PASS, offline |
| Multi-instance coordination | PASS, mocked |
| Offline network isolation | PASS |
| Operational documentation | ACCEPTED |
| Production-code changes | NONE |
| Live operational testing | NOT RUN |
| LM-06.V | DEFERRED |
| LM-07 Revision 3 | READY FOR SEPARATE AUTHORISATION |

---

# 14. Next Development Gate

**LM-07 Revision 3: GitHub Copilot Skill Packaging, Integrity and Release Readiness**

LM-07 must:

1. Establish the accepted LM-05 Skill source.
2. Verify the source inventory and hashes.
3. Confirm Skill-format compatibility.
4. Verify current MCP tool contracts.
5. Preserve delegation and security boundaries.
6. Establish a packaging allowlist.
7. Create a portable distribution archive.
8. Generate an external package manifest.
9. Verify SHA-256 integrity.
10. Verify deterministic archive reproducibility.
11. Validate archive extraction.
12. Document installation and rollback.
13. Distinguish package validation from operational release readiness.

LM-07 must not modify the accepted gateway implementation or Skill behaviour.

Live inference, model lifecycle operations, installation and publication remain separately controlled.

---

# 15. Formal Acceptance Statement

**LM-06 REVISION 4: ACCEPTED_WITH_LIMITATIONS**

Acceptance authority: **William Glanville**

Acceptance date: **19 December 2026**

The accepted scope is offline operational hardening of the existing LM Studio MCP Gateway, including reservation concurrency, lifecycle protection, task execution, failure isolation, mocked multi-instance behaviour, security review and operational documentation.

The documented architectural and evidence limitations remain part of the acceptance baseline.

**LM-06.V is formally deferred.**

**LM-07 Revision 3 is eligible for separate execution authorisation.**

No additional LM-06 implementation work is required solely to close this accepted gate.

END OF LM-06 ACCEPTANCE RECORD.