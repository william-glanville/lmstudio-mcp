# LM-04 Acceptance Record
## Task Execution and Structured Output

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-04  
**Acceptance status:** ACCEPTED_WITH_LIMITATIONS  
**Live verification:** LM-04.V Revision 2, PASS  
**Acceptance date:** 17 December 2026  
**Accepted deployment scope:** Single authoritative MCP gateway process  
**Next gate:** LM-05, requiring separate approval

---

## 1. Acceptance decision

**LM-04 is accepted for the approved initial deployment scope, subject to the documented limitations.**

The MCP gateway has demonstrated the ability to execute a bounded inference task using an explicitly selected LM Studio model, validate structured output, report task completion and restore execution capacity.

The acceptance is supported by:

- LM-04 Revision 2 implementation and offline validation.
- LM-04.F1 lifecycle integration correction.
- LM-04.F2 task-level lifecycle restriction.
- LM-04.F2.V1 offline network-isolation audit.
- LM-04.V.D1 MCP interface-contract verification.
- LM-04.V Revision 2 successful live inference.

No further LM-04 implementation changes are required for the tested deployment scope.

---

## 2. Accepted functionality

The following capabilities are accepted.

### Task execution

- Explicit instance and model selection.
- Bounded synchronous inference.
- Task submission through `submit_task`.
- Task status retrieval through `task_status`.
- Task identity and idempotency enforcement.
- Configurable execution limits.
- Structured task results and failure diagnostics.

### Model lifecycle integration

- Reuse of the accepted LM-03B lifecycle manager.
- Loading of installed models under authorised policy.
- Managed idle-model eviction where permitted.
- Protection of active, reserved and uncertain workloads.
- Task-level lifecycle restriction using `allow_model_lifecycle_changes`.
- No silent model or instance substitution.

### Reservation management

- Gateway-managed reservation acquisition.
- Caller-owned reservation validation.
- Reservation ownership enforcement.
- ACTIVE workload protection.
- Capacity-one admission.
- Safe reservation release after definitive completion.
- Protection of unresolved execution states.

### Structured output

- JSON response parsing.
- Caller-supplied JSON Schema validation.
- Explicit invalid-output reporting.
- Output-limit and truncation handling.
- No silent JSON repair.
- No automatic inference retry.

### Failure handling

- Structured task-level errors.
- Distinction between definitive and uncertain outcomes.
- Instance-local recovery protection.
- Preservation of unrelated healthy instances.
- Actionable diagnostics for GitHub Copilot.

---

## 3. Live verification evidence

**Verification gate:** LM-04.V Revision 2

### Environment

| Property | Verified value |
|---|---|
| Instance | `local-primary` |
| Model | `nvidia/nemotron-3-nano-4b` |
| LM Studio version | 0.4.31.0 |
| Python version | 3.15.2 |
| Operating mode | TRUSTED_EXCLUSIVE |
| Lifecycle policy | MANAGED_IDLE_EVICTION |
| Gateway capacity | 1 |

### Execution

| Property | Result |
|---|---|
| Task ID | `LM04V2-acdcf73648de4d2a9cd1bc3b9dbf6a95` |
| Output mode | JSON |
| Task timeout | 120 seconds |
| MCP client timeout | 180 seconds |
| Maximum output tokens | 1,024 |
| Execution duration | 19.66 seconds |
| Inference POST requests | 1, verified from runtime HTTP records |
| Task state | COMPLETED |
| Generation finish reason | `stop` |

The task explicitly specified:

`allow_model_lifecycle_changes=false`

No model-loading or unloading operations were performed.

---

## 4. Structured output verification

The model returned:

**Numbers:** [4, 7, 9]  
**Sum:** 20  
**Mean:** 6.666666666666667  
**Count:** 3

Validation results:

| Check | Result |
|---|---|
| JSON parsing | PASS |
| JSON Schema | PASS |
| Required properties | PASS |
| Additional-property restriction | PASS |
| Arithmetic correctness | PASS |
| Output truncation | NOT OBSERVED |
| Automatic regeneration | NOT PERFORMED |

The primary agent independently verified the arithmetic.

This confirms successful structured-output execution for the tested model and task.

It does not establish universal structured-output reliability across all installed models.

---

## 5. Reservation and runtime safety

The live test confirmed:

- Gateway-owned reservation acquisition.
- Correct task execution against the selected model.
- No unauthorised model lifecycle operations.
- No automatic inference retry.
- No model substitution.
- Reservation release after completion.
- Capacity restoration.
- Instance health remaining ONLINE.
- No unexpected model-state changes.
- No model downloads.
- No repository modifications.

**Final model state:** Nemotron remained loaded.

**Final gateway state:** READY, with zero active tasks and reservations.

---

## 6. Regression validation

Post-live verification reported:

| Validation | Result |
|---|---|
| Focused MCP and task tests | 68 passed |
| Complete pytest suite | 167 passed |
| Ruff | PASS |
| Python compilation | PASS |
| Git diff check | PASS |
| Offline network isolation | ENABLED |

The regression suite executed with the accepted fail-closed offline network guard.

These results are based on the GitHub Copilot Agent execution handback.

---

## 7. Accepted limitations

The following limitations are explicitly retained.

### L-01: Administrator-declared exclusivity

`TRUSTED_EXCLUSIVE` is an administrative operating assumption.

The gateway does not technically prevent external applications from accessing LM Studio.

**Disposition:** ACCEPTED.

### L-02: Process-local reservations

Reservation coordination operates within one authoritative gateway process.

Cross-process reservation coordination is not implemented.

**Disposition:** ACCEPTED for the initial deployment.

### L-03: Process-local task history

Task identity, status and execution history are not persistent across gateway restarts.

**Disposition:** ACCEPTED.

### L-04: Asynchronous execution

The initial implementation uses bounded synchronous execution.

Durable asynchronous task processing is not implemented.

**Disposition:** DEFERRED.

### L-05: Cancellation

Reliable runtime cancellation is unsupported.

The gateway must not report cancellation as successful without confirmation.

**Disposition:** ACCEPTED limitation.

### L-06: Python compatibility

The validated environment used Python 3.15.2.

Python 3.12 compatibility has not been independently verified.

**Disposition:** NOT VERIFIED.

### L-07: Multi-instance live execution

Live inference has been verified on `local-primary`.

Concurrent execution across multiple physical LM Studio instances has not been verified.

**Disposition:** DEFERRED.

### L-08: External model residency changes

The gateway cannot guarantee protection against model-state changes initiated by external LM Studio clients.

**Disposition:** ACCEPTED under the TRUSTED_EXCLUSIVE operating assumption.

---

## 8. Deferred functionality

The following capabilities are outside LM-04 acceptance:

- Automatic model selection.
- Automatic instance failover.
- Persistent task storage.
- Distributed reservation coordination.
- Durable asynchronous execution.
- Confirmed runtime cancellation.
- Operator notifications.
- Web-based administration.
- Internal resource access.
- Automatic model downloading.

These capabilities require separate design and authorisation.

---

## 9. Security acceptance

The accepted implementation maintains the following boundaries:

1. Local inference models receive only explicitly supplied task input.
2. No arbitrary shell execution is exposed.
3. No unrestricted filesystem access is exposed.
4. No repository-write capability is exposed.
5. No database execution capability is exposed.
6. No unrestricted internal-resource access is exposed.
7. Reservation ownership credentials remain protected.
8. Model and instance selection remain controlled by GitHub Copilot.
9. Model lifecycle operations remain subject to configured policy and workload protection.

Internal-resource access remains a separate, explicitly authorised development effort.

---

## 10. Final acceptance

### LM-04 implementation

**ACCEPTED_WITH_LIMITATIONS**

### LM-04.F1 lifecycle integration

**ACCEPTED_WITH_LIMITATIONS**

### LM-04.F2 task-level lifecycle restriction

**ACCEPTED_WITH_LIMITATIONS**

### LM-04.F2.V1 offline isolation

**ACCEPTED_WITH_LIMITATIONS**

### LM-04.V.D1 MCP contract diagnosis

**PASS**

### LM-04.V Revision 2 live verification

**PASS**

### Overall LM-04

**ACCEPTED_WITH_LIMITATIONS**

The accepted implementation is suitable for bounded synchronous inference through the approved single-authoritative-gateway deployment.

The documented limitations remain part of the acceptance baseline.

---

## 11. Next development gate

**LM-05: GitHub Copilot Delegation Skill**

LM-05 should formalise:

1. Instance and model discovery.
2. Task suitability assessment.
3. Explicit model selection.
4. Bounded task delegation.
5. MCP tool invocation.
6. Structured-result validation.
7. Primary-agent review.
8. Failure handling and alternative selection.
9. Reporting and provenance.
10. Preservation of security and resource-access boundaries.

LM-05 must reuse the accepted LM-04 MCP contracts.

It must not bypass the gateway or introduce unrestricted resource access.

**LM-05 is not authorised by this acceptance record.**

---

# Acceptance summary

**LM-04: ACCEPTED_WITH_LIMITATIONS**

**Live inference: VERIFIED**

**Structured output: VERIFIED**

**Reservation management: VERIFIED**

**Task-level lifecycle restriction: VERIFIED**

**Offline regression: PASS**

**Cross-process coordination: NOT IMPLEMENTED**

**Multi-instance live inference: NOT VERIFIED**

**LM-05: REQUIRES SEPARATE APPROVAL**

END OF LM-04 ACCEPTANCE RECORD.