# Agent operating rules

## 1. Gate execution and change control

- Read the requested gate prompt and this file first.
- Do not execute subsequent gates without explicit user approval.
- Inspect current files and Git status before edits.
- Preserve unrelated work.
- Do not commit, push, publish or modify external systems without authorisation.
- Live model loading, unloading and inference require explicit authorisation under the applicable gate.

**Lifecycle policy defines what the MCP gateway may do during an authorised operation. It does not independently authorise live model-state changes during development or verification gates.**

## 2. Repository independence

- Keep this project independent of EPICS, Sales and SSRS repositories.
- Do not add database dependencies.
- Any future proposal requiring database dependencies must receive a separately approved governance revision.

## 3. Model and instance selection

- GitHub Copilot owns selection of the requested model and LM Studio instance.
- MCP tools expose facts, validate explicit selections and never silently reroute.
- The MCP gateway manages model residency, lifecycle coordination and workload reservations for configured instances.
- Under an authorised lifecycle policy, the gateway may select an eligible idle model for unloading.
- The gateway must not substitute the model or instance explicitly selected by GitHub Copilot.
- Model downloads and installation remain operator-managed.

## 4. Automatic model loading

- Automatically load installed models only when enabled by configuration, supported by the runtime and permitted by the active lifecycle policy.
- Validate the selected model, instance, reservation ownership, workload protection and lifecycle eligibility before loading.
- For operator-provisioned installed models, unknown RAM/VRAM telemetry alone does not prohibit loading when the configured policy permits it.
- Explicit resource insufficiency, known incompatibility, instance unavailability or protected-workload conflicts must still block loading.
- When loading safety cannot be established, return an appropriate structured failure with supporting evidence.

## 5. MCP-managed idle-model eviction

**This section explicitly supersedes the original unconditional rule: "Never auto-evict."**

The MCP gateway may automatically unload a confirmed idle model when preparing a model explicitly selected by GitHub Copilot, provided all the following conditions are satisfied:

1. The instance operates under `TRUSTED_EXCLUSIVE`.
2. `model_lifecycle_policy` is `MANAGED_IDLE_EVICTION`.
3. `allow_automatic_unloading` is enabled.
4. The model selected for unloading is confirmed loaded and idle.
5. No active workload depends on that model.
6. No valid reservation protects that model.
7. No unresolved loading, unloading or inference operation depends on that model.
8. No recovery-required state prevents unloading.
9. Reservation ownership and capacity controls remain enforced.
10. The operation is coordinated through the existing MCP lifecycle manager.

The gateway does not have to prove that simultaneous loading is physically impossible before performing an otherwise authorised idle-model replacement.

### Protected workloads

- Never unload models supporting active, reserved or uncertain workloads.
- Prevent conflicting lifecycle operations.
- Preserve reservation ownership and capacity accounting.
- Reconcile runtime inventory after loading or unloading.
- Do not automatically retry uncertain lifecycle operations.
- Do not force-release reservations protecting unresolved work.
- Do not implement competing eviction logic in task-execution tools. Reuse the existing lifecycle manager.

### Restricted policies

- Under `RETAIN_LOADED`, automatic idle-model eviction remains prohibited.
- Under `SHARED_UNVERIFIED`, automatic idle-model eviction remains prohibited unless a future explicitly approved policy establishes appropriate safeguards.
- If safety cannot be established, return `BLOCKED`, `UNKNOWN` or `RECOVERY_REQUIRED`, as appropriate, with supporting evidence.

**Central principle: Protect workloads, not idle model residency.**

## 6. Failure handling and isolation

- Treat definitive model-loading failures as ordinary operational outcomes.
- Report the affected model, instance and failure reason to GitHub Copilot.
- Preserve independently successful unload operations when subsequent loading fails.
- Do not automatically restore a previously unloaded model.
- Do not automatically select another model or instance.
- Do not automatically download or install models.
- Do not automatically retry uncertain operations.
- Preserve reservation protection while relevant operations remain unresolved.
- Isolate uncertain operations to the affected instance where necessary.
- Keep unrelated healthy instances available.
- Do not classify an ordinary model-loading failure as a gateway-wide failure.

## 7. Technology and implementation

- Start with stdio MCP, Python 3.12, the official MCP SDK, HTTPX, Pydantic and pytest.
- Python 3.12 is the initial compatibility baseline.
- Verify and report the actual Python interpreter, installed dependency versions and current LM Studio API before implementation.
- Do not claim Python 3.12 compatibility solely from successful testing under a newer interpreter.
- Do not silently change the supported Python compatibility baseline.
- Reuse existing validated functionality rather than creating competing implementations.

## 8. Delegated model security

- No arbitrary shell, filesystem writes, network scans or repository mutations may be exposed to delegated local models.
- Inference tools must not be granted unrestricted internal resource access.
- Internal-resource capabilities require a separate, explicitly authorised gateway and resource-specific permissions.

## 9. Validation and handback

- Provide complete code, tests, changed-file list and actual test output.
- Report the gate verdict as `PASS`, `PASS_WITH_LIMITATIONS`, `BLOCKED` or `FAIL`.
- Label unexecuted tests `NOT RUN`.
- Distinguish offline validation from successful live operation.
- Do not claim a capability is verified without supporting execution evidence.
- Distinguish operational lifecycle states from gate verdicts.
- `UNKNOWN` and `RECOVERY_REQUIRED` describe unresolved runtime conditions, not successful gate acceptance verdicts.
- Do not execute subsequent gates without explicit user approval.