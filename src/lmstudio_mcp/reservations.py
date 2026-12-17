import asyncio
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

import httpx

from lmstudio_mcp.auth import (
    MissingInstanceCredentialError,
    authentication_headers,
)
from lmstudio_mcp.health import HealthAdapter
from lmstudio_mcp.inventory import InventoryAdapter, ModelState
from lmstudio_mcp.lifecycle import (
    LifecycleOperationStatus,
    ModelLifecycleState,
    UnloadOperation,
)
from lmstudio_mcp.loading import (
    LoadingAdapter,
    LoadingOperation,
    LoadingOperationStatus,
)
from lmstudio_mcp.registry import (
    InstanceConfig,
    InstanceRegistry,
    ModelLifecyclePolicy,
)

EVIDENCE_TTL_SECONDS = 5.0
DEFAULT_LEASE_SECONDS = 300.0
MAX_LEASE_SECONDS = 3600.0


class ReservationState(StrEnum):
    RESERVED = "RESERVED"
    ACTIVE = "ACTIVE"
    RELEASED = "RELEASED"
    EXPIRED = "EXPIRED"
    REJECTED = "REJECTED"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"


@dataclass
class Evidence:
    observed_at: datetime
    valid_until: datetime
    source: str


@dataclass
class Reservation:
    reservation_id: str
    instance_id: str
    model_id: str
    task_id: str
    state: ReservationState
    owner_credential: str
    created_at: datetime
    expires_at: datetime
    evidence: Evidence
    last_renewal_extension: float | None = None
    recovery_previous_state: ReservationState | None = None


class ReservationManager:
    def __init__(
        self,
        registry: InstanceRegistry,
        health_adapter: HealthAdapter | None = None,
        inventory_adapter: InventoryAdapter | None = None,
        loading_adapter: LoadingAdapter | None = None,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.registry = registry
        self.health_adapter = health_adapter or HealthAdapter()
        self.inventory_adapter = inventory_adapter or InventoryAdapter()
        self.loading_adapter = loading_adapter or LoadingAdapter()
        self._monotonic = monotonic
        self._locks = {
            instance.instance_id: asyncio.Lock()
            for instance in registry.instances
        }
        self._reservations: dict[str, Reservation] = {}
        self._task_reservations: dict[str, str] = {}
        self._evidence: dict[str, Evidence] = {}
        self._loading_operations: dict[str, set[str]] = {
            instance.instance_id: set()
            for instance in registry.instances
        }
        self._loading_results: dict[tuple[str, str], LoadingOperation] = {}
        self._unloading_operations: dict[str, set[str]] = {
            instance.instance_id: set()
            for instance in registry.instances
        }
        self._unload_results: dict[tuple[str, str], UnloadOperation] = {}
        self._inference_operations: dict[str, set[str]] = {
            instance.instance_id: set()
            for instance in registry.instances
        }
        self._inference_recovery_operations: dict[str, set[str]] = {
            instance.instance_id: set()
            for instance in registry.instances
        }
        self._resource_evidence: dict[str, str] = {
            instance.instance_id: "UNKNOWN"
            for instance in registry.instances
        }

    def set_resource_evidence(self, instance_id: str, state: str) -> None:
        if state not in {"SUFFICIENT", "INSUFFICIENT", "UNKNOWN"}:
            raise ValueError("resource evidence must be SUFFICIENT, INSUFFICIENT or UNKNOWN")
        self._resource_evidence[instance_id] = state

    def set_loading_operation(self, instance_id: str, model_id: str | None) -> None:
        operations = self._loading_operations.setdefault(instance_id, set())
        if model_id is None:
            operations.clear()
        else:
            operations.add(model_id)

    def set_inference_operation(
        self,
        instance_id: str,
        model_id: str | None,
        state: str = "ACTIVE",
    ) -> None:
        operations = self._inference_operations.setdefault(instance_id, set())
        recovery_operations = self._inference_recovery_operations.setdefault(
            instance_id,
            set(),
        )
        if model_id is None:
            operations.clear()
            recovery_operations.clear()
        elif state == "ACTIVE":
            operations.add(model_id)
            recovery_operations.discard(model_id)
        elif state == "RECOVERY_REQUIRED":
            operations.discard(model_id)
            recovery_operations.add(model_id)
        elif state == "RESOLVED":
            operations.discard(model_id)
            recovery_operations.discard(model_id)
            for reservation in self._reservations.values():
                if (
                    reservation.instance_id == instance_id
                    and reservation.model_id == model_id
                    and reservation.state == ReservationState.RECOVERY_REQUIRED
                ):
                    self._restore_reservation_after_recovery(
                        reservation.reservation_id
                    )
        else:
            raise ValueError(
                "inference state must be ACTIVE, RECOVERY_REQUIRED or RESOLVED"
            )

    def _utc_now(self) -> datetime:
        return datetime.now(UTC)

    def _evidence_is_fresh(self, instance_id: str) -> tuple[bool, Evidence | None]:
        evidence = self._evidence.get(instance_id)
        if evidence is None:
            return False, None
        return evidence.valid_until >= self._utc_now(), evidence

    async def instance_readiness(
        self,
        instance_id: str,
        model_id: str,
    ) -> dict[str, Any]:
        instance = self.registry.get(instance_id)
        if instance is None:
            return self._structured_error(
                "INSTANCE_NOT_FOUND",
                "Instance is not configured.",
                instance_id,
                model_id,
            )
        if not instance.enabled:
            return self._readiness_result(
                instance,
                model_id,
                "UNKNOWN",
                False,
                "INSTANCE_DISABLED",
                model_loaded=False,
                loading_required=True,
            )

        now = self._utc_now()
        health = await self.health_adapter.check(instance)
        inventory = await self.inventory_adapter.list_models(instance)
        observed_evidence = Evidence(
            observed_at=now,
            valid_until=now + timedelta(seconds=EVIDENCE_TTL_SECONDS),
            source="GET /api/v0/models and /v1/models",
        )
        self._evidence[instance_id] = observed_evidence

        model_loaded = False
        loading_required = True
        model_found = False
        model_uncertain = False
        for model in inventory.get("models", []):
            if model.get("model_id") == model_id:
                model_found = True
                model_state = model.get("state")
                model_loaded = model_state == ModelState.LOADED
                loading_required = not model_loaded
                if model_state == ModelState.UNKNOWN:
                    model_uncertain = True
                break

        operating_mode = instance.operating_mode
        exclusivity_basis = (
            "ADMINISTRATOR_DECLARED"
            if operating_mode == "TRUSTED_EXCLUSIVE"
            else "UNVERIFIED"
        )

        active_reservations = self._active_reservation_count(instance_id)
        active_tasks = sum(
            1
            for reservation in self._reservations.values()
            if reservation.instance_id == instance_id
            and reservation.state == ReservationState.ACTIVE
        )
        available_slots = max(
            0,
            instance.max_concurrent_tasks - active_reservations,
        )
        loading_operations = self._loading_operations.get(instance_id, set())
        unloading_operations = self._unloading_operations.get(instance_id, set())

        health_state = health.state.value
        if health_state != "ONLINE":
            readiness = "OFFLINE" if health_state in {"OFFLINE", "DEGRADED"} else "UNKNOWN"
            reason = (
                "INSTANCE_OFFLINE"
                if health_state in {"OFFLINE", "DEGRADED"}
                else "READINESS_UNKNOWN"
            )
            return self._readiness_result(
                instance,
                model_id,
                readiness,
                False,
                reason,
                model_loaded=model_loaded,
                loading_required=loading_required,
                active_tasks=active_tasks,
                active_reservations=active_reservations,
                evidence=observed_evidence,
                exclusivity_basis=exclusivity_basis,
                health=health_state,
            )
        if operating_mode == "SHARED_UNVERIFIED":
            return self._readiness_result(
                instance,
                model_id,
                "UNKNOWN",
                False,
                "READINESS_UNKNOWN",
                model_loaded=model_loaded,
                loading_required=loading_required,
                active_tasks=active_tasks,
                active_reservations=active_reservations,
                evidence=observed_evidence,
                exclusivity_basis=exclusivity_basis,
                health=health_state,
                extra={
                    "limitation": "External workload activity is unverified.",
                },
            )
        if not model_found:
            return self._readiness_result(
                instance,
                model_id,
                "BLOCKED",
                False,
                "MODEL_NOT_FOUND",
                model_loaded=False,
                loading_required=True,
                active_tasks=active_tasks,
                active_reservations=active_reservations,
                evidence=observed_evidence,
                exclusivity_basis=exclusivity_basis,
                health=health_state,
            )
        if model_uncertain:
            return self._readiness_result(
                instance,
                model_id,
                "UNKNOWN",
                False,
                "READINESS_UNKNOWN",
                model_loaded=False,
                loading_required=True,
                active_tasks=active_tasks,
                active_reservations=active_reservations,
                evidence=observed_evidence,
                exclusivity_basis=exclusivity_basis,
                health=health_state,
            )
        recovery_models = self._recovery_model_ids(instance_id)
        if recovery_models:
            return self._readiness_result(
                instance,
                model_id,
                "UNKNOWN",
                False,
                "RECOVERY_REQUIRED",
                model_loaded=model_loaded,
                loading_required=loading_required,
                active_tasks=active_tasks,
                active_reservations=active_reservations,
                evidence=observed_evidence,
                exclusivity_basis=exclusivity_basis,
                health=health_state,
                extra={
                    "recovery_required": True,
                    "recovery_models": recovery_models,
                },
            )
        if available_slots == 0:
            return self._readiness_result(
                instance,
                model_id,
                "BUSY",
                False,
                "INSTANCE_BUSY",
                model_loaded=model_loaded,
                loading_required=loading_required,
                active_tasks=active_tasks,
                active_reservations=active_reservations,
                evidence=observed_evidence,
                exclusivity_basis=exclusivity_basis,
                health=health_state,
            )
        if loading_operations or unloading_operations:
            operation_state = "UNLOADING" if unloading_operations else "LOADING"
            return self._readiness_result(
                instance,
                model_id,
                operation_state,
                False,
                "MODEL_UNLOADING" if unloading_operations else "MODEL_LOADING",
                model_loaded=model_loaded,
                loading_required=loading_required,
                active_tasks=active_tasks,
                active_reservations=active_reservations,
                evidence=observed_evidence,
                exclusivity_basis=exclusivity_basis,
                health=health_state,
            )
        return self._readiness_result(
            instance,
            model_id,
            "READY",
            True,
            "ADMISSION_CONDITIONS_SATISFIED",
            model_loaded=model_loaded,
            loading_required=loading_required,
            active_tasks=active_tasks,
            active_reservations=active_reservations,
            evidence=observed_evidence,
            exclusivity_basis=exclusivity_basis,
            health=health_state,
            extra={
                "loading_permitted": bool(instance.allow_automatic_loading),
                "limitation": "Exclusivity is administrator-declared, not technically verified.",
            },
        )

    def _readiness_result(
        self,
        instance: InstanceConfig,
        model_id: str,
        readiness: str,
        available: bool,
        reason_code: str,
        *,
        model_loaded: bool,
        loading_required: bool,
        active_tasks: int = 0,
        active_reservations: int = 0,
        evidence: Evidence | None = None,
        exclusivity_basis: str | None = None,
        health: str = "UNKNOWN",
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        operating_mode = instance.operating_mode
        if evidence is None:
            now = self._utc_now()
            evidence = Evidence(
                observed_at=now,
                valid_until=now,
                source="Configuration and gateway state",
            )
        age_ms = max(
            0,
            int((self._utc_now() - evidence.observed_at).total_seconds() * 1000),
        )
        result = {
            "instance_id": instance.instance_id,
            "model_id": model_id,
            "health": health,
            "readiness": readiness,
            "available": available,
            "operating_mode": operating_mode,
            "exclusivity_basis": exclusivity_basis or (
                "ADMINISTRATOR_DECLARED"
                if operating_mode == "TRUSTED_EXCLUSIVE"
                else "UNVERIFIED"
            ),
            "model_loaded": model_loaded,
            "active_tasks": active_tasks,
            "active_reservations": active_reservations,
            "max_concurrent_tasks": instance.max_concurrent_tasks,
            "loading_required": loading_required,
            "loading_permitted": bool(
                operating_mode == "TRUSTED_EXCLUSIVE"
                and instance.allow_automatic_loading
            ),
            "reason_code": reason_code,
            "observed_at": evidence.observed_at.isoformat(),
            "valid_until": evidence.valid_until.isoformat(),
            "evidence_source": evidence.source,
            "evidence_age_ms": age_ms,
        }
        if extra:
            result.update(extra)
        return result

    def _active_reservation_count(self, instance_id: str) -> int:
        self._reclaim_expired_reserved(instance_id)
        return sum(
            1
            for reservation in self._reservations.values()
            if reservation.instance_id == instance_id
            and reservation.state in {
                ReservationState.RESERVED,
                ReservationState.ACTIVE,
                ReservationState.RECOVERY_REQUIRED,
            }
        )

    def _recovery_model_ids(self, instance_id: str) -> list[str]:
        model_ids = {
            reservation.model_id
            for reservation in self._reservations.values()
            if reservation.instance_id == instance_id
            and reservation.state == ReservationState.RECOVERY_REQUIRED
        }
        model_ids.update(
            self._inference_recovery_operations.get(instance_id, set())
        )
        model_ids.update(
            operation.model_id
            for operation in self._loading_results.values()
            if operation.instance_id == instance_id
            and operation.loading_attempted
            and operation.status
            in {
                LoadingOperationStatus.TIMED_OUT,
                LoadingOperationStatus.READINESS_UNKNOWN,
                LoadingOperationStatus.RECOVERY_REQUIRED,
            }
        )
        model_ids.update(
            operation.model_id
            for operation in self._unload_results.values()
            if operation.instance_id == instance_id
            and operation.unloading_attempted
            and operation.status
            in {
                LifecycleOperationStatus.TIMED_OUT,
                LifecycleOperationStatus.READINESS_UNKNOWN,
                LifecycleOperationStatus.RECOVERY_REQUIRED,
            }
        )
        return sorted(model_ids)

    def _reclaim_expired_reserved(self, instance_id: str) -> None:
        now = self._utc_now()
        for reservation in self._reservations.values():
            if (
                reservation.instance_id == instance_id
                and reservation.state == ReservationState.RESERVED
                and reservation.expires_at <= now
                and not self._reservation_has_unresolved_operation(
                    reservation.reservation_id
                )
            ):
                reservation.state = ReservationState.EXPIRED

    def _reservation_has_unresolved_operation(self, reservation_id: str) -> bool:
        unresolved_load_states = {
            LoadingOperationStatus.LOADING,
            LoadingOperationStatus.TIMED_OUT,
            LoadingOperationStatus.READINESS_UNKNOWN,
            LoadingOperationStatus.RECOVERY_REQUIRED,
        }
        if any(
            operation.reservation_id == reservation_id
            and (
                operation.status == LoadingOperationStatus.LOADING
                or (
                    operation.loading_attempted
                    and operation.status in unresolved_load_states
                )
            )
            for operation in self._loading_results.values()
        ):
            return True

        unresolved_unload_states = {
            LifecycleOperationStatus.UNLOADING,
            LifecycleOperationStatus.TIMED_OUT,
            LifecycleOperationStatus.READINESS_UNKNOWN,
            LifecycleOperationStatus.RECOVERY_REQUIRED,
        }
        unresolved_unload = any(
            operation.reservation_id == reservation_id
            and (
                operation.status == LifecycleOperationStatus.UNLOADING
                or (
                    operation.unloading_attempted
                    and operation.status in unresolved_unload_states
                )
            )
            for operation in self._unload_results.values()
        )
        reservation = self._reservations.get(reservation_id)
        unresolved_inference = bool(
            reservation is not None
            and (
                reservation.model_id
                in self._inference_operations.get(reservation.instance_id, set())
                or reservation.model_id
                in self._inference_recovery_operations.get(
                    reservation.instance_id,
                    set(),
                )
            )
        )
        return unresolved_unload or unresolved_inference

    def _mark_reservation_recovery_required(self, reservation: Reservation) -> None:
        if reservation.state != ReservationState.RECOVERY_REQUIRED:
            reservation.recovery_previous_state = reservation.state
            reservation.state = ReservationState.RECOVERY_REQUIRED

    def _restore_reservation_after_recovery(self, reservation_id: str) -> None:
        reservation = self._reservations.get(reservation_id)
        if (
            reservation is None
            or reservation.state != ReservationState.RECOVERY_REQUIRED
            or self._reservation_has_unresolved_operation(reservation_id)
        ):
            return

        previous_state = reservation.recovery_previous_state
        reservation.recovery_previous_state = None
        if previous_state == ReservationState.ACTIVE:
            reservation.state = ReservationState.ACTIVE
        elif reservation.expires_at > self._utc_now():
            reservation.state = ReservationState.RESERVED
        else:
            reservation.state = ReservationState.EXPIRED

    def _model_usage_counts(
        self,
        instance_id: str,
        model_id: str,
    ) -> tuple[int, int, int]:
        self._reclaim_expired_reserved(instance_id)
        matching_reservations = [
            reservation
            for reservation in self._reservations.values()
            if reservation.instance_id == instance_id
            and reservation.model_id == model_id
            and reservation.state
            in {
                ReservationState.RESERVED,
                ReservationState.ACTIVE,
                ReservationState.RECOVERY_REQUIRED,
            }
        ]
        active_tasks = sum(
            reservation.state == ReservationState.ACTIVE
            for reservation in matching_reservations
        ) + int(model_id in self._inference_operations.get(instance_id, set()))

        unresolved = {
            ("loading", operation.model_id)
            for operation in self._loading_results.values()
            if operation.instance_id == instance_id
            and operation.model_id == model_id
            and (
                operation.status == LoadingOperationStatus.LOADING
                or (
                    operation.loading_attempted
                    and operation.status
                    in {
                        LoadingOperationStatus.TIMED_OUT,
                        LoadingOperationStatus.READINESS_UNKNOWN,
                        LoadingOperationStatus.RECOVERY_REQUIRED,
                    }
                )
            )
        }
        if model_id in self._loading_operations.get(instance_id, set()):
            unresolved.add(("loading-active", model_id))
        if model_id in self._unloading_operations.get(instance_id, set()):
            unresolved.add(("unloading-active", model_id))
        unresolved.update(
            ("unloading", operation.model_id)
            for operation in self._unload_results.values()
            if operation.instance_id == instance_id
            and operation.model_id == model_id
            and (
                operation.status == LifecycleOperationStatus.UNLOADING
                or (
                    operation.unloading_attempted
                    and operation.status
                    in {
                        LifecycleOperationStatus.TIMED_OUT,
                        LifecycleOperationStatus.READINESS_UNKNOWN,
                        LifecycleOperationStatus.RECOVERY_REQUIRED,
                    }
                )
            )
        )
        if model_id in self._inference_recovery_operations.get(instance_id, set()):
            unresolved.add(("inference", model_id))
        return active_tasks, len(matching_reservations), len(unresolved)

    def _lifecycle_state(
        self,
        model: dict[str, Any] | None,
        active_tasks: int,
        reservation_count: int,
        unresolved_operation_count: int,
    ) -> ModelLifecycleState:
        if model is None or model.get("state") in {
            ModelState.UNAVAILABLE,
            ModelState.ERROR,
        }:
            return ModelLifecycleState.UNAVAILABLE
        model_state = model.get("state")
        if model_state == ModelState.UNKNOWN:
            return ModelLifecycleState.RECOVERY_REQUIRED
        if model_state == ModelState.LOADING:
            return ModelLifecycleState.LOADING
        if model_state == ModelState.UNLOADING:
            return ModelLifecycleState.UNLOADING
        if model_state == ModelState.LOADED:
            if unresolved_operation_count:
                return ModelLifecycleState.RECOVERY_REQUIRED
            if active_tasks:
                return ModelLifecycleState.LOADED_ACTIVE
            if reservation_count:
                return ModelLifecycleState.LOADED_RESERVED
            return ModelLifecycleState.LOADED_IDLE
        return ModelLifecycleState.INSTALLED

    def _idle_assessment(
        self,
        instance: InstanceConfig,
        model_id: str,
        model: dict[str, Any] | None,
    ) -> dict[str, Any]:
        active_tasks, reservation_count, unresolved_count = self._model_usage_counts(
            instance.instance_id,
            model_id,
        )
        state = self._lifecycle_state(
            model,
            active_tasks,
            reservation_count,
            unresolved_count,
        )
        policy_permits_unload = (
            instance.operating_mode == "TRUSTED_EXCLUSIVE"
            and instance.model_lifecycle_policy
            == ModelLifecyclePolicy.MANAGED_IDLE_EVICTION
            and instance.allow_automatic_unloading
        )
        if model is None:
            eligible = False
            reason = "MODEL_NOT_FOUND"
        elif model.get("state") != ModelState.LOADED:
            eligible = False
            reason = {
                ModelState.UNLOADING: "MODEL_UNLOADING",
                ModelState.UNKNOWN: "MODEL_STATE_UNKNOWN",
            }.get(model.get("state"), "MODEL_NOT_LOADED")
        elif unresolved_count:
            eligible = False
            reason = "RECOVERY_REQUIRED"
        elif active_tasks or reservation_count:
            eligible = False
            reason = "MODEL_IN_USE"
        elif not policy_permits_unload:
            eligible = False
            reason = "LIFECYCLE_POLICY_RETAINS_LOADED"
        else:
            eligible = True
            reason = "IDLE_MODEL_ELIGIBLE"
        return {
            "instance_id": instance.instance_id,
            "model_id": model_id,
            "loaded": bool(model and model.get("state") == ModelState.LOADED),
            "gateway_workload_state": state.value,
            "active_workload_count": active_tasks,
            "reservation_count": reservation_count,
            "unresolved_operation_count": unresolved_count,
            "idle_eligibility": eligible,
            "eligibility": "ELIGIBLE" if eligible else (
                "UNKNOWN"
                if reason in {"RECOVERY_REQUIRED", "MODEL_STATE_UNKNOWN"}
                else "BLOCKED"
            ),
            "reason_code": reason,
            "evidence_timestamp": self._utc_now().isoformat(),
            "model_lifecycle_policy": instance.model_lifecycle_policy.value,
        }

    async def idle_model_eligibility(
        self,
        instance_id: str,
        model_id: str,
    ) -> dict[str, Any]:
        instance = self.registry.get(instance_id)
        if instance is None:
            return self._structured_error(
                "INSTANCE_NOT_FOUND",
                "Instance is not configured.",
                instance_id,
                model_id,
            )
        if not instance.enabled:
            return self._structured_error(
                "INSTANCE_DISABLED",
                "The configured instance is disabled.",
                instance_id,
                model_id,
            )

        health = await self.health_adapter.check(instance)
        inventory = await self.inventory_adapter.list_models(instance)
        models = inventory.get("models")
        if health.state.value != "ONLINE":
            result = self._idle_assessment(instance, model_id, None)
            result.update(
                eligibility="UNKNOWN",
                idle_eligibility=False,
                reason_code="INSTANCE_OFFLINE",
            )
            return result
        if "error" in inventory or not isinstance(models, list):
            result = self._idle_assessment(instance, model_id, None)
            result.update(
                eligibility="UNKNOWN",
                idle_eligibility=False,
                reason_code="MODEL_INVENTORY_UNKNOWN",
            )
            return result

        model = next(
            (
                item
                for item in models
                if isinstance(item, dict) and item.get("model_id") == model_id
            ),
            None,
        )
        result = self._idle_assessment(instance, model_id, model)
        if instance.operating_mode != "TRUSTED_EXCLUSIVE":
            result.update(
                eligibility="BLOCKED",
                idle_eligibility=False,
                reason_code="SHARED_INSTANCE_UNVERIFIED",
            )
        return result

    def _unload_response(self, operation: UnloadOperation) -> dict[str, Any]:
        return {
            "instance_id": operation.instance_id,
            "model_id": operation.model_id,
            "reservation_id": operation.reservation_id,
            "operation_status": operation.status.value,
            "unloading_attempted": operation.unloading_attempted,
            "unloading_completed": operation.unloading_completed,
            "operation_start_timestamp": operation.started_at.isoformat(),
            "operation_completion_timestamp": (
                operation.completed_at.isoformat()
                if operation.completed_at is not None
                else None
            ),
            "elapsed_seconds": max(
                0.0,
                (
                    (operation.completed_at or self._utc_now())
                    - operation.started_at
                ).total_seconds(),
            ),
            "api_endpoint": operation.endpoint,
            "reason_code": operation.reason_code,
            "diagnostic": operation.diagnostic,
            "loaded_models_before": operation.loaded_models_before,
            "loaded_models_after": operation.loaded_models_after,
        }

    async def _reconcile_unload_operation(
        self,
        instance: InstanceConfig,
        operation: UnloadOperation,
    ) -> UnloadOperation:
        loaded_ids, _ = await self.loading_adapter.v1_loaded_ids(
            instance,
            instance.connection_timeout_seconds,
            self._loading_headers(instance),
        )
        if loaded_ids is None:
            operation.status = LifecycleOperationStatus.RECOVERY_REQUIRED
            operation.reason_code = "READINESS_UNKNOWN"
            operation.diagnostic = "Runtime reconciliation could not establish unload state."
            return operation

        operation.loaded_models_after = loaded_ids
        if operation.model_id not in loaded_ids:
            operation.status = LifecycleOperationStatus.UNLOADED
            operation.unloading_completed = True
            operation.completed_at = operation.completed_at or self._utc_now()
            operation.reason_code = "MODEL_UNLOADED"
            operation.diagnostic = "Runtime inventory confirmed the model is unloaded."
            self._unloading_operations.setdefault(operation.instance_id, set()).discard(
                operation.model_id
            )
            self._restore_reservation_after_recovery(operation.reservation_id)
            return operation

        inventory = await self.inventory_adapter.list_models(instance)
        model_state = next(
            (
                model.get("state")
                for model in inventory.get("models", [])
                if model.get("model_id") == operation.model_id
            ),
            None,
        )
        if model_state != ModelState.UNLOADING:
            operation.status = LifecycleOperationStatus.RECOVERY_REQUIRED
            operation.reason_code = "UNLOAD_OUTCOME_UNCERTAIN"
            operation.diagnostic = (
                "The model remains loaded after an uncertain unload request; "
                "no retry was sent."
            )
        return operation

    async def unload_idle_model(
        self,
        instance_id: str,
        model_id: str,
        reservation_id: str,
        owner_credential: str,
        unloading_timeout_seconds: float = 300.0,
    ) -> dict[str, Any]:
        instance = self.registry.get(instance_id)
        reservation = self._reservations.get(reservation_id)
        if instance is None:
            return self._structured_error(
                "INSTANCE_NOT_FOUND",
                "Instance is not configured.",
                instance_id,
                model_id,
            )
        if reservation is None:
            return self._structured_error(
                "RESERVATION_NOT_FOUND",
                "Reservation is unknown.",
                instance_id,
                model_id,
            )
        if reservation.owner_credential != owner_credential:
            return self._structured_error(
                "RESERVATION_OWNER_MISMATCH",
                "Owner credential does not match the reservation.",
                instance_id,
                model_id,
            )
        result_key = (reservation_id, model_id)
        existing = self._unload_results.get(result_key)
        if existing is not None:
            if existing.status in {
                LifecycleOperationStatus.TIMED_OUT,
                LifecycleOperationStatus.READINESS_UNKNOWN,
                LifecycleOperationStatus.RECOVERY_REQUIRED,
            } and existing.unloading_attempted:
                try:
                    existing = await self._reconcile_unload_operation(
                        instance,
                        existing,
                    )
                except (httpx.HTTPError, ValueError):
                    existing.status = LifecycleOperationStatus.RECOVERY_REQUIRED
                    existing.reason_code = "READINESS_UNKNOWN"
                    existing.diagnostic = (
                        "Runtime reconciliation failed; no unload retry was sent."
                    )
            return self._unload_response(existing)
        if reservation.state == ReservationState.RECOVERY_REQUIRED:
            return self._structured_error(
                "RECOVERY_REQUIRED",
                "Reservation is protecting an unresolved lifecycle operation.",
                instance_id,
                model_id,
            )
        if reservation.instance_id != instance_id:
            return self._structured_error(
                "RESERVATION_CONFLICT",
                "Reservation belongs to a different instance.",
                instance_id,
                model_id,
            )
        if reservation.state not in {
            ReservationState.RESERVED,
            ReservationState.ACTIVE,
        }:
            return self._structured_error(
                "RESERVATION_EXPIRED",
                "Reservation is not valid for lifecycle management.",
                instance_id,
                model_id,
            )
        if (
            reservation.state == ReservationState.RESERVED
            and reservation.expires_at <= self._utc_now()
        ):
            reservation.state = ReservationState.EXPIRED
            return self._structured_error(
                "RESERVATION_EXPIRED",
                "Reservation lease expired before unloading.",
                instance_id,
                model_id,
            )
        if unloading_timeout_seconds <= 0 or unloading_timeout_seconds > 3600:
            return self._structured_error(
                "RESERVATION_CONFLICT",
                "Unloading timeout is outside the authorised range.",
                instance_id,
                model_id,
            )
        if (
            not instance.enabled
            or instance.operating_mode != "TRUSTED_EXCLUSIVE"
            or instance.model_lifecycle_policy
            != ModelLifecyclePolicy.MANAGED_IDLE_EVICTION
            or not instance.allow_automatic_unloading
        ):
            return {
                "instance_id": instance_id,
                "model_id": model_id,
                "reservation_id": reservation_id,
                "operation_status": LifecycleOperationStatus.BLOCKED.value,
                "unloading_attempted": False,
                "unloading_completed": False,
                "api_endpoint": "/api/v1/models/unload",
                "reason_code": "LIFECYCLE_POLICY_RETAINS_LOADED",
                "diagnostic": (
                    "Idle-model unloading requires TRUSTED_EXCLUSIVE, "
                    "MANAGED_IDLE_EVICTION, and automatic unloading to be enabled."
                ),
            }

        eligibility = await self.idle_model_eligibility(instance_id, model_id)
        if (
            eligibility.get("gateway_workload_state")
            == ModelLifecycleState.INSTALLED.value
        ):
            now = self._utc_now()
            operation = UnloadOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=LifecycleOperationStatus.ALREADY_UNLOADED,
                started_at=now,
                completed_at=now,
                unloading_attempted=False,
                unloading_completed=True,
                endpoint="/api/v1/models/unload",
                reason_code="MODEL_ALREADY_UNLOADED",
                diagnostic="The selected model is already unloaded; no request was sent.",
            )
            self._unload_results[result_key] = operation
            return self._unload_response(operation)
        if eligibility.get("eligibility") != "ELIGIBLE":
            now = self._utc_now()
            operation = UnloadOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=(
                    LifecycleOperationStatus.READINESS_UNKNOWN
                    if eligibility.get("eligibility") == "UNKNOWN"
                    else LifecycleOperationStatus.BLOCKED
                ),
                started_at=now,
                completed_at=now,
                unloading_attempted=False,
                unloading_completed=False,
                endpoint="/api/v1/models/unload",
                reason_code=eligibility.get("reason_code", "MODEL_LOAD_BLOCKED"),
                diagnostic="Idle-model eligibility did not permit unloading.",
            )
            self._unload_results[result_key] = operation
            return self._unload_response(operation)

        try:
            headers = self._loading_headers(instance)
            loaded_before, _ = await self.loading_adapter.v1_loaded_ids(
                instance,
                min(unloading_timeout_seconds, instance.connection_timeout_seconds),
                headers,
            )
        except ValueError:
            now = self._utc_now()
            operation = UnloadOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=LifecycleOperationStatus.BLOCKED,
                started_at=now,
                completed_at=now,
                unloading_attempted=False,
                unloading_completed=False,
                endpoint="/api/v1/models/unload",
                reason_code="CREDENTIAL_MISSING",
                diagnostic="Configured credential is unavailable; no unload was sent.",
            )
            self._unload_results[result_key] = operation
            return self._unload_response(operation)
        except httpx.HTTPError:
            loaded_before = None
            headers = {}
        if loaded_before is None:
            now = self._utc_now()
            operation = UnloadOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=LifecycleOperationStatus.READINESS_UNKNOWN,
                started_at=now,
                completed_at=now,
                unloading_attempted=False,
                unloading_completed=False,
                endpoint="/api/v1/models/unload",
                reason_code="READINESS_UNKNOWN",
                diagnostic="Loaded-model inventory could not be established; no unload was sent.",
            )
            self._unload_results[result_key] = operation
            return self._unload_response(operation)
        if model_id not in loaded_before:
            now = self._utc_now()
            operation = UnloadOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=LifecycleOperationStatus.ALREADY_UNLOADED,
                started_at=now,
                completed_at=now,
                unloading_attempted=False,
                unloading_completed=True,
                endpoint="/api/v1/models/unload",
                reason_code="MODEL_ALREADY_UNLOADED",
                diagnostic="The selected model is already unloaded; no request was sent.",
                loaded_models_before=loaded_before,
                loaded_models_after=loaded_before,
            )
            self._unload_results[result_key] = operation
            return self._unload_response(operation)

        lock = self._locks.setdefault(instance_id, asyncio.Lock())
        async with lock:
            existing = self._unload_results.get(result_key)
            if existing is not None:
                return self._unload_response(existing)
            if reservation.state == ReservationState.RECOVERY_REQUIRED:
                return self._structured_error(
                    "RECOVERY_REQUIRED",
                    "Reservation is protecting an unresolved lifecycle operation.",
                    instance_id,
                    model_id,
                )
            if (
                reservation.state == ReservationState.RESERVED
                and reservation.expires_at <= self._utc_now()
            ):
                reservation.state = ReservationState.EXPIRED
            if reservation.state not in {
                ReservationState.RESERVED,
                ReservationState.ACTIVE,
            }:
                return self._structured_error(
                    "RESERVATION_EXPIRED",
                    "Reservation is no longer valid for lifecycle management.",
                    instance_id,
                    model_id,
                )
            current = self._idle_assessment(
                instance,
                model_id,
                {"state": ModelState.LOADED},
            )
            if (
                not current["idle_eligibility"]
                or self._loading_operations.get(instance_id)
                or self._unloading_operations.get(instance_id)
            ):
                now = self._utc_now()
                operation = UnloadOperation(
                    instance_id=instance_id,
                    model_id=model_id,
                    reservation_id=reservation_id,
                    status=LifecycleOperationStatus.BLOCKED,
                    started_at=now,
                    completed_at=now,
                    unloading_attempted=False,
                    unloading_completed=False,
                    endpoint="/api/v1/models/unload",
                    reason_code=current["reason_code"],
                    diagnostic="Lifecycle state changed before the unload could be claimed.",
                    loaded_models_before=loaded_before,
                )
                self._unload_results[result_key] = operation
                return self._unload_response(operation)
            operation = UnloadOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=LifecycleOperationStatus.UNLOADING,
                started_at=self._utc_now(),
                completed_at=None,
                unloading_attempted=False,
                unloading_completed=False,
                endpoint="/api/v1/models/unload",
                reason_code="MODEL_UNLOADING",
                diagnostic="The controlled unload operation has started.",
                loaded_models_before=loaded_before,
            )
            self._unload_results[result_key] = operation
            self._unloading_operations.setdefault(instance_id, set()).add(model_id)

        operation.unloading_attempted = True
        try:
            response = await asyncio.wait_for(
                self.loading_adapter.post_unload(
                    instance,
                    model_id,
                    unloading_timeout_seconds,
                    headers,
                ),
                timeout=unloading_timeout_seconds,
            )
        except (TimeoutError, httpx.TimeoutException):
            operation.status = LifecycleOperationStatus.TIMED_OUT
            operation.completed_at = self._utc_now()
            operation.reason_code = "UNLOAD_TIMEOUT"
            operation.diagnostic = (
                "Unload request timed out; runtime state reconciliation is required."
            )
            self._mark_reservation_recovery_required(reservation)
            return self._unload_response(operation)
        except httpx.HTTPError as exc:
            operation.status = LifecycleOperationStatus.RECOVERY_REQUIRED
            operation.completed_at = self._utc_now()
            operation.reason_code = "UNLOAD_OUTCOME_UNCERTAIN"
            operation.diagnostic = (
                f"Unload request failed with {type(exc).__name__}; "
                "runtime reconciliation is required."
            )
            self._mark_reservation_recovery_required(reservation)
            return self._unload_response(operation)

        if response.status_code in {401, 403}:
            operation.status = LifecycleOperationStatus.BLOCKED
            operation.reason_code = "AUTHENTICATION_FAILED"
            operation.diagnostic = "The unloading API rejected authentication."
            self._unloading_operations.setdefault(instance_id, set()).discard(model_id)
            operation.completed_at = self._utc_now()
            return self._unload_response(operation)
        if response.status_code < 200 or response.status_code >= 300:
            operation.status = (
                LifecycleOperationStatus.RECOVERY_REQUIRED
                if response.status_code >= 500 or response.status_code in {408, 429}
                else LifecycleOperationStatus.FAILED
            )
            operation.reason_code = "MODEL_UNLOAD_FAILED"
            operation.diagnostic = (
                f"The unloading API returned HTTP {response.status_code}."
            )
            operation.completed_at = self._utc_now()
            if operation.status == LifecycleOperationStatus.RECOVERY_REQUIRED:
                self._mark_reservation_recovery_required(reservation)
            else:
                self._unloading_operations.setdefault(instance_id, set()).discard(model_id)
            return self._unload_response(operation)
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not isinstance(payload, dict) or payload.get("instance_id") != model_id:
            operation.status = LifecycleOperationStatus.RECOVERY_REQUIRED
            operation.completed_at = self._utc_now()
            operation.reason_code = "UNLOAD_OUTCOME_UNCERTAIN"
            operation.diagnostic = (
                "The unloading API response did not confirm the requested model."
            )
            self._mark_reservation_recovery_required(reservation)
            return self._unload_response(operation)

        try:
            await asyncio.wait_for(
                self.loading_adapter.confirm_v1_unloaded(
                    instance,
                    model_id,
                    unloading_timeout_seconds,
                    headers,
                ),
                timeout=unloading_timeout_seconds,
            )
            loaded_after, _ = await self.loading_adapter.v1_loaded_ids(
                instance,
                instance.connection_timeout_seconds,
                headers,
            )
        except (TimeoutError, httpx.HTTPError):
            loaded_after = None
        operation.loaded_models_after = loaded_after
        operation.completed_at = self._utc_now()
        if loaded_after is None or model_id in loaded_after:
            operation.status = LifecycleOperationStatus.RECOVERY_REQUIRED
            operation.reason_code = "READINESS_UNKNOWN"
            operation.diagnostic = (
                "The unload response succeeded but inventory did not confirm "
                "that the model was unloaded."
            )
            self._mark_reservation_recovery_required(reservation)
        else:
            operation.status = LifecycleOperationStatus.UNLOADED
            operation.unloading_completed = True
            operation.reason_code = "MODEL_UNLOADED"
            operation.diagnostic = "Runtime inventory confirmed the model is unloaded."
            self._unloading_operations.setdefault(instance_id, set()).discard(model_id)
        return self._unload_response(operation)

    async def reserve_instance(
        self,
        instance_id: str,
        model_id: str,
        task_id: str,
        lease_seconds: float,
        *,
        require_new: bool = False,
    ) -> dict[str, Any]:
        instance = self.registry.get(instance_id)
        if instance is None:
            return self._structured_error(
                "INSTANCE_NOT_FOUND",
                "Instance is not configured.",
                instance_id,
                model_id,
                task_id,
            )
        if not instance.enabled:
            return self._structured_error(
                "INSTANCE_DISABLED",
                "The configured instance is disabled.",
                instance_id,
                model_id,
                task_id,
            )
        if lease_seconds <= 0 or lease_seconds > MAX_LEASE_SECONDS:
            return self._structured_error(
                "RESERVATION_CONFLICT",
                "Lease duration is outside the authorised range.",
                instance_id,
                model_id,
                task_id,
            )

        lock = self._locks.setdefault(instance_id, asyncio.Lock())
        async with lock:
            existing_id = self._task_reservations.get(task_id)
            if existing_id:
                existing = self._reservations[existing_id]
                if (
                    existing.instance_id == instance_id
                    and existing.model_id == model_id
                    and existing.state in {
                        ReservationState.RESERVED,
                        ReservationState.ACTIVE,
                    }
                ):
                    if require_new:
                        return self._structured_error(
                            "RESERVATION_CONFLICT",
                            "Task ID already has an existing reservation.",
                            instance_id,
                            model_id,
                            task_id,
                        )
                    return self._reservation_response(existing)
                return self._structured_error(
                    "RESERVATION_CONFLICT",
                    "Task ID is already associated with a conflicting reservation.",
                    instance_id,
                    model_id,
                    task_id,
                )

        readiness = await self.instance_readiness(instance_id, model_id)
        fresh, evidence = self._evidence_is_fresh(instance_id)
        if not fresh or evidence is None:
            return self._structured_error(
                "READINESS_STALE",
                "Readiness evidence is stale or unavailable.",
                instance_id,
                model_id,
                task_id,
            )
        if not readiness["available"]:
            return self._structured_error(
                readiness["reason_code"],
                "The instance cannot accept a workload reservation.",
                instance_id,
                model_id,
                task_id,
                evidence,
            )

        async with lock:
            existing_id = self._task_reservations.get(task_id)
            if existing_id:
                existing = self._reservations[existing_id]
                if (
                    existing.instance_id == instance_id
                    and existing.model_id == model_id
                    and existing.state in {
                        ReservationState.RESERVED,
                        ReservationState.ACTIVE,
                    }
                ):
                    if require_new:
                        return self._structured_error(
                            "RESERVATION_CONFLICT",
                            "Task ID already has an existing reservation.",
                            instance_id,
                            model_id,
                            task_id,
                        )
                    return self._reservation_response(existing)
                return self._structured_error(
                    "RESERVATION_CONFLICT",
                    "Task ID is already associated with a conflicting reservation.",
                    instance_id,
                    model_id,
                    task_id,
                )
            if self._loading_operations.get(instance_id):
                return self._structured_error(
                    "MODEL_LOADING",
                    "A model lifecycle operation started while reservation readiness was being checked.",
                    instance_id,
                    model_id,
                    task_id,
                    evidence,
                )
            if self._unloading_operations.get(instance_id):
                return self._structured_error(
                    "MODEL_UNLOADING",
                    "A model lifecycle operation started while reservation readiness was being checked.",
                    instance_id,
                    model_id,
                    task_id,
                    evidence,
                )
            if self._active_reservation_count(instance_id) >= instance.max_concurrent_tasks:
                return self._structured_error(
                    "INSTANCE_BUSY",
                    "The instance capacity is exhausted.",
                    instance_id,
                    model_id,
                    task_id,
                    evidence,
                )

            now = self._utc_now()
            reservation = Reservation(
                reservation_id=secrets.token_urlsafe(18),
                instance_id=instance_id,
                model_id=model_id,
                task_id=task_id,
                state=ReservationState.RESERVED,
                owner_credential=secrets.token_urlsafe(32),
                created_at=now,
                expires_at=now + timedelta(seconds=lease_seconds),
                evidence=evidence,
            )
            self._reservations[reservation.reservation_id] = reservation
            self._task_reservations[task_id] = reservation.reservation_id
            return self._reservation_response(reservation)

    def _reservation_response(self, reservation: Reservation) -> dict[str, Any]:
        return {
            "reservation_id": reservation.reservation_id,
            "instance_id": reservation.instance_id,
            "model_id": reservation.model_id,
            "task_id": reservation.task_id,
            "reservation_state": reservation.state.value,
            "creation_timestamp": reservation.created_at.isoformat(),
            "lease_expiration_timestamp": reservation.expires_at.isoformat(),
            "admission_evidence": {
                "evidence_source": reservation.evidence.source,
                "observed_at": reservation.evidence.observed_at.isoformat(),
                "valid_until": reservation.evidence.valid_until.isoformat(),
            },
            "owner_credential": reservation.owner_credential,
            "reason_code": "RESERVATION_GRANTED",
        }

    def reservation_for_task(self, task_id: str) -> dict[str, Any]:
        reservation_id = self._task_reservations.get(task_id)
        reservation = (
            self._reservations.get(reservation_id)
            if reservation_id is not None
            else None
        )
        if reservation is None:
            return self._structured_error(
                "RESERVATION_NOT_FOUND",
                "No reservation is associated with the task ID.",
                "",
                "",
                task_id,
            )
        return self._reservation_response(reservation)

    def validate_reservation(
        self,
        reservation_id: str,
        owner_credential: str,
        instance_id: str,
        model_id: str,
        task_id: str,
    ) -> dict[str, Any]:
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            return self._structured_error(
                "RESERVATION_NOT_FOUND",
                "Reservation is unknown.",
                instance_id,
                model_id,
                task_id,
            )
        if reservation.owner_credential != owner_credential:
            return self._structured_error(
                "RESERVATION_OWNER_MISMATCH",
                "Owner credential does not match the reservation.",
                instance_id,
                model_id,
                task_id,
            )
        if (
            reservation.instance_id != instance_id
            or reservation.model_id != model_id
            or reservation.task_id != task_id
        ):
            return self._structured_error(
                "RESERVATION_CONFLICT",
                "Reservation does not match the selected instance, model and task.",
                instance_id,
                model_id,
                task_id,
            )
        if reservation.state == ReservationState.RECOVERY_REQUIRED:
            return self._structured_error(
                "RECOVERY_REQUIRED",
                "Reservation protects an unresolved operation.",
                instance_id,
                model_id,
                task_id,
            )
        if reservation.state not in {
            ReservationState.RESERVED,
            ReservationState.ACTIVE,
        }:
            return self._structured_error(
                "RESERVATION_EXPIRED",
                "Reservation is no longer valid.",
                instance_id,
                model_id,
                task_id,
            )
        if (
            reservation.state == ReservationState.RESERVED
            and reservation.expires_at <= self._utc_now()
        ):
            reservation.state = ReservationState.EXPIRED
            return self._structured_error(
                "RESERVATION_EXPIRED",
                "Reservation lease expired before task execution.",
                instance_id,
                model_id,
                task_id,
            )
        return self._reservation_response(reservation)

    async def renew_reservation(
        self,
        reservation_id: str,
        owner_credential: str,
        requested_extension: float,
    ) -> dict[str, Any]:
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            return self._structured_error(
                "RESERVATION_NOT_FOUND",
                "Reservation is unknown.",
                "",
                "",
                "",
            )
        if reservation.owner_credential != owner_credential:
            return self._structured_error(
                "RESERVATION_OWNER_MISMATCH",
                "Owner credential does not match the reservation.",
                reservation.instance_id,
                reservation.model_id,
                reservation.task_id,
            )
        if reservation.state not in {
            ReservationState.RESERVED,
            ReservationState.ACTIVE,
        }:
            return self._structured_error(
                "RESERVATION_EXPIRED",
                "Only RESERVED or ACTIVE reservations can be renewed.",
                reservation.instance_id,
                reservation.model_id,
                reservation.task_id,
            )
        if requested_extension <= 0 or requested_extension > MAX_LEASE_SECONDS:
            return self._structured_error(
                "RESERVATION_CONFLICT",
                "Requested extension is outside the authorised range.",
                reservation.instance_id,
                reservation.model_id,
                reservation.task_id,
            )

        lock = self._locks.setdefault(reservation.instance_id, asyncio.Lock())
        async with lock:
            if reservation.last_renewal_extension == requested_extension:
                return self._reservation_response(reservation)
            reservation.expires_at = (
                max(reservation.expires_at, self._utc_now())
                + timedelta(seconds=requested_extension)
            )
            reservation.expires_at = min(reservation.expires_at, reservation.created_at + timedelta(seconds=MAX_LEASE_SECONDS))
            reservation.last_renewal_extension = requested_extension
            return self._reservation_response(reservation)

    async def release_reservation(
        self,
        reservation_id: str,
        owner_credential: str,
    ) -> dict[str, Any]:
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            return self._structured_error(
                "RESERVATION_NOT_FOUND",
                "Reservation is unknown.",
                "",
                "",
                "",
            )
        if reservation.owner_credential != owner_credential:
            return self._structured_error(
                "RESERVATION_OWNER_MISMATCH",
                "Owner credential does not match the reservation.",
                reservation.instance_id,
                reservation.model_id,
                reservation.task_id,
            )
        lock = self._locks.setdefault(reservation.instance_id, asyncio.Lock())
        async with lock:
            if reservation.state == ReservationState.RELEASED:
                return self._reservation_response(reservation)
            if reservation.state == ReservationState.EXPIRED:
                return self._reservation_response(reservation)
            if self._reservation_has_unresolved_operation(reservation_id):
                self._mark_reservation_recovery_required(reservation)
                return self._structured_error(
                    "RECOVERY_REQUIRED",
                    "Reservation protects an unresolved lifecycle or inference operation.",
                    reservation.instance_id,
                    reservation.model_id,
                    reservation.task_id,
                )
            reservation.state = ReservationState.RELEASED
            return self._reservation_response(reservation)

    def activate_reservation(
        self,
        reservation_id: str,
        owner_credential: str,
    ) -> dict[str, Any]:
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            return self._structured_error(
                "RESERVATION_NOT_FOUND",
                "Reservation is unknown.",
                "",
                "",
                "",
            )
        if reservation.owner_credential != owner_credential:
            return self._structured_error(
                "RESERVATION_OWNER_MISMATCH",
                "Owner credential does not match the reservation.",
                reservation.instance_id,
                reservation.model_id,
                reservation.task_id,
            )
        if reservation.state != ReservationState.RESERVED:
            return self._structured_error(
                "RESERVATION_CONFLICT",
                "Only a RESERVED reservation can become ACTIVE.",
                reservation.instance_id,
                reservation.model_id,
                reservation.task_id,
            )
        if reservation.expires_at <= self._utc_now():
            reservation.state = ReservationState.EXPIRED
            return self._structured_error(
                "RESERVATION_EXPIRED",
                "Reservation lease expired before activation.",
                reservation.instance_id,
                reservation.model_id,
                reservation.task_id,
            )
        if (
            reservation.model_id
            in self._unloading_operations.get(reservation.instance_id, set())
        ):
            return self._structured_error(
                "MODEL_UNLOADING",
                "A lifecycle operation is unloading the reserved model.",
                reservation.instance_id,
                reservation.model_id,
                reservation.task_id,
            )
        reservation.state = ReservationState.ACTIVE
        return self._reservation_response(reservation)

    def mark_reservation_recovery_required(
        self,
        reservation_id: str,
        owner_credential: str,
    ) -> dict[str, Any]:
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            return self._structured_error(
                "RESERVATION_NOT_FOUND",
                "Reservation is unknown.",
                "",
                "",
            )
        if reservation.owner_credential != owner_credential:
            return self._structured_error(
                "RESERVATION_OWNER_MISMATCH",
                "Owner credential does not match the reservation.",
                reservation.instance_id,
                reservation.model_id,
                reservation.task_id,
            )
        if reservation.state not in {
            ReservationState.RESERVED,
            ReservationState.ACTIVE,
            ReservationState.RECOVERY_REQUIRED,
        }:
            return self._structured_error(
                "RESERVATION_CONFLICT",
                "Only an active or unresolved reservation can require recovery.",
                reservation.instance_id,
                reservation.model_id,
                reservation.task_id,
            )
        self._mark_reservation_recovery_required(reservation)
        return self._reservation_response(reservation)

    def authorization_headers(self, instance: InstanceConfig) -> dict[str, str]:
        try:
            return authentication_headers(instance)
        except MissingInstanceCredentialError:
            raise ValueError("CREDENTIAL_MISSING") from None

    def _loading_headers(self, instance: InstanceConfig) -> dict[str, str]:
        return self.authorization_headers(instance)

    def loading_operation_status(
        self,
        reservation_id: str,
        model_id: str,
    ) -> dict[str, Any] | None:
        operation = self._loading_results.get((reservation_id, model_id))
        return self._loading_response(operation) if operation is not None else None

    def _loading_response(self, operation: LoadingOperation) -> dict[str, Any]:
        completed_at = (
            operation.completed_at.isoformat()
            if operation.completed_at is not None
            else None
        )
        return {
            "instance_id": operation.instance_id,
            "model_id": operation.model_id,
            "reservation_id": operation.reservation_id,
            "operation_status": operation.status.value,
            "already_loaded": operation.status == LoadingOperationStatus.ALREADY_LOADED,
            "loading_attempted": operation.loading_attempted,
            "loading_succeeded": operation.loading_succeeded,
            "readiness_confirmed": operation.readiness_confirmed,
            "loading_start_timestamp": operation.started_at.isoformat(),
            "loading_completion_timestamp": completed_at,
            "elapsed_loading_seconds": max(
                0.0,
                (
                    (operation.completed_at or datetime.now(UTC))
                    - operation.started_at
                ).total_seconds(),
            ),
            "api_endpoint": operation.endpoint,
            "api_version": "LM Studio REST v1",
            "http_status": operation.http_status,
            "resource_evidence": self._resource_evidence.get(
                operation.instance_id,
                "UNKNOWN",
            ),
            "resource_assessment": (
                "SUFFICIENT"
                if self._resource_evidence.get(operation.instance_id, "UNKNOWN") == "SUFFICIENT"
                else (
                    "INSUFFICIENT"
                    if self._resource_evidence.get(operation.instance_id, "UNKNOWN") == "INSUFFICIENT"
                    else "OPERATOR_PROVISIONED_UNVERIFIED"
                )
            ),
            "loaded_models_before": operation.loaded_models_before,
            "loaded_models_after": operation.loaded_models_after,
            "unexpected_model_disappearance": operation.unexpected_model_disappearance,
            "gateway_unloaded_models": operation.gateway_unloaded_models or [],
            "runtime_evicted_models": operation.runtime_evicted_models or [],
            "protected_model_disappearance": operation.protected_model_disappearance,
            "protected_models_disappeared": (
                operation.protected_models_disappeared or []
            ),
            "unexpected_models_disappeared": (
                operation.unexpected_models_disappeared or []
            ),
            "reason_code": operation.reason_code,
            "diagnostic": operation.diagnostic,
        }

    async def _add_loading_diagnostics(
        self,
        result: dict[str, Any],
    ) -> dict[str, Any]:
        if not isinstance(result.get("operation_status"), str):
            return result

        instance_id = result.get("instance_id")
        instance = self.registry.get(instance_id) if isinstance(instance_id, str) else None
        if instance is None:
            health = "UNKNOWN"
            readiness = "UNKNOWN"
            accepting_new_work = False
            admission_reason = "INSTANCE_NOT_FOUND"
        else:
            health = (await self.health_adapter.check(instance)).state.value
            readiness, accepting_new_work, admission_reason = (
                self._instance_admission_status(instance, health)
            )

        status = result["operation_status"]
        attempted = result.get("loading_attempted") is True
        reconciliation_required = status in {
            LoadingOperationStatus.LOADING.value,
            LoadingOperationStatus.TIMED_OUT.value,
            LoadingOperationStatus.RECOVERY_REQUIRED.value,
        } or (
            status == LoadingOperationStatus.READINESS_UNKNOWN.value and attempted
        )
        definitive = status in {
            LoadingOperationStatus.READY.value,
            LoadingOperationStatus.ALREADY_LOADED.value,
            LoadingOperationStatus.BLOCKED.value,
            LoadingOperationStatus.FAILED.value,
        } or (
            status == LoadingOperationStatus.READINESS_UNKNOWN.value and not attempted
        )
        reason_code = result.get("reason_code")
        if status in {
            LoadingOperationStatus.READY.value,
            LoadingOperationStatus.ALREADY_LOADED.value,
            LoadingOperationStatus.LOADING.value,
        }:
            failure_category = None
        elif reconciliation_required:
            failure_category = "OUTCOME_UNCERTAIN"
        elif reason_code == "AUTHENTICATION_FAILED":
            failure_category = "AUTHENTICATION"
        elif reason_code == "RESOURCE_UNAVAILABLE":
            failure_category = "RESOURCE"
        elif status == LoadingOperationStatus.READINESS_UNKNOWN.value:
            failure_category = "READINESS"
        elif status == LoadingOperationStatus.BLOCKED.value:
            failure_category = "ADMISSION"
        else:
            failure_category = "MODEL_OPERATION"

        reservation_id = result.get("reservation_id")
        reservation = (
            self._reservations.get(reservation_id)
            if isinstance(reservation_id, str)
            else None
        )
        result.update(
            {
                "instance_health": health,
                "admission_readiness": readiness,
                "admission_reason_code": admission_reason,
                "instance_accepting_new_work": accepting_new_work,
                "reservation_status": (
                    reservation.state.value if reservation is not None else None
                ),
                "failure_category": failure_category,
                "failure_reason": (
                    {
                        "code": reason_code,
                        "message": result.get("diagnostic"),
                    }
                    if failure_category is not None
                    else None
                ),
                "outcome_definitive": definitive,
                "reconciliation_required": reconciliation_required,
                "retry_same_operation_safe": not reconciliation_required,
            }
        )
        return result

    def _instance_admission_status(
        self,
        instance: InstanceConfig,
        health: str,
    ) -> tuple[str, bool, str]:
        if not instance.enabled:
            return "UNKNOWN", False, "INSTANCE_DISABLED"
        if health != "ONLINE":
            readiness = "OFFLINE" if health in {"OFFLINE", "DEGRADED"} else "UNKNOWN"
            reason = (
                "INSTANCE_OFFLINE"
                if readiness == "OFFLINE"
                else "READINESS_UNKNOWN"
            )
            return readiness, False, reason
        if instance.operating_mode == "SHARED_UNVERIFIED":
            return "UNKNOWN", False, "READINESS_UNKNOWN"
        if self._recovery_model_ids(instance.instance_id):
            return "UNKNOWN", False, "RECOVERY_REQUIRED"
        if self._active_reservation_count(instance.instance_id) >= instance.max_concurrent_tasks:
            return "BUSY", False, "INSTANCE_BUSY"
        if self._unloading_operations.get(instance.instance_id):
            return "UNLOADING", False, "MODEL_UNLOADING"
        if self._loading_operations.get(instance.instance_id):
            return "LOADING", False, "MODEL_LOADING"
        return "READY", True, "ADMISSION_CONDITIONS_SATISFIED"

    async def _reconcile_loading_operation(
        self,
        instance: InstanceConfig,
        operation: LoadingOperation,
    ) -> LoadingOperation:
        try:
            loaded_ids, _ = await self.loading_adapter.v1_loaded_ids(
                instance,
                min(instance.connection_timeout_seconds, 300.0),
                self._loading_headers(instance),
            )
        except (TimeoutError, httpx.HTTPError, ValueError):
            loaded_ids = None
        if loaded_ids is None:
            operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
            operation.reason_code = "READINESS_UNKNOWN"
            operation.diagnostic = "Runtime reconciliation could not confirm model readiness."
            reservation = self._reservations.get(operation.reservation_id)
            if reservation is not None:
                self._mark_reservation_recovery_required(reservation)
            return operation
        self._record_model_disappearances(operation, loaded_ids)
        reservation = self._reservations.get(operation.reservation_id)
        operation.completed_at = operation.completed_at or self._utc_now()
        if operation.protected_model_disappearance or operation.unexpected_model_disappearance:
            operation.status = LoadingOperationStatus.FAILED
            operation.loading_succeeded = operation.model_id in loaded_ids
            operation.readiness_confirmed = operation.model_id in loaded_ids
            operation.reason_code = "MODEL_LOAD_BLOCKED"
            operation.diagnostic = (
                "Model disappearance was not authorized. Affected models: "
                + ", ".join(operation.unexpected_models_disappeared or [])
                + "."
            )
            self._loading_operations.setdefault(operation.instance_id, set()).discard(
                operation.model_id
            )
            self._restore_reservation_after_recovery(operation.reservation_id)
            return operation

        if operation.model_id in loaded_ids:
            operation.status = LoadingOperationStatus.READY
            operation.loading_succeeded = True
            operation.readiness_confirmed = True
            operation.reason_code = "LOADED_AND_READY"
            operation.diagnostic = (
                "Runtime reconciliation confirmed the requested model."
                if operation.http_status is None
                else (
                    "Runtime reconciliation confirmed the requested model after "
                    f"HTTP {operation.http_status}."
                )
            )
            self._loading_operations.setdefault(operation.instance_id, set()).discard(
                operation.model_id
            )
            self._restore_reservation_after_recovery(operation.reservation_id)
            return operation

        inventory = await self.inventory_adapter.list_models(instance)
        if "error" in inventory or not isinstance(inventory.get("models"), list):
            operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
            operation.reason_code = "READINESS_UNKNOWN"
            operation.diagnostic = "Native inventory could not resolve the loading outcome."
            if reservation is not None:
                self._mark_reservation_recovery_required(reservation)
            return operation

        selected_model = next(
            (
                model
                for model in inventory["models"]
                if model.get("model_id") == operation.model_id
            ),
            None,
        )
        if selected_model is None:
            operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
            operation.reason_code = "READINESS_UNKNOWN"
            operation.diagnostic = (
                "The requested model is absent from native inventory; absence alone "
                "does not establish that the loading operation has terminated."
            )
            if reservation is not None:
                self._mark_reservation_recovery_required(reservation)
            return operation

        selected_state = selected_model.get("state")
        if selected_state in {
            ModelState.INSTALLED,
            ModelState.UNAVAILABLE,
            ModelState.ERROR,
        }:
            operation.status = (
                LoadingOperationStatus.BLOCKED
                if operation.http_status in {401, 403}
                else LoadingOperationStatus.FAILED
            )
            operation.loading_succeeded = False
            operation.readiness_confirmed = False
            operation.reason_code = (
                "AUTHENTICATION_FAILED"
                if operation.http_status in {401, 403}
                else (
                    "RESOURCE_UNAVAILABLE"
                    if selected_state in {ModelState.UNAVAILABLE, ModelState.ERROR}
                    else "MODEL_LOAD_FAILED"
                )
            )
            operation.diagnostic = (
                "Native inventory confirmed the requested model is not loading or loaded."
                if operation.http_status is None
                else (
                    "Native inventory confirmed the requested model is not loading "
                    f"or loaded after HTTP {operation.http_status}."
                )
            )
            self._loading_operations.setdefault(operation.instance_id, set()).discard(
                operation.model_id
            )
            self._restore_reservation_after_recovery(operation.reservation_id)
        else:
            operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
            operation.reason_code = "READINESS_UNKNOWN"
            operation.diagnostic = (
                "Runtime inventory still reports a non-terminal loading state."
            )
            if reservation is not None:
                self._mark_reservation_recovery_required(reservation)
        return operation

    async def load_model(
        self,
        instance_id: str,
        model_id: str,
        reservation_id: str,
        owner_credential: str,
        loading_timeout_seconds: float = 300.0,
        *,
        allow_unloading: bool = True,
    ) -> dict[str, Any]:
        result = await self._load_model_operation(
            instance_id,
            model_id,
            reservation_id,
            owner_credential,
            loading_timeout_seconds,
            allow_unloading=allow_unloading,
        )
        return await self._add_loading_diagnostics(result)

    async def _load_model_operation(
        self,
        instance_id: str,
        model_id: str,
        reservation_id: str,
        owner_credential: str,
        loading_timeout_seconds: float = 300.0,
        *,
        allow_unloading: bool = True,
    ) -> dict[str, Any]:
        instance = self.registry.get(instance_id)
        reservation = self._reservations.get(reservation_id)

        if instance is None:
            return self._structured_error(
                "INSTANCE_NOT_FOUND",
                "Instance is not configured.",
                instance_id,
                model_id,
            )
        if reservation is None:
            return self._structured_error(
                "RESERVATION_NOT_FOUND",
                "Reservation is unknown.",
                instance_id,
                model_id,
            )
        if reservation.owner_credential != owner_credential:
            return self._structured_error(
                "RESERVATION_OWNER_MISMATCH",
                "Owner credential does not match the reservation.",
                instance_id,
                model_id,
            )
        if reservation.instance_id != instance_id or reservation.model_id != model_id:
            return self._structured_error(
                "RESERVATION_CONFLICT",
                "Reservation is for a different instance or model.",
                instance_id,
                model_id,
            )
        result_key = (reservation_id, model_id)
        existing = self._loading_results.get(result_key)
        if existing is not None:
            if existing.status in {
                LoadingOperationStatus.TIMED_OUT,
                LoadingOperationStatus.READINESS_UNKNOWN,
                LoadingOperationStatus.RECOVERY_REQUIRED,
            } and existing.loading_attempted:
                existing = await self._reconcile_loading_operation(instance, existing)
            return self._loading_response(existing)
        if reservation.state == ReservationState.RECOVERY_REQUIRED:
            return self._structured_error(
                "RECOVERY_REQUIRED",
                "Reservation is protecting an unresolved lifecycle operation.",
                instance_id,
                model_id,
            )
        if (
            reservation.state in {ReservationState.RESERVED, ReservationState.ACTIVE}
            and reservation.expires_at <= self._utc_now()
            and reservation.state == ReservationState.RESERVED
        ):
            reservation.state = ReservationState.EXPIRED
            return self._structured_error(
                "RESERVATION_EXPIRED",
                "Reservation lease expired before loading.",
                instance_id,
                model_id,
            )
        if reservation.state not in {
            ReservationState.RESERVED,
            ReservationState.ACTIVE,
        }:
            return self._structured_error(
                "RESERVATION_EXPIRED",
                "Reservation is released or expired.",
                instance_id,
                model_id,
            )
        if loading_timeout_seconds <= 0 or loading_timeout_seconds > 3600:
            return self._structured_error(
                "RESERVATION_CONFLICT",
                "Loading timeout is outside the authorised range.",
                instance_id,
                model_id,
            )

        eligibility = await self.model_load_eligibility(
            instance_id,
            model_id,
            reservation_id,
            owner_credential,
        )
        if "error" in eligibility:
            return eligibility

        gateway_unloaded_models: list[str] = []
        if eligibility.get("unloading_required") and not allow_unloading:
            now = self._utc_now()
            operation = LoadingOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=LoadingOperationStatus.BLOCKED,
                started_at=now,
                completed_at=now,
                loading_attempted=False,
                loading_succeeded=False,
                readiness_confirmed=False,
                endpoint="/api/v1/models/load",
                reason_code="MODEL_LOAD_BLOCKED",
                diagnostic=(
                    "This loading request is not authorised to unload another model."
                ),
                idle_models_before=eligibility.get("idle_loaded_models", []),
            )
            self._loading_results[result_key] = operation
            return self._loading_response(operation)

        if eligibility.get("unloading_required"):
            unload_model_id = eligibility.get("unload_model_id")
            if not isinstance(unload_model_id, str):
                eligibility["eligibility"] = "UNKNOWN"
                eligibility["reason_code"] = "IDLE_MODEL_SELECTION_UNKNOWN"
            else:
                unload_result = await self.unload_idle_model(
                    instance_id,
                    unload_model_id,
                    reservation_id,
                    owner_credential,
                    min(loading_timeout_seconds, 300.0),
                )
                if unload_result.get("operation_status") not in {
                    LifecycleOperationStatus.UNLOADED.value,
                    LifecycleOperationStatus.ALREADY_UNLOADED.value,
                }:
                    now = self._utc_now()
                    unresolved_unload = unload_result.get("operation_status") in {
                        LifecycleOperationStatus.UNLOADING.value,
                        LifecycleOperationStatus.TIMED_OUT.value,
                        LifecycleOperationStatus.READINESS_UNKNOWN.value,
                        LifecycleOperationStatus.RECOVERY_REQUIRED.value,
                    } and unload_result.get("unloading_attempted", False)
                    operation = LoadingOperation(
                        instance_id=instance_id,
                        model_id=model_id,
                        reservation_id=reservation_id,
                        status=(
                            LoadingOperationStatus.RECOVERY_REQUIRED
                            if unresolved_unload
                            else LoadingOperationStatus.BLOCKED
                        ),
                        started_at=now,
                        completed_at=now,
                        loading_attempted=False,
                        loading_succeeded=False,
                        readiness_confirmed=False,
                        endpoint="/api/v1/models/load",
                        reason_code=unload_result.get(
                            "reason_code",
                            "MODEL_UNLOAD_FAILED",
                        ),
                        diagnostic=(
                            "The required idle-model unload did not complete; "
                            "the selected model was not loaded."
                        ),
                    )
                    self._loading_results[result_key] = operation
                    if unresolved_unload:
                        self._mark_reservation_recovery_required(reservation)
                    return self._loading_response(operation)
                if (
                    unload_result.get("operation_status")
                    == LifecycleOperationStatus.UNLOADED.value
                ):
                    gateway_unloaded_models.append(unload_model_id)
                eligibility = await self.model_load_eligibility(
                    instance_id,
                    model_id,
                    reservation_id,
                    owner_credential,
                )
                if "error" in eligibility:
                    return eligibility

        if eligibility["model_loaded"]:
            now = datetime.now(UTC)
            operation = LoadingOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=LoadingOperationStatus.ALREADY_LOADED,
                started_at=now,
                completed_at=now,
                loading_attempted=False,
                loading_succeeded=False,
                readiness_confirmed=True,
                endpoint="/api/v1/models/load",
                reason_code="ALREADY_LOADED",
                diagnostic="The requested model is already loaded; no loading request was sent.",
            )
            self._loading_results[result_key] = operation
            return self._loading_response(operation)

        if eligibility["eligibility"] != "ELIGIBLE":
            now = datetime.now(UTC)
            status = (
                LoadingOperationStatus.READINESS_UNKNOWN
                if eligibility["eligibility"] == "UNKNOWN"
                else LoadingOperationStatus.BLOCKED
            )
            operation = LoadingOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=status,
                started_at=now,
                completed_at=now,
                loading_attempted=False,
                loading_succeeded=False,
                readiness_confirmed=False,
                endpoint="/api/v1/models/load",
                reason_code=eligibility["reason_code"],
                diagnostic="Loading eligibility prevented model loading.",
                gateway_unloaded_models=gateway_unloaded_models,
            )
            self._loading_results[result_key] = operation
            return self._loading_response(operation)
        if eligibility.get("unloading_required") and not gateway_unloaded_models:
            now = self._utc_now()
            operation = LoadingOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=LoadingOperationStatus.BLOCKED,
                started_at=now,
                completed_at=now,
                loading_attempted=False,
                loading_succeeded=False,
                readiness_confirmed=False,
                endpoint="/api/v1/models/load",
                reason_code="MODEL_LOAD_BLOCKED",
                diagnostic="Lifecycle policy did not identify a safe idle-model transition.",
            )
            self._loading_results[result_key] = operation
            return self._loading_response(operation)

        lock = self._locks.setdefault(instance_id, asyncio.Lock())
        async with lock:
            existing_operation = self._loading_results.get(result_key)
            if existing_operation is not None:
                return self._loading_response(existing_operation)
            if reservation.state == ReservationState.RECOVERY_REQUIRED:
                return self._structured_error(
                    "RECOVERY_REQUIRED",
                    "Reservation is protecting an unresolved lifecycle operation.",
                    instance_id,
                    model_id,
                )
            if (
                reservation.state == ReservationState.RESERVED
                and reservation.expires_at <= self._utc_now()
            ):
                reservation.state = ReservationState.EXPIRED
            if reservation.state not in {
                ReservationState.RESERVED,
                ReservationState.ACTIVE,
            }:
                return self._structured_error(
                    "RESERVATION_EXPIRED",
                    "Reservation is no longer valid for loading.",
                    instance_id,
                    model_id,
                )
            if (
                self._loading_operations.get(instance_id)
                or self._unloading_operations.get(instance_id)
            ):
                now = datetime.now(UTC)
                operation = LoadingOperation(
                    instance_id=instance_id,
                    model_id=model_id,
                    reservation_id=reservation_id,
                    status=LoadingOperationStatus.BLOCKED,
                    started_at=now,
                    completed_at=now,
                    loading_attempted=False,
                    loading_succeeded=False,
                    readiness_confirmed=False,
                    endpoint="/api/v1/models/load",
                    reason_code=(
                        "MODEL_UNLOADING"
                        if self._unloading_operations.get(instance_id)
                        else "MODEL_LOADING"
                    ),
                    diagnostic="A conflicting lifecycle operation is already in progress.",
                )
                self._loading_results[result_key] = operation
                return self._loading_response(operation)

            started_at = datetime.now(UTC)
            operation = LoadingOperation(
                instance_id=instance_id,
                model_id=model_id,
                reservation_id=reservation_id,
                status=LoadingOperationStatus.LOADING,
                started_at=started_at,
                completed_at=None,
                loading_attempted=False,
                loading_succeeded=False,
                readiness_confirmed=False,
                endpoint="/api/v1/models/load",
                reason_code="MODEL_LOADING",
                diagnostic="Loading request has started.",
                gateway_unloaded_models=gateway_unloaded_models,
                protected_models_before=eligibility.get("protected_models", []),
                idle_models_before=eligibility.get("idle_loaded_models", []),
            )
            self._loading_results[result_key] = operation
            self._loading_operations.setdefault(instance_id, set()).add(model_id)

        try:
            headers = self._loading_headers(instance)
            loaded_before, _ = await asyncio.wait_for(
                self.loading_adapter.v1_loaded_ids(
                    instance,
                    min(loading_timeout_seconds, instance.connection_timeout_seconds),
                    headers,
                ),
                timeout=min(loading_timeout_seconds, instance.connection_timeout_seconds),
            )
            if loaded_before is None:
                async with lock:
                    operation.status = LoadingOperationStatus.READINESS_UNKNOWN
                    operation.completed_at = self._utc_now()
                    operation.reason_code = "READINESS_UNKNOWN"
                    operation.diagnostic = (
                        "Loaded-model inventory could not be established; "
                        "no loading request was sent."
                    )
                    self._loading_operations.setdefault(instance_id, set()).discard(
                        model_id
                    )
                    return self._loading_response(operation)
            operation.loaded_models_before = loaded_before
            protected_before = set(operation.protected_models_before or [])
            if protected_before.intersection(loaded_before):
                async with lock:
                    operation.status = LoadingOperationStatus.BLOCKED
                    operation.completed_at = self._utc_now()
                    operation.reason_code = "PROTECTED_MODEL_PRESENT"
                    operation.diagnostic = (
                        "Loaded-model inventory includes a protected model; "
                        "no loading request was sent."
                    )
                    self._loading_operations.setdefault(instance_id, set()).discard(
                        model_id
                    )
                    return self._loading_response(operation)
            operation.loading_attempted = True
            response = await asyncio.wait_for(
                self.loading_adapter.post_load(
                    instance,
                    model_id,
                    loading_timeout_seconds,
                    headers,
                ),
                timeout=loading_timeout_seconds,
            )
        except asyncio.CancelledError:
            async with lock:
                operation.completed_at = self._utc_now()
                if operation.loading_attempted:
                    operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
                    operation.reason_code = "LOADING_OUTCOME_UNCERTAIN"
                    operation.diagnostic = (
                        "The loading request was cancelled after it may have reached "
                        "the runtime; reconciliation is required."
                    )
                    self._mark_reservation_recovery_required(reservation)
                else:
                    operation.status = LoadingOperationStatus.READINESS_UNKNOWN
                    operation.reason_code = "READINESS_UNKNOWN"
                    operation.diagnostic = (
                        "The loading request was cancelled before it was sent."
                    )
                    self._loading_operations.setdefault(instance_id, set()).discard(
                        model_id
                    )
            raise
        except TimeoutError:
            async with lock:
                operation.completed_at = self._utc_now()
                if operation.loading_attempted:
                    operation.status = LoadingOperationStatus.TIMED_OUT
                    operation.reason_code = "LOADING_TIMEOUT"
                    operation.diagnostic = (
                        "Loading request timed out; runtime state reconciliation is required."
                    )
                    self._mark_reservation_recovery_required(reservation)
                else:
                    operation.status = LoadingOperationStatus.READINESS_UNKNOWN
                    operation.reason_code = "READINESS_UNKNOWN"
                    operation.diagnostic = (
                        "Loaded-model inventory timed out; no loading request was sent."
                    )
                    self._loading_operations.setdefault(instance_id, set()).discard(
                        model_id
                    )
                attempted = operation.loading_attempted
                if not attempted:
                    return self._loading_response(operation)
            operation = await self._reconcile_loading_operation(instance, operation)
            return self._loading_response(operation)
        except ValueError as exc:
            async with lock:
                operation.status = LoadingOperationStatus.BLOCKED
                operation.completed_at = self._utc_now()
                operation.reason_code = str(exc)
                operation.diagnostic = "Configured credential is unavailable."
                self._loading_operations.setdefault(instance_id, set()).discard(model_id)
                return self._loading_response(operation)
        except httpx.TimeoutException:
            async with lock:
                operation.completed_at = self._utc_now()
                if operation.loading_attempted:
                    operation.status = LoadingOperationStatus.TIMED_OUT
                    operation.reason_code = "LOADING_TIMEOUT"
                    operation.diagnostic = "The loading request timed out."
                    self._mark_reservation_recovery_required(reservation)
                else:
                    operation.status = LoadingOperationStatus.READINESS_UNKNOWN
                    operation.reason_code = "READINESS_UNKNOWN"
                    operation.diagnostic = (
                        "Loaded-model inventory timed out; no loading request was sent."
                    )
                    self._loading_operations.setdefault(instance_id, set()).discard(
                        model_id
                    )
                attempted = operation.loading_attempted
                if not attempted:
                    return self._loading_response(operation)
            operation = await self._reconcile_loading_operation(instance, operation)
            return self._loading_response(operation)
        except httpx.HTTPError as exc:
            async with lock:
                operation.completed_at = self._utc_now()
                if operation.loading_attempted:
                    operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
                    operation.reason_code = "LOADING_OUTCOME_UNCERTAIN"
                    operation.diagnostic = (
                        f"The loading request failed with {type(exc).__name__}; "
                        "runtime reconciliation is required."
                    )
                    self._mark_reservation_recovery_required(reservation)
                else:
                    operation.status = LoadingOperationStatus.READINESS_UNKNOWN
                    operation.reason_code = "READINESS_UNKNOWN"
                    operation.diagnostic = (
                        "Loaded-model inventory failed; no loading request was sent."
                    )
                    self._loading_operations.setdefault(instance_id, set()).discard(
                        model_id
                    )
                attempted = operation.loading_attempted
                if not attempted:
                    return self._loading_response(operation)
            operation = await self._reconcile_loading_operation(instance, operation)
            return self._loading_response(operation)

        reconcile_after_response = False
        async with lock:
            if response.status_code < 200 or response.status_code >= 300:
                operation.http_status = response.status_code
                operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
                operation.completed_at = datetime.now(UTC)
                operation.reason_code = "LOADING_OUTCOME_UNCERTAIN"
                operation.diagnostic = (
                    f"The loading API returned HTTP {response.status_code}; "
                    "runtime inventory is required to establish the outcome."
                )
                self._mark_reservation_recovery_required(reservation)
                reconcile_after_response = True
            else:
                try:
                    payload = response.json()
                except ValueError:
                    payload = None

                if not isinstance(payload, dict) or payload.get("status") != "loaded":
                    operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
                    operation.completed_at = datetime.now(UTC)
                    operation.reason_code = "LOADING_OUTCOME_UNCERTAIN"
                    operation.diagnostic = (
                        "The loading API did not confirm a loaded status; "
                        "runtime reconciliation is required."
                    )
                    self._mark_reservation_recovery_required(reservation)
                    reconcile_after_response = True
                elif payload.get("instance_id") != model_id:
                    operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
                    operation.completed_at = datetime.now(UTC)
                    operation.reason_code = "LOADING_OUTCOME_UNCERTAIN"
                    operation.diagnostic = (
                        "The loading response did not confirm the requested model instance; "
                        "runtime reconciliation is required."
                    )
                    self._mark_reservation_recovery_required(reservation)
                    reconcile_after_response = True
                else:
                    operation.loading_succeeded = True

        if reconcile_after_response:
            operation = await self._reconcile_loading_operation(instance, operation)
            return self._loading_response(operation)

        try:
            ready, reason = await asyncio.wait_for(
                self.loading_adapter.confirm_v1_loaded(
                    instance,
                    model_id,
                    loading_timeout_seconds,
                    self._loading_headers(instance),
                ),
                timeout=loading_timeout_seconds,
            )
        except asyncio.CancelledError:
            async with lock:
                operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
                operation.completed_at = self._utc_now()
                operation.reason_code = "READINESS_UNKNOWN"
                operation.diagnostic = (
                    "Readiness confirmation was cancelled after the loading request "
                    "was sent; runtime reconciliation is required."
                )
                self._mark_reservation_recovery_required(reservation)
            raise
        except (TimeoutError, httpx.HTTPError):
            ready = False
            reason = "READINESS_UNKNOWN"

        try:
            loaded_after, _ = await asyncio.wait_for(
                self.loading_adapter.v1_loaded_ids(
                    instance,
                    min(loading_timeout_seconds, instance.connection_timeout_seconds),
                    self._loading_headers(instance),
                ),
                timeout=min(loading_timeout_seconds, instance.connection_timeout_seconds),
            )
        except asyncio.CancelledError:
            async with lock:
                operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
                operation.completed_at = self._utc_now()
                operation.reason_code = "READINESS_UNKNOWN"
                operation.diagnostic = (
                    "Runtime inventory confirmation was cancelled after the loading "
                    "request was sent; reconciliation is required."
                )
                self._mark_reservation_recovery_required(reservation)
            raise
        except (TimeoutError, httpx.HTTPError, ValueError):
            loaded_after = None

        needs_reconciliation = False
        async with lock:
            self._record_model_disappearances(operation, loaded_after)
            if ready and loaded_after is not None and model_id in loaded_after:
                self._loading_operations.setdefault(instance_id, set()).discard(model_id)
                if operation.protected_model_disappearance or operation.unexpected_model_disappearance:
                    operation.status = LoadingOperationStatus.FAILED
                    operation.completed_at = datetime.now(UTC)
                    operation.reason_code = "MODEL_LOAD_BLOCKED"
                    operation.readiness_confirmed = True
                    operation.diagnostic = (
                        "Model disappearance was not authorized. Affected models: "
                        + ", ".join(operation.unexpected_models_disappeared or [])
                        + "."
                    )
                    self._restore_reservation_after_recovery(reservation_id)
                else:
                    operation.status = LoadingOperationStatus.READY
                    operation.completed_at = datetime.now(UTC)
                    operation.reason_code = "LOADED_AND_READY"
                    operation.readiness_confirmed = True
                    operation.diagnostic = "The loaded model was confirmed by /api/v1/models."
                    self._restore_reservation_after_recovery(reservation_id)
            else:
                operation.status = LoadingOperationStatus.RECOVERY_REQUIRED
                operation.completed_at = datetime.now(UTC)
                operation.reason_code = (
                    reason if reason != "READY" else "READINESS_UNKNOWN"
                )
                operation.diagnostic = (
                    "The loading request succeeded, but runtime readiness could not be confirmed."
                )
                self._mark_reservation_recovery_required(reservation)
                needs_reconciliation = True
        if needs_reconciliation:
            operation = await self._reconcile_loading_operation(instance, operation)
        return self._loading_response(operation)

    def _record_model_disappearances(
        self,
        operation: LoadingOperation,
        loaded_after: list[str] | None,
    ) -> None:
        operation.loaded_models_after = loaded_after
        if loaded_after is None or operation.loaded_models_before is None:
            return
        disappeared = (
            set(operation.loaded_models_before)
            - set(loaded_after)
            - set(operation.gateway_unloaded_models or [])
        )
        protected = disappeared & set(operation.protected_models_before or [])
        runtime_evicted = disappeared & set(operation.idle_models_before or [])
        unclassified = disappeared - protected - runtime_evicted
        operation.protected_model_disappearance = bool(protected)
        operation.protected_models_disappeared = sorted(protected)
        operation.unexpected_models_disappeared = sorted(unclassified | protected)
        operation.runtime_evicted_models = sorted(runtime_evicted)
        operation.unexpected_model_disappearance = bool(protected or unclassified)

    async def model_load_eligibility(
        self,
        instance_id: str,
        model_id: str,
        reservation_id: str,
        owner_credential: str,
    ) -> dict[str, Any]:
        instance = self.registry.get(instance_id)
        reservation = self._reservations.get(reservation_id)
        if instance is None:
            return self._structured_error(
                "INSTANCE_NOT_FOUND",
                "Instance is not configured.",
                instance_id,
                model_id,
            )
        if reservation is None:
            return self._structured_error(
                "RESERVATION_NOT_FOUND",
                "Reservation is unknown.",
                instance_id,
                model_id,
            )
        if reservation.owner_credential != owner_credential:
            return self._structured_error(
                "RESERVATION_OWNER_MISMATCH",
                "Owner credential does not match the reservation.",
                instance_id,
                model_id,
            )
        if reservation.state == ReservationState.RECOVERY_REQUIRED:
            return self._structured_error(
                "RECOVERY_REQUIRED",
                "Reservation is protecting an unresolved lifecycle operation.",
                instance_id,
                model_id,
            )
        if reservation.instance_id != instance_id or reservation.model_id != model_id:
            return self._structured_error(
                "RESERVATION_CONFLICT",
                "Reservation is for a different instance or model.",
                instance_id,
                model_id,
            )
        if reservation.state not in {
            ReservationState.RESERVED,
            ReservationState.ACTIVE,
        }:
            return self._structured_error(
                "RESERVATION_EXPIRED",
                "Reservation is not valid.",
                instance_id,
                model_id,
            )
        if (
            reservation.state == ReservationState.RESERVED
            and reservation.expires_at <= self._utc_now()
        ):
            reservation.state = ReservationState.EXPIRED
            return self._structured_error(
                "RESERVATION_EXPIRED",
                "Reservation lease expired before loading.",
                instance_id,
                model_id,
            )

        health = await self.health_adapter.check(instance)
        inventory = await self.inventory_adapter.list_models(instance)
        models = inventory.get("models")
        if "error" in inventory or not isinstance(models, list):
            return {
                "instance_id": instance_id,
                "model_id": model_id,
                "reservation_id": reservation_id,
                "eligibility": "UNKNOWN",
                "loading_required": True,
                "unloading_required": False,
                "idle_models_eligible_for_unloading": [],
                "protected_models": [],
                "resource_assessment": "OPERATOR_PROVISIONED_UNVERIFIED",
                "model_lifecycle_policy": instance.model_lifecycle_policy.value,
                "reason_code": "MODEL_INVENTORY_UNKNOWN",
                "evidence_timestamp": self._utc_now().isoformat(),
            }

        model_by_id = {
            item.get("model_id"): item
            for item in models
            if isinstance(item, dict) and isinstance(item.get("model_id"), str)
        }
        model = model_by_id.get(model_id)
        loaded_model_ids = sorted(
            model_id_value
            for model_id_value, item in model_by_id.items()
            if item.get("state") == ModelState.LOADED
        )
        idle_loaded_models: list[str] = []
        protected_models: list[str] = []
        unknown_models: list[str] = []
        for loaded_id in loaded_model_ids:
            assessment = self._idle_assessment(
                instance,
                loaded_id,
                model_by_id[loaded_id],
            )
            if assessment["gateway_workload_state"] == ModelLifecycleState.RECOVERY_REQUIRED:
                unknown_models.append(loaded_id)
            elif assessment["active_workload_count"] or assessment["reservation_count"]:
                protected_models.append(loaded_id)
            else:
                idle_loaded_models.append(loaded_id)

        policy_permits_unload = (
            instance.operating_mode == "TRUSTED_EXCLUSIVE"
            and instance.model_lifecycle_policy
            == ModelLifecyclePolicy.MANAGED_IDLE_EVICTION
            and instance.allow_automatic_unloading
        )
        idle_models_eligible = (
            idle_loaded_models if policy_permits_unload else []
        )
        resource_evidence = self._resource_evidence.get(instance_id, "UNKNOWN")
        resource_assessment = {
            "SUFFICIENT": "SUFFICIENT",
            "INSUFFICIENT": "INSUFFICIENT",
        }.get(resource_evidence, "OPERATOR_PROVISIONED_UNVERIFIED")
        selected_unresolved_count = self._model_usage_counts(
            instance_id,
            model_id,
        )[2]

        if health.state.value != "ONLINE":
            eligibility, reason = "BLOCKED", "INSTANCE_OFFLINE"
        elif selected_unresolved_count:
            eligibility, reason = "UNKNOWN", "RECOVERY_REQUIRED"
        elif model is None:
            eligibility, reason = "BLOCKED", "MODEL_NOT_INSTALLED"
        elif model.get("state") in {ModelState.UNAVAILABLE, ModelState.ERROR}:
            eligibility, reason = "BLOCKED", "RESOURCE_UNAVAILABLE"
        elif model.get("state") == ModelState.UNKNOWN:
            eligibility, reason = "UNKNOWN", "MODEL_STATE_UNKNOWN"
        elif model.get("state") == ModelState.LOADING:
            eligibility, reason = "BLOCKED", "MODEL_LOADING"
        elif model.get("state") == ModelState.UNLOADING:
            eligibility, reason = "BLOCKED", "MODEL_UNLOADING"
        elif self._loading_operations.get(instance_id):
            eligibility, reason = "BLOCKED", "MODEL_LOADING"
        elif self._unloading_operations.get(instance_id):
            eligibility, reason = "BLOCKED", "MODEL_UNLOADING"
        elif self._resource_evidence.get(instance_id) == "INSUFFICIENT":
            eligibility, reason = "BLOCKED", "RESOURCE_UNAVAILABLE"
        elif instance.operating_mode != "TRUSTED_EXCLUSIVE":
            eligibility, reason = "BLOCKED", "READINESS_UNKNOWN"
        elif unknown_models:
            eligibility, reason = "UNKNOWN", "LIFECYCLE_STATE_UNKNOWN"
        elif model.get("state") == ModelState.LOADED:
            eligibility, reason = "ELIGIBLE", "MODEL_ALREADY_LOADED"
        elif not instance.allow_automatic_loading:
            eligibility, reason = "BLOCKED", "MODEL_LOAD_BLOCKED"
        elif protected_models:
            eligibility, reason = "BLOCKED", "PROTECTED_MODEL_PRESENT"
        elif idle_loaded_models and not policy_permits_unload:
            eligibility, reason = "BLOCKED", "LIFECYCLE_POLICY_RETAINS_LOADED"
        else:
            eligibility, reason = "ELIGIBLE", "LOAD_ELIGIBLE"

        unloading_required = bool(
            eligibility == "ELIGIBLE"
            and model is not None
            and model.get("state") == ModelState.INSTALLED
            and idle_loaded_models
        )
        selected_idle_model = None
        if unloading_required and len(idle_models_eligible) == 1:
            selected_idle_model = idle_models_eligible[0]
        elif unloading_required and not idle_models_eligible:
            eligibility = "BLOCKED"
            reason = "LIFECYCLE_POLICY_RETAINS_LOADED"
        elif unloading_required:
            eligibility = "UNKNOWN"
            reason = "IDLE_MODEL_SELECTION_UNKNOWN"
        return {
            "instance_id": instance_id,
            "model_id": model_id,
            "reservation_id": reservation_id,
            "eligibility": eligibility,
            "model_loaded": bool(model and model.get("state") == ModelState.LOADED),
            "loading_required": bool(
                model and model.get("state") == ModelState.INSTALLED
            ),
            "unloading_required": unloading_required,
            "unload_model_id": selected_idle_model,
            "idle_models_eligible_for_unloading": idle_models_eligible,
            "idle_loaded_models": idle_loaded_models,
            "protected_models": protected_models,
            "unknown_models": unknown_models,
            "resource_evidence": resource_evidence,
            "resource_assessment": resource_assessment,
            "model_lifecycle_policy": instance.model_lifecycle_policy.value,
            "conflicting_workloads": max(
                0,
                self._active_reservation_count(instance_id) - 1,
            ),
            "eviction_requirement": (
                "REQUIRED" if unloading_required else "NONE"
            ),
            "automatic_eviction": (
                "PERMITTED"
                if unloading_required
                and eligibility == "ELIGIBLE"
                and selected_idle_model is not None
                else "PROHIBITED"
            ),
            "loaded_model_ids": loaded_model_ids,
            "model_size_bytes": model.get("size_bytes") if model else None,
            "model_size_range_guideline_bytes": 16 * 1024 * 1024 * 1024,
            "reason_code": reason,
            "evidence_timestamp": self._utc_now().isoformat(),
        }

    def _structured_error(
        self,
        code: str,
        message: str,
        instance_id: str,
        model_id: str,
        task_id: str = "",
        evidence: Evidence | None = None,
    ) -> dict[str, Any]:
        result: dict[str, Any] = {
            "error": {
                "code": code,
                "message": message,
                "operation": "reservation" if task_id else "readiness",
                "instance_id": instance_id,
                "model_id": model_id,
                "retryable": code
                in {
                    "INSTANCE_BUSY",
                    "MODEL_LOADING",
                    "READINESS_STALE",
                    "RESERVATION_CONFLICT",
                },
            }
        }
        if task_id:
            result["error"]["task_id"] = task_id
        if evidence is not None:
            result["admission_evidence"] = {
                "evidence_source": evidence.source,
                "observed_at": evidence.observed_at.isoformat(),
                "valid_until": evidence.valid_until.isoformat(),
            }
        return result
