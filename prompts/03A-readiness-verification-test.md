# LM-03A.V: Live Readiness and Reservation Verification

**Project:** LM Studio Multi-Instance MCP Gateway  
**Scope:** Verification only  
**Prerequisite:** LM-03A completed  
**Instance:** local-primary  
**Model:** Select an installed model from the actual inventory.

## Objective

Verify TRUSTED_EXCLUSIVE workload admission and reservation integrity against the existing Python MCP server.

Do not implement LM-03B or perform model loading or inference.

## 1. Preflight

- Read AGENTS.md and the LM-03A handback.
- Inspect registry.py, reservations.py, server.py and the existing tests.
- Record Git status.
- Record the effective instance configuration.
- Record loaded models before testing.
- Confirm LM Studio is reachable.

Preserve the original configuration for restoration.

## 2. TRUSTED_EXCLUSIVE test

Temporarily set local-primary to TRUSTED_EXCLUSIVE using the supported configuration mechanism.

Do not modify the example configuration as a substitute for the effective runtime configuration.

Restart the MCP server if configuration is loaded only at startup.

Through an actual MCP stdio client:

1. Invoke instance_readiness.
2. Confirm operating_mode is TRUSTED_EXCLUSIVE.
3. Confirm exclusivity_basis is ADMINISTRATOR_DECLARED.
4. Confirm READY when capacity is available.
5. Invoke reserve_instance for Task A.
6. Confirm reservation success.
7. Invoke reserve_instance for Task B.
8. Confirm rejection with INSTANCE_BUSY.
9. Release Task A using its ownership credential.
10. Confirm capacity is restored.

If readiness remains UNKNOWN or BLOCKED, record the exact reason and stop the admission test. Do not bypass safeguards.

## 3. Reservation integrity

Inspect the source implementation and execute focused tests covering:

- Atomic per-instance locking.
- Two simultaneous reservation attempts.
- Capacity accounting.
- Cryptographically secure ownership credentials.
- Invalid ownership rejection.
- Duplicate acquisition.
- Duplicate release.
- Lease renewal.
- RESERVED expiration.
- ACTIVE lease-expiry protection.
- Recovery uncertainty.

Use controlled fixtures for ACTIVE workloads.

Do not execute inference.

## 4. State preservation

After testing:

- Release all test reservations.
- Restore the original instance configuration.
- Restart the MCP server if necessary.
- Confirm the original operating mode.
- Confirm no test reservations remain.
- Confirm the loaded-model inventory is unchanged.

Do not expose reservation credentials in logs or the handback.

## 5. Regression validation

Run:

- Complete pytest suite.
- Ruff.
- Python compilation.
- MCP stdio tool-discovery and invocation tests.

Report actual results.

## 6. Restrictions

Do not:

- Load or unload models.
- Download models.
- Execute inference.
- Change LM Studio settings.
- Modify implementation files without separate approval.
- Access internal resource providers.
- Implement LM-03B.
- Commit or push.

## 7. Handback

Report:

**A. Verdict:** PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL

**B. Test A:** Readiness, reservation, busy rejection, release and restoration.

**C. Test B:** Source findings, concurrency, ownership, leases and capacity protection.

**D. Validation:** Actual test counts and MCP protocol results.

**E. State restoration:** Original configuration and model inventory preserved.

**F. Limitations:** Any tests not executed or safety properties not established.

**G. Next action:** Whether LM-03B can be authorised.

Do not proceed automatically.

END OF LM-03A.V.