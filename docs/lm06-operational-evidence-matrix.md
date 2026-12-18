# LM-06 Operational Evidence Matrix

Evidence is based on the offline pytest suite and source inspection. No live inference or model lifecycle operation was executed during LM-06.

## Reservation scenarios

| ID | Required scenario | Evidence | Status |
|---|---|---|---|
| R01 | Capacity-one contention | `test_readiness_reservations.py::test_busy_instance`, `test_two_simultaneous_reservations_only_one_succeeds` | PASS |
| R02 | Ownership enforcement | `test_readiness_reservations.py::test_renew_release_and_owner_validation` | PASS |
| R03 | RESERVED-to-ACTIVE transition | `test_readiness_reservations.py::test_active_workload_protects_capacity_and_lease` | PASS |
| R04 | Lease renewal | `test_readiness_reservations.py::test_renew_release_and_owner_validation` | PASS |
| R05 | Lease expiry during ACTIVE inference | `test_readiness_reservations.py::test_active_workload_protects_capacity_and_lease`, `test_expired_reserved_lease_is_reclaimed` | PASS |
| R06 | Definitive completion and capacity restoration | `test_task_execution.py::test_text_submission_completes_releases_and_deduplicates` | PASS |
| R07 | Duplicate release | `test_readiness_reservations.py::test_renew_release_and_owner_validation` | PASS |
| R08 | Concurrent and caller-owned reservations | `test_readiness_reservations.py::test_two_simultaneous_reservations_only_one_succeeds`, `test_task_execution.py::test_caller_reservation_is_validated_and_not_released` | PASS |

## Lifecycle scenarios

| ID | Required scenario | Evidence | Status |
|---|---|---|---|
| L01 | Already-loaded models | `test_model_lifecycle.py::test_idle_eligibility_protects_active_and_recovery_workloads` | PASS |
| L02 | Authorised model loading | `test_model_lifecycle.py::test_load_unloads_only_idle_model_before_loading_selected_model` | PASS |
| L03 | Managed idle eviction | `test_model_lifecycle.py::test_load_unloads_only_idle_model_before_loading_selected_model` | PASS |
| L04 | Active-model protection | `test_model_lifecycle.py::test_idle_eligibility_protects_active_and_recovery_workloads`, `test_valid_reservation_prevents_unload` | PASS |
| L05 | Reserved-model protection | `test_model_lifecycle.py::test_valid_reservation_prevents_unload` | PASS |
| L06 | Uncertain-workload protection | `test_model_lifecycle.py::test_idle_eligibility_protects_active_and_recovery_workloads`, `test_task_execution.py::test_uncertain_inference_preserves_reservation_and_blocks_instance` | PASS |
| L07 | RETAIN_LOADED | `test_model_lifecycle.py::test_retain_loaded_policy_blocks_unload` | PASS |
| L08 | Concurrent switching | `test_model_lifecycle.py::test_concurrent_switches_do_not_send_a_second_load` | PASS |
| L09 | Partial lifecycle success/failure | `test_model_lifecycle.py::test_definitive_load_failure_after_unload_preserves_unload_record_and_releases` | PASS |
| L10 | Runtime-managed eviction | `test_task_execution.py::test_task_loading_uses_managed_idle_eviction_and_selected_model` | PASS |
| L11 | Resource telemetry | `test_task_execution.py::test_unknown_resource_evidence_does_not_block_operator_provisioned_loading`, `test_explicit_resource_insufficiency_still_blocks_model_loading` | PASS |
| L12 | Task-level lifecycle restrictions | `test_task_execution.py::test_lifecycle_restriction_rejects_non_boolean_values`, `test_restricted_task_rechecks_residency_after_active_protection` | PASS |

## Task scenarios

| ID | Required scenario | Evidence | Status |
|---|---|---|---|
| T01 | Successful execution | `test_task_execution.py::test_text_submission_completes_releases_and_deduplicates` | PASS |
| T02 | Duplicate task prevention | `test_task_execution.py::test_duplicate_task_id_with_different_content_is_rejected` | PASS |
| T03 | Idempotency | `test_task_execution.py::test_lifecycle_permission_participates_in_task_idempotency` | PASS |
| T04 | Invalid input | `test_task_execution.py::test_invalid_submission_inputs_are_rejected_before_inference` | PASS |
| T05 | Invalid structured output | `test_task_execution.py::test_invalid_json_and_schema_are_reported_without_repair` | PASS |
| T06 | Reasoning-output truncation | `test_task_execution.py::test_reasoning_only_truncated_completion_is_output_limit_without_retry` | PASS |
| T07 | Unsupported cancellation | `test_task_execution.py::test_mcp_request_cancellation_marks_inference_unresolved` | PASS |
| T08 | Timeout and uncertain execution | `test_task_execution.py::test_uncertain_inference_preserves_reservation_and_blocks_instance` | PASS |
| T09 | Strict lifecycle Boolean | `test_task_execution.py::test_lifecycle_restriction_rejects_non_boolean_values` | PASS |
| T10 | Input/output limits | `test_task_execution.py::test_inference_adapter_classifies_context_errors_and_response_limits`, `test_empty_and_truncated_results_are_terminal_failures` | PASS |
| T11 | Process-local task history | `test_task_execution.py::test_duplicate_task_id_with_different_content_is_rejected`; source inspection confirms task records are in-memory | PASS |
| T12 | Restricted no-lifecycle HTTP behavior | `test_task_execution.py::test_restricted_task_http_transport_sends_only_one_inference_post`, `test_restricted_unloaded_model_sends_no_http_posts` | PASS |

## Multi-instance scenarios

| ID | Required scenario | Evidence | Status |
|---|---|---|---|
| M01 | Independent health | `test_readiness_reservations.py::test_f2_06_recovery_blocks_one_instance_without_blocking_another` | PASS |
| M02 | Independent capacity | `test_readiness_reservations.py::test_f2_06_recovery_blocks_one_instance_without_blocking_another` | PASS |
| M03 | Independent reservations | `test_readiness_reservations.py::test_f2_06_recovery_blocks_one_instance_without_blocking_another` | PASS |
| M04 | Instance-local failures | `test_task_execution.py::test_uncertain_inference_on_one_instance_does_not_disable_another` | PASS |
| M05 | Recovery isolation | `test_readiness_reservations.py::test_f2_06_recovery_blocks_one_instance_without_blocking_another` | PASS |
| M06 | Concurrent inference | `test_task_execution.py::test_concurrent_tasks_cannot_duplicate_lifecycle_or_inference` | PASS |
| M07 | Mixed lifecycle operations | `test_task_execution.py::test_uncertain_idle_unload_keeps_task_reservation_and_other_instance_available` | PASS |
| M08 | Disabled-instance behavior | `test_readiness_reservations.py::test_shared_instance_is_blocked` and registry validation tests | PASS |
| M09 | Authentication failures | `test_task_execution.py::test_inference_adapter_uses_configured_bearer_credential`, source validation tests | PASS |
| M10 | Model unavailability | `test_readiness_reservations.py::test_model_not_installed_is_distinct` | PASS |
| M11 | Simultaneous failures across instances | `test_task_execution.py::test_uncertain_inference_on_one_instance_does_not_disable_another` with mocked multi-instance coverage | PASS |

## Security and isolation

The fail-closed autouse fixture is in `tests/conftest.py`. `tests/offline_network_guard.py` blocks outbound socket/connect/AnyIO paths, and `tests/test_offline_isolation.py` verifies an unmocked HTTPX request is rejected. The MCP stdio isolation subprocess is in `tests/offline_mcp_server.py`.

MCP stdout is the protocol transport. Source inspection found no prompt/result logging or credential logging path. Owner credentials and reservation credentials are represented only in internal reservation state and are not included in normal task status fields.
