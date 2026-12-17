import asyncio
import hashlib
import json
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from itertools import islice
from typing import Any, Literal

import httpx
from jsonschema.exceptions import SchemaError
from jsonschema.validators import validator_for

from lmstudio_mcp.inference import (
    InferenceAdapter,
    InferenceExecutionError,
    InferenceResult,
)
from lmstudio_mcp.inventory import ModelState
from lmstudio_mcp.reservations import (
    DEFAULT_LEASE_SECONDS,
    MAX_LEASE_SECONDS,
    ReservationManager,
)

TaskState = Literal[
    "PENDING",
    "RESERVED",
    "LOADING",
    "RUNNING",
    "COMPLETED",
    "FAILED",
    "TIMED_OUT",
    "CANCELLED",
    "RECOVERY_REQUIRED",
]

_TASK_TRANSITIONS: dict[str, set[str]] = {
    "PENDING": {"RESERVED", "FAILED"},
    "RESERVED": {"LOADING", "RUNNING", "FAILED", "TIMED_OUT", "RECOVERY_REQUIRED"},
    "LOADING": {"RUNNING", "FAILED", "TIMED_OUT", "RECOVERY_REQUIRED"},
    "RUNNING": {"COMPLETED", "FAILED", "TIMED_OUT", "RECOVERY_REQUIRED"},
    "COMPLETED": set(),
    "FAILED": set(),
    "TIMED_OUT": set(),
    "CANCELLED": set(),
    "RECOVERY_REQUIRED": set(),
}


@dataclass(frozen=True)
class TaskExecutionLimits:
    max_task_id_chars: int = 128
    max_prompt_bytes: int = 32_768
    max_output_tokens: int = 4_096
    max_response_bytes: int = 1_048_576
    max_json_output_bytes: int = 262_144
    max_json_schema_bytes: int = 65_536
    max_task_duration_seconds: int = 3_600
    max_model_load_seconds: int = 300

    def __post_init__(self) -> None:
        limits = (
            (self.max_task_id_chars, 1, 256),
            (self.max_prompt_bytes, 1, 32_768),
            (self.max_output_tokens, 1, 4_096),
            (self.max_response_bytes, 1, 1_048_576),
            (self.max_json_output_bytes, 1, 262_144),
            (self.max_json_schema_bytes, 1, 65_536),
            (self.max_task_duration_seconds, 1, 3_600),
            (self.max_model_load_seconds, 1, 300),
        )
        if any(
            isinstance(value, bool) or value < minimum or value > maximum
            for value, minimum, maximum in limits
        ):
            raise ValueError("Task execution limits are outside supported ranges.")
        if self.max_json_output_bytes > self.max_response_bytes:
            raise ValueError(
                "The structured-output limit cannot exceed the response-size limit."
            )


@dataclass
class TaskRecord:
    task_id: str
    request_fingerprint: str
    instance_id: str
    model_id: str
    output_mode: str
    state: TaskState
    submitted_at: str
    allow_model_lifecycle_changes: bool = True
    started_at: str | None = None
    completed_at: str | None = None
    reservation_id: str | None = None
    reservation_ownership: str | None = None
    reservation_status: str | None = None
    owner_credential: str | None = field(default=None, repr=False)
    failure: dict[str, Any] | None = None
    cleanup_error: dict[str, str] | None = None
    result: str | dict[str, Any] | list[Any] | int | float | bool | None = None
    execution: dict[str, Any] | None = None
    inference_started: bool = False
    inference_attempted: bool = False
    observed_model_state: str | None = None


class TaskManager:
    def __init__(
        self,
        reservation_manager: ReservationManager,
        inference_adapter: InferenceAdapter | None = None,
        limits: TaskExecutionLimits | None = None,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.reservation_manager = reservation_manager
        self.inference_adapter = inference_adapter or InferenceAdapter()
        self.limits = limits or TaskExecutionLimits()
        self._monotonic = monotonic
        self._tasks: dict[str, TaskRecord] = {}
        self._task_lock = asyncio.Lock()
        self._active_models: set[tuple[str, str]] = set()
        self._unresolved_models: set[tuple[str, str]] = set()

    async def submit_task(
        self,
        task_id: str,
        instance_id: str,
        model_id: str,
        prompt: str,
        output_mode: Literal["text", "json"],
        timeout_seconds: float,
        max_output_tokens: int,
        json_schema: dict[str, Any] | None = None,
        reservation_id: str | None = None,
        owner_credential: str | None = None,
        allow_model_lifecycle_changes: bool = True,
    ) -> dict[str, Any]:
        if (
            not isinstance(task_id, str)
            or not task_id.strip()
            or len(task_id) > self.limits.max_task_id_chars
        ):
            return self._standalone_error(
                task_id if isinstance(task_id, str) else None,
                instance_id,
                model_id,
                "INVALID_REQUEST",
                "validation",
                "Task ID must be non-empty and within the configured length limit.",
                retry_safe=True,
            )

        if type(allow_model_lifecycle_changes) is not bool:
            return self._standalone_error(
                task_id,
                instance_id,
                model_id,
                "INVALID_REQUEST",
                "validation",
                "allow_model_lifecycle_changes must be a Boolean.",
                retry_safe=True,
            )

        fingerprint = self._fingerprint(
            instance_id,
            model_id,
            prompt,
            output_mode,
            timeout_seconds,
            max_output_tokens,
            json_schema,
            reservation_id,
            owner_credential,
            allow_model_lifecycle_changes,
        )
        async with self._task_lock:
            existing = self._tasks.get(task_id)
            if existing is not None:
                if existing.request_fingerprint != fingerprint:
                    return self._standalone_error(
                        task_id,
                        instance_id,
                        model_id,
                        "TASK_ID_CONFLICT",
                        "idempotency",
                        "This task ID is already bound to different request content.",
                        retry_safe=False,
                    )
                return self._submission_response(existing, duplicate=True)

            record = TaskRecord(
                task_id=task_id,
                request_fingerprint=fingerprint,
                instance_id=instance_id,
                model_id=model_id,
                output_mode=output_mode,
                state="PENDING",
                submitted_at=self._now(),
                allow_model_lifecycle_changes=allow_model_lifecycle_changes,
            )
            self._tasks[task_id] = record

        return await self._execute(
            record,
            prompt,
            output_mode,
            timeout_seconds,
            max_output_tokens,
            json_schema,
            reservation_id,
            owner_credential,
        )

    def task_status(self, task_id: str) -> dict[str, Any]:
        record = self._tasks.get(task_id)
        if record is None:
            return self._standalone_error(
                task_id,
                None,
                None,
                "TASK_NOT_FOUND",
                "lookup",
                "No task with the supplied ID exists in this gateway process.",
                retry_safe=False,
            )
        return self._status_response(record)

    def cancel_task(self, task_id: str) -> dict[str, Any]:
        record = self._tasks.get(task_id)
        if record is None:
            return self._standalone_error(
                task_id,
                None,
                None,
                "TASK_NOT_FOUND",
                "lookup",
                "No task with the supplied ID exists in this gateway process.",
                retry_safe=False,
            )
        response = self._status_fields(record)
        response["cancellation_confirmed"] = False
        response["error"] = {
            "code": "CANCELLATION_UNSUPPORTED",
            "category": "cancellation",
            "message": "LM Studio task cancellation is not supported or confirmed.",
            "outcome_definitive": record.state in {"COMPLETED", "FAILED"},
            "retry_safe": False,
            "reconciliation_required": record.state
            in {"TIMED_OUT", "RECOVERY_REQUIRED"},
        }
        return response

    async def _execute(
        self,
        record: TaskRecord,
        prompt: str,
        output_mode: str,
        timeout_seconds: float,
        max_output_tokens: int,
        json_schema: dict[str, Any] | None,
        reservation_id: str | None,
        owner_credential: str | None,
    ) -> dict[str, Any]:
        failure = self._validate_request(
            record,
            prompt,
            output_mode,
            timeout_seconds,
            max_output_tokens,
            json_schema,
            reservation_id,
            owner_credential,
        )
        if failure is not None:
            return await self._fail_task(record, failure)

        instance = self.reservation_manager.registry.get(record.instance_id)
        if instance is None or not instance.enabled:
            return await self._fail_task(
                record,
                self._failure(
                    "INSTANCE_UNAVAILABLE",
                    "instance",
                    "The explicitly selected instance is not configured and enabled.",
                    retry_safe=True,
                ),
            )
        if timeout_seconds > instance.inference_timeout_seconds:
            return await self._fail_task(
                record,
                self._failure(
                    "INVALID_REQUEST",
                    "validation",
                    "Task timeout exceeds the configured instance inference limit.",
                    retry_safe=True,
                    details={
                        "instance_inference_timeout_seconds": (
                            instance.inference_timeout_seconds
                        ),
                    },
                ),
            )

        deadline = self._monotonic() + timeout_seconds
        gateway_owned = reservation_id is None
        reservation_credential = owner_credential
        try:
            if gateway_owned:
                lease_seconds = min(
                    MAX_LEASE_SECONDS,
                    max(DEFAULT_LEASE_SECONDS, timeout_seconds + 30),
                )
                result = await self._await_before_deadline(
                    self.reservation_manager.reserve_instance(
                        record.instance_id,
                        record.model_id,
                        record.task_id,
                        lease_seconds,
                        require_new=True,
                    ),
                    deadline,
                )
                if "error" in result:
                    return await self._fail_task(
                        record,
                        self._manager_failure(result, reservation=True),
                    )
                reservation_id = result.get("reservation_id")
                reservation_credential = result.get("owner_credential")
                if not isinstance(reservation_id, str) or not isinstance(
                    reservation_credential,
                    str,
                ):
                    return await self._fail_task(
                        record,
                        self._failure(
                            "RESERVATION_INVALID",
                            "reservation",
                            "The reservation manager did not return valid ownership data.",
                            retry_safe=False,
                        ),
                    )
                record.reservation_ownership = "gateway"
                record.reservation_status = result.get("reservation_state")
                record.owner_credential = reservation_credential
            else:
                if reservation_id is None or reservation_credential is None:
                    return await self._fail_task(
                        record,
                        self._failure(
                            "INVALID_REQUEST",
                            "validation",
                            "Reservation ownership data is incomplete.",
                            retry_safe=True,
                        ),
                    )
                result = self.reservation_manager.validate_reservation(
                    reservation_id,
                    reservation_credential,
                    record.instance_id,
                    record.model_id,
                    record.task_id,
                )
                if "error" in result:
                    return await self._fail_task(
                        record,
                        self._manager_failure(result, reservation=True),
                    )
                record.reservation_ownership = "caller"
                record.reservation_status = result.get("reservation_state")

            record.reservation_id = reservation_id
            record.owner_credential = reservation_credential
            self._transition(record, "RESERVED")
            eligibility = await self._await_before_deadline(
                self.reservation_manager.model_load_eligibility(
                    record.instance_id,
                    record.model_id,
                    reservation_id,
                    reservation_credential,
                ),
                deadline,
            )
            if "error" in eligibility:
                return await self._fail_task(
                    record,
                    self._manager_failure(eligibility, reservation=True),
                )
            model_key = (record.instance_id, record.model_id)
            if (
                model_key in self._active_models
                or model_key in self._unresolved_models
            ):
                return await self._fail_task(
                    record,
                    self._failure(
                        "INSTANCE_BUSY",
                        "admission",
                        "Another execution or unresolved request protects the selected model.",
                        retry_safe=True,
                    ),
                )
            if eligibility.get("eligibility") != "ELIGIBLE":
                if record.allow_model_lifecycle_changes:
                    return await self._fail_task(
                        record,
                        self._eligibility_failure(eligibility),
                    )
                if eligibility.get("eligibility") == "UNKNOWN":
                    return await self._fail_restricted_residency(
                        record,
                        observed_model_state=self._observed_model_state(eligibility),
                        reason_code=str(eligibility.get("reason_code", "UNKNOWN")),
                        uncertain=True,
                    )
                if eligibility.get("model_loaded") is not True:
                    reason_code = str(eligibility.get("reason_code", "UNKNOWN"))
                    definitive_not_loaded = (
                        eligibility.get("loading_required") is True
                        or reason_code == "MODEL_NOT_INSTALLED"
                    )
                    return await self._fail_restricted_residency(
                        record,
                        observed_model_state=self._observed_model_state(eligibility),
                        reason_code=reason_code,
                        uncertain=not definitive_not_loaded,
                    )
                return await self._fail_task(
                    record,
                    self._eligibility_failure(eligibility),
                )

            restricted_reservation_active = False
            if not record.allow_model_lifecycle_changes:
                record.observed_model_state = "LOADED"
                if eligibility.get("model_loaded") is not True:
                    reason_code = str(eligibility.get("reason_code", "UNKNOWN"))
                    definitive_not_loaded = (
                        eligibility.get("loading_required") is True
                        or reason_code == "MODEL_NOT_INSTALLED"
                    )
                    return await self._fail_restricted_residency(
                        record,
                        observed_model_state=self._observed_model_state(eligibility),
                        reason_code=reason_code,
                        uncertain=not definitive_not_loaded,
                    )

                if record.reservation_status == "RESERVED":
                    activated = self.reservation_manager.activate_reservation(
                        reservation_id,
                        reservation_credential,
                    )
                    if "error" in activated:
                        return await self._fail_task(
                            record,
                            self._manager_failure(activated, reservation=True),
                        )
                    record.reservation_status = activated.get("reservation_state")
                elif record.reservation_status != "ACTIVE":
                    return await self._fail_task(
                        record,
                        self._failure(
                            "RESERVATION_INVALID",
                            "reservation",
                            "The reservation is not in a state that can execute inference.",
                            retry_safe=False,
                        ),
                    )
                restricted_reservation_active = True

                try:
                    final_inventory = await self._await_before_deadline(
                        self.reservation_manager.inventory_adapter.list_models(instance),
                        deadline,
                    )
                except TimeoutError:
                    return await self._fail_restricted_residency(
                        record,
                        observed_model_state="UNKNOWN",
                        reason_code="MODEL_INVENTORY_TIMEOUT",
                        uncertain=True,
                    )

                models = final_inventory.get("models")
                if "error" in final_inventory or not isinstance(models, list):
                    return await self._fail_restricted_residency(
                        record,
                        observed_model_state="UNKNOWN",
                        reason_code="MODEL_INVENTORY_UNKNOWN",
                        uncertain=True,
                    )
                selected_model = next(
                    (
                        model
                        for model in models
                        if isinstance(model, dict)
                        and model.get("model_id") == record.model_id
                    ),
                    None,
                )
                final_model_state = (
                    selected_model.get("state")
                    if selected_model is not None
                    else None
                )
                record.observed_model_state = (
                    str(final_model_state)
                    if final_model_state is not None
                    else "NOT_PRESENT"
                )
                if final_model_state != ModelState.LOADED:
                    try:
                        final_eligibility = await self._await_before_deadline(
                            self.reservation_manager.model_load_eligibility(
                                record.instance_id,
                                record.model_id,
                                reservation_id,
                                reservation_credential,
                            ),
                            deadline,
                        )
                    except TimeoutError:
                        return await self._fail_restricted_residency(
                            record,
                            observed_model_state=record.observed_model_state,
                            reason_code="MODEL_STATE_UNKNOWN",
                            uncertain=True,
                        )
                    reason_code = str(
                        final_eligibility.get(
                            "reason_code",
                            "MODEL_STATE_UNKNOWN",
                        )
                    )
                    if (
                        "error" in final_eligibility
                        or final_eligibility.get("eligibility") == "UNKNOWN"
                        or reason_code
                        in {"MODEL_LOADING", "MODEL_UNLOADING", "RECOVERY_REQUIRED"}
                    ):
                        return await self._fail_restricted_residency(
                            record,
                            observed_model_state=record.observed_model_state,
                            reason_code=reason_code,
                            uncertain=True,
                        )
                    if final_model_state == ModelState.INSTALLED or selected_model is None:
                        return await self._fail_restricted_residency(
                            record,
                            observed_model_state=record.observed_model_state,
                            reason_code=(
                                "MODEL_NOT_LOADED"
                                if selected_model is not None
                                else "MODEL_NOT_INSTALLED"
                            ),
                            uncertain=False,
                        )
                    return await self._fail_restricted_residency(
                        record,
                        observed_model_state=record.observed_model_state,
                        reason_code=reason_code,
                        uncertain=True,
                    )

            if (
                record.allow_model_lifecycle_changes
                and not eligibility.get("model_loaded")
            ):
                load_timeout = self._model_load_timeout(
                    deadline,
                    instance.connection_timeout_seconds,
                )
                if load_timeout <= 0:
                    return await self._fail_task(
                        record,
                        self._failure(
                            "TASK_TIMEOUT",
                            "timeout",
                            "Insufficient overall-task time remains to load the selected model safely.",
                            retry_safe=True,
                        ),
                    )
                self._transition(record, "LOADING")
                load_result = await self.reservation_manager.load_model(
                    record.instance_id,
                    record.model_id,
                    reservation_id,
                    reservation_credential,
                    load_timeout,
                )
                record.reservation_status = load_result.get("reservation_status")
                load_state = load_result.get("operation_status")
                if load_state not in {"READY", "ALREADY_LOADED"}:
                    attempted = bool(load_result.get("loading_attempted"))
                    uncertain = load_state == "RECOVERY_REQUIRED" or (
                        attempted
                        and load_state
                        in {"LOADING", "TIMED_OUT", "READINESS_UNKNOWN"}
                    )
                    return await self._fail_task(
                        record,
                        self._failure(
                            "RECOVERY_REQUIRED" if uncertain else "MODEL_LOAD_BLOCKED",
                            "model",
                            "The selected model did not reach confirmed ready state.",
                            outcome_definitive=not uncertain,
                            retry_safe=not uncertain,
                            reconciliation_required=uncertain,
                            details={
                                "operation_status": load_state,
                                "reason_code": load_result.get("reason_code"),
                                "loading_attempted": attempted,
                                "gateway_unloaded_models": load_result.get(
                                    "gateway_unloaded_models",
                                    [],
                                ),
                            },
                        ),
                        state="RECOVERY_REQUIRED" if uncertain else "FAILED",
                        release=not uncertain,
                    )

            remaining = self._remaining(deadline)
            if remaining <= 0:
                return await self._fail_task(
                    record,
                    self._failure(
                        "TASK_TIMEOUT",
                        "timeout",
                        "The overall task deadline expired before model readiness was confirmed.",
                        retry_safe=True,
                    ),
                )
            try:
                ready, readiness_reason = await asyncio.wait_for(
                    self.reservation_manager.loading_adapter.confirm_v1_loaded(
                        instance,
                        record.model_id,
                        min(remaining, instance.connection_timeout_seconds),
                        self.reservation_manager.authorization_headers(instance),
                    ),
                    timeout=min(remaining, instance.connection_timeout_seconds),
                )
            except (TimeoutError, ValueError, httpx.HTTPError):
                ready, readiness_reason = False, "READINESS_UNKNOWN"
            if not ready:
                if not record.allow_model_lifecycle_changes:
                    return await self._fail_restricted_residency(
                        record,
                        observed_model_state=record.observed_model_state or "UNKNOWN",
                        reason_code=readiness_reason,
                        uncertain=True,
                    )
                return await self._fail_task(
                    record,
                    self._failure(
                        "TASK_TIMEOUT"
                        if self._remaining(deadline) <= 0
                        else "MODEL_LOAD_BLOCKED",
                        "timeout"
                        if self._remaining(deadline) <= 0
                        else "model",
                        "The exact selected model could not be confirmed through the OpenAI-compatible model inventory.",
                        retry_safe=True,
                        details={"reason_code": readiness_reason},
                    ),
                )

            model_key = (record.instance_id, record.model_id)
            if model_key in self._active_models or model_key in self._unresolved_models:
                return await self._fail_task(
                    record,
                    self._failure(
                        "INSTANCE_BUSY",
                        "admission",
                        "Another execution or unresolved request protects the selected model.",
                        retry_safe=True,
                    ),
                )

            if not restricted_reservation_active:
                reservation_status = record.reservation_status
                if reservation_status == "RESERVED":
                    activated = self.reservation_manager.activate_reservation(
                        reservation_id,
                        reservation_credential,
                    )
                    if "error" in activated:
                        return await self._fail_task(
                            record,
                            self._manager_failure(activated, reservation=True),
                        )
                    record.reservation_status = activated.get("reservation_state")
                elif reservation_status != "ACTIVE":
                    return await self._fail_task(
                        record,
                        self._failure(
                            "RESERVATION_INVALID",
                            "reservation",
                            "The reservation is not in a state that can execute inference.",
                            retry_safe=False,
                        ),
                    )

            self._active_models.add(model_key)
            self.reservation_manager.set_inference_operation(
                record.instance_id,
                record.model_id,
                "ACTIVE",
            )
            self._transition(record, "RUNNING")
            record.started_at = self._now()
            record.inference_started = True
            remaining = self._remaining(deadline)
            if remaining <= 0:
                self._resolve_inference(record, model_key)
                return await self._fail_task(
                    record,
                    self._failure(
                        "TASK_TIMEOUT",
                        "timeout",
                        "The overall task deadline expired before inference began.",
                        retry_safe=True,
                    ),
                )

            try:
                record.inference_attempted = True
                inference_result = await self.inference_adapter.execute(
                    instance,
                    record.model_id,
                    prompt,
                    max_output_tokens,
                    min(remaining, instance.inference_timeout_seconds),
                    self.limits.max_response_bytes,
                    json_schema if output_mode == "json" else None,
                )
            except InferenceExecutionError as exc:
                if exc.reconciliation_required or not exc.outcome_definitive:
                    self._mark_inference_uncertain(
                        record,
                        model_key,
                        exc.code,
                        exc.category,
                        exc.reason,
                        retry_safe=exc.retry_safe,
                        http_status=exc.http_status,
                    )
                    return self._submission_response(record)
                self._resolve_inference(record, model_key)
                return await self._fail_task(
                    record,
                    self._failure(
                        exc.code,
                        exc.category,
                        exc.reason,
                        outcome_definitive=True,
                        retry_safe=exc.retry_safe,
                        reconciliation_required=False,
                        details=(
                            {"http_status": exc.http_status}
                            if exc.http_status is not None
                            else None
                        ),
                    ),
                )

            if inference_result.finish_reason == "length":
                self._resolve_inference(record, model_key)
                return await self._fail_task(
                    record,
                    self._failure(
                        "OUTPUT_LIMIT_EXCEEDED",
                        "output",
                        "The model stopped at the configured output-token limit.",
                        retry_safe=False,
                        details={
                            "finish_reason": inference_result.finish_reason,
                            "response_bytes": inference_result.response_bytes,
                        },
                    ),
                )
            if not inference_result.content:
                self._resolve_inference(record, model_key)
                return await self._fail_task(
                    record,
                    self._failure(
                        "INVALID_OUTPUT",
                        "output",
                        "The inference endpoint returned empty model content.",
                        retry_safe=False,
                    ),
                )

            output: str | dict[str, Any] | list[Any] | int | float | bool
            if output_mode == "json":
                output, output_failure = self._validate_json_output(
                    inference_result.content,
                    json_schema,
                )
                if self._remaining(deadline) <= 0:
                    self._resolve_inference(record, model_key)
                    return await self._fail_task(
                        record,
                        self._failure(
                            "TASK_TIMEOUT",
                            "timeout",
                            "The overall task deadline expired during output validation.",
                            retry_safe=False,
                        ),
                    )
                if output_failure is not None:
                    self._resolve_inference(record, model_key)
                    return await self._fail_task(record, output_failure)
            else:
                output = inference_result.content
                if self._remaining(deadline) <= 0:
                    self._resolve_inference(record, model_key)
                    return await self._fail_task(
                        record,
                        self._failure(
                            "TASK_TIMEOUT",
                            "timeout",
                            "The overall task deadline expired before the result could be returned.",
                            retry_safe=False,
                        ),
                    )

            self._resolve_inference(record, model_key)
            record.result = output
            record.execution = self._execution_metadata(inference_result)
            self._transition(record, "COMPLETED")
            record.completed_at = self._now()
            await self._release_owned_reservation(
                record,
                reservation_id,
                reservation_credential,
                gateway_owned,
            )
            record.owner_credential = None
            return self._submission_response(record)
        except TimeoutError:
            await self._recover_gateway_reservation(record, gateway_owned)
            if (
                not record.allow_model_lifecycle_changes
                and record.reservation_id is not None
            ):
                return await self._fail_restricted_residency(
                    record,
                    observed_model_state=record.observed_model_state or "UNKNOWN",
                    reason_code="MODEL_STATE_UNKNOWN",
                    uncertain=True,
                )
            return await self._fail_task(
                record,
                self._failure(
                    "TASK_TIMEOUT",
                    "timeout",
                    "The overall task deadline expired before inference began.",
                    retry_safe=True,
                ),
            )
        except asyncio.CancelledError:
            if record.inference_started:
                self._mark_inference_uncertain(
                    record,
                    (record.instance_id, record.model_id),
                    "INFERENCE_CANCELLED_UNCONFIRMED",
                    "cancellation",
                    "The MCP request ended while inference may still be running.",
                    retry_safe=False,
                )
            elif not record.allow_model_lifecycle_changes:
                await self._recover_gateway_reservation(record, gateway_owned)
                if record.reservation_id is not None:
                    await self._fail_restricted_residency(
                        record,
                        observed_model_state=record.observed_model_state or "UNKNOWN",
                        reason_code="MODEL_STATE_UNKNOWN",
                        uncertain=True,
                    )
                else:
                    await self._fail_task(
                        record,
                        self._failure(
                            "TASK_INTERRUPTED",
                            "cancellation",
                            "The MCP request ended before restricted model residency was confirmed.",
                            retry_safe=False,
                        ),
                    )
            elif record.state == "LOADING":
                operation = self.reservation_manager.loading_operation_status(
                    record.reservation_id or "",
                    record.model_id,
                )
                attempted = bool(
                    operation and operation.get("loading_attempted")
                )
                operation_state = (
                    operation.get("operation_status") if operation else None
                )
                uncertain = attempted and operation_state in {
                    "LOADING",
                    "TIMED_OUT",
                    "READINESS_UNKNOWN",
                    "RECOVERY_REQUIRED",
                }
                if uncertain:
                    await self._fail_task(
                        record,
                        self._failure(
                            "RECOVERY_REQUIRED",
                            "cancellation",
                            "The task ended during a model-load request; runtime reconciliation is required.",
                            outcome_definitive=False,
                            retry_safe=False,
                            reconciliation_required=True,
                        ),
                        state="RECOVERY_REQUIRED",
                        release=False,
                    )
                else:
                    await self._fail_task(
                        record,
                        self._failure(
                            "TASK_INTERRUPTED",
                            "cancellation",
                            "The task ended before a model-load request was sent.",
                            retry_safe=True,
                        ),
                    )
            else:
                await self._recover_gateway_reservation(record, gateway_owned)
                await self._fail_task(
                    record,
                    self._failure(
                        "TASK_INTERRUPTED",
                        "cancellation",
                        "The MCP request ended before inference began.",
                        retry_safe=True,
                    ),
                )
            raise

    def _validate_request(
        self,
        record: TaskRecord,
        prompt: str,
        output_mode: str,
        timeout_seconds: float,
        max_output_tokens: int,
        json_schema: dict[str, Any] | None,
        reservation_id: str | None,
        owner_credential: str | None,
    ) -> dict[str, Any] | None:
        if (
            not isinstance(record.instance_id, str)
            or not record.instance_id.strip()
            or len(record.instance_id) > 256
        ):
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "An explicit instance ID is required.",
                retry_safe=True,
            )
        if (
            not isinstance(record.model_id, str)
            or not record.model_id.strip()
            or len(record.model_id) > 512
        ):
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "An explicit model ID is required.",
                retry_safe=True,
            )
        if not isinstance(prompt, str) or not prompt.strip():
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "Prompt must contain non-whitespace text.",
                retry_safe=True,
            )
        try:
            prompt_bytes = prompt.encode("utf-8")
        except UnicodeEncodeError:
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "Prompt contains invalid Unicode text.",
                retry_safe=True,
            )
        if len(prompt_bytes) > self.limits.max_prompt_bytes:
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "Prompt exceeds the configured byte limit.",
                retry_safe=True,
                details={"max_prompt_bytes": self.limits.max_prompt_bytes},
            )
        if output_mode not in {"text", "json"}:
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "Output mode must be text or json.",
                retry_safe=True,
            )
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0
            or timeout_seconds > self.limits.max_task_duration_seconds
        ):
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "Task timeout must be positive and within the configured maximum.",
                retry_safe=True,
                details={
                    "max_task_duration_seconds": self.limits.max_task_duration_seconds,
                },
            )
        if (
            isinstance(max_output_tokens, bool)
            or not isinstance(max_output_tokens, int)
            or max_output_tokens <= 0
            or max_output_tokens > self.limits.max_output_tokens
        ):
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "Output-token limit must be positive and within the configured maximum.",
                retry_safe=True,
                details={"max_output_tokens": self.limits.max_output_tokens},
            )
        if (reservation_id is None) != (owner_credential is None):
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "Reservation ID and owner credential must be supplied together.",
                retry_safe=True,
            )
        if reservation_id is not None and (
            not isinstance(reservation_id, str)
            or len(reservation_id) > 256
            or not reservation_id.strip()
            or not isinstance(owner_credential, str)
            or len(owner_credential) > 4096
            or not owner_credential.strip()
        ):
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "Reservation ID and owner credential must be non-empty.",
                retry_safe=True,
            )
        if output_mode == "json" and json_schema is None:
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "JSON output requires a caller-supplied JSON Schema.",
                retry_safe=True,
            )
        if output_mode == "text" and json_schema is not None:
            return self._failure(
                "INVALID_REQUEST",
                "validation",
                "A JSON Schema is only supported with JSON output mode.",
                retry_safe=True,
            )
        if json_schema is not None:
            if not isinstance(json_schema, dict):
                return self._failure(
                    "INVALID_JSON_SCHEMA",
                    "schema",
                    "The supplied schema must be a JSON object.",
                    retry_safe=True,
                )
            try:
                schema_bytes = json.dumps(
                    json_schema,
                    ensure_ascii=True,
                    allow_nan=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            except (TypeError, ValueError):
                return self._failure(
                    "INVALID_JSON_SCHEMA",
                    "schema",
                    "The supplied schema is not valid JSON data.",
                    retry_safe=True,
                )
            if len(schema_bytes) > self.limits.max_json_schema_bytes:
                return self._failure(
                    "INVALID_JSON_SCHEMA",
                    "schema",
                    "The supplied schema exceeds the configured byte limit.",
                    retry_safe=True,
                    details={
                        "max_json_schema_bytes": self.limits.max_json_schema_bytes,
                    },
                )
            try:
                validator_for(json_schema).check_schema(json_schema)
            except SchemaError as exc:
                return self._failure(
                    "INVALID_JSON_SCHEMA",
                    "schema",
                    str(exc.message)[:512],
                    retry_safe=True,
                )
        return None

    def _validate_json_output(
        self,
        content: str,
        json_schema: dict[str, Any] | None,
    ) -> tuple[
        str | dict[str, Any] | list[Any] | int | float | bool | None,
        dict[str, Any] | None,
    ]:
        try:
            content_bytes = content.encode("utf-8")
        except UnicodeEncodeError:
            return None, self._failure(
                "INVALID_OUTPUT",
                "output",
                "The model returned text containing invalid Unicode.",
                retry_safe=False,
            )
        if len(content_bytes) > self.limits.max_json_output_bytes:
            return None, self._failure(
                "OUTPUT_LIMIT_EXCEEDED",
                "output",
                "Structured model output exceeds the configured byte limit.",
                retry_safe=False,
                details={
                    "max_json_output_bytes": self.limits.max_json_output_bytes,
                    "actual_bytes": len(content_bytes),
                },
            )
        try:
            parsed = json.loads(content, parse_constant=self._reject_json_constant)
        except json.JSONDecodeError as exc:
            return None, self._failure(
                "INVALID_OUTPUT",
                "output",
                "The model returned malformed JSON.",
                retry_safe=False,
                details={"line": exc.lineno, "column": exc.colno},
            )
        except ValueError:
            return None, self._failure(
                "INVALID_OUTPUT",
                "output",
                "The model returned a non-standard JSON numeric value.",
                retry_safe=False,
            )
        try:
            json.dumps(parsed, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError, UnicodeEncodeError):
            return None, self._failure(
                "INVALID_OUTPUT",
                "output",
                "The model returned JSON that cannot be represented as valid UTF-8 output.",
                retry_safe=False,
            )
        if json_schema is None:
            return None, self._failure(
                "INVALID_REQUEST",
                "schema",
                "JSON output has no schema to validate against.",
                retry_safe=False,
            )
        validator = validator_for(json_schema)(json_schema)
        errors = list(islice(validator.iter_errors(parsed), 8))
        if errors:
            return None, self._failure(
                "INVALID_OUTPUT",
                "schema_validation",
                "The model output did not satisfy the requested JSON Schema.",
                retry_safe=False,
                details={
                    "validation_errors": [
                        {
                            "instance_path": list(error.absolute_path),
                            "schema_path": list(error.absolute_schema_path),
                            "message": error.message[:512],
                        }
                        for error in errors
                    ],
                    "additional_errors_possible": len(errors) == 8,
                },
            )
        return parsed, None

    def _reject_json_constant(self, value: str) -> None:
        raise ValueError(f"Invalid JSON numeric constant: {value}")

    async def _fail_task(
        self,
        record: TaskRecord,
        failure: dict[str, Any],
        *,
        state: TaskState = "FAILED",
        release: bool = True,
    ) -> dict[str, Any]:
        if release and record.reservation_ownership == "gateway":
            await self._release_owned_reservation(
                record,
                record.reservation_id,
                self._reservation_credential(record),
                True,
            )
        if record.cleanup_error is not None:
            failure = dict(failure)
            failure["reconciliation_required"] = True
            failure["details"] = {
                **failure.get("details", {}),
                "reservation_cleanup": record.cleanup_error,
            }
            if record.cleanup_error["code"] == "RECOVERY_REQUIRED":
                failure["code"] = "RECOVERY_REQUIRED"
                state = "RECOVERY_REQUIRED"
        if not record.allow_model_lifecycle_changes:
            failure = dict(failure)
            details = dict(failure.get("details", {}))
            details.update(
                {
                    "allow_model_lifecycle_changes": False,
                    "observed_model_state": record.observed_model_state,
                    "loading_attempted": False,
                    "unloading_attempted": False,
                    "inference_attempted": record.inference_attempted,
                    "reservation_cleanup_status": record.reservation_status,
                }
            )
            failure["details"] = details
        record.failure = failure
        self._transition(record, state)
        if state == "FAILED":
            record.completed_at = self._now()
        if state != "RUNNING":
            record.owner_credential = None
        return self._submission_response(record)

    async def _fail_restricted_residency(
        self,
        record: TaskRecord,
        *,
        observed_model_state: str,
        reason_code: str,
        uncertain: bool,
    ) -> dict[str, Any]:
        record.observed_model_state = observed_model_state
        details = {
            "reason_code": reason_code,
            "allow_model_lifecycle_changes": False,
            "observed_model_state": observed_model_state,
            "loading_attempted": False,
            "unloading_attempted": False,
            "inference_attempted": record.inference_attempted,
        }
        if uncertain:
            model_key = (record.instance_id, record.model_id)
            self._unresolved_models.add(model_key)
            if record.reservation_id and record.owner_credential:
                protected = self.reservation_manager.mark_reservation_recovery_required(
                    record.reservation_id,
                    record.owner_credential,
                )
                if "error" in protected:
                    error = protected["error"]
                    record.cleanup_error = {
                        "code": str(error.get("code", "RECOVERY_PROTECTION_FAILED")),
                        "message": str(
                            error.get(
                                "message",
                                "Reservation recovery protection failed.",
                            )
                        ),
                    }
                else:
                    record.reservation_status = protected.get("reservation_state")
            return await self._fail_task(
                record,
                self._failure(
                    "RECOVERY_REQUIRED",
                    "model",
                    "The selected model's residency could not be established without a lifecycle change.",
                    outcome_definitive=False,
                    retry_safe=False,
                    reconciliation_required=True,
                    details=details,
                ),
                state="RECOVERY_REQUIRED",
                release=False,
            )
        return await self._fail_task(
            record,
            self._failure(
                "MODEL_NOT_LOADED",
                "model",
                "The explicitly selected model is not loaded; restricted tasks never load or unload models.",
                retry_safe=True,
                details=details,
            ),
        )

    def _observed_model_state(self, eligibility: dict[str, Any]) -> str:
        if eligibility.get("model_loaded") is True:
            return ModelState.LOADED.value
        if eligibility.get("loading_required") is True:
            return ModelState.INSTALLED.value
        reason_code = eligibility.get("reason_code")
        if reason_code == "MODEL_NOT_INSTALLED":
            return "NOT_PRESENT"
        return str(reason_code or ModelState.UNKNOWN.value)

    async def _release_owned_reservation(
        self,
        record: TaskRecord,
        reservation_id: str | None,
        owner_credential: str | None,
        gateway_owned: bool,
    ) -> None:
        if not gateway_owned or reservation_id is None or owner_credential is None:
            return
        result = await self.reservation_manager.release_reservation(
            reservation_id,
            owner_credential,
        )
        record.reservation_status = result.get("reservation_state")
        if "error" in result:
            error = result["error"]
            record.cleanup_error = {
                "code": str(error.get("code", "RESERVATION_RELEASE_FAILED")),
                "message": str(error.get("message", "Reservation release failed.")),
            }
        record.owner_credential = None

    async def _recover_gateway_reservation(
        self,
        record: TaskRecord,
        gateway_owned: bool,
    ) -> None:
        if not gateway_owned or record.reservation_id is not None:
            return
        result = self.reservation_manager.reservation_for_task(record.task_id)
        if "error" in result:
            return
        reservation_id = result.get("reservation_id")
        credential = result.get("owner_credential")
        if not isinstance(reservation_id, str) or not isinstance(credential, str):
            return
        record.reservation_id = reservation_id
        record.owner_credential = credential
        record.reservation_ownership = "gateway"
        record.reservation_status = result.get("reservation_state")

    def _reservation_credential(self, record: TaskRecord) -> str | None:
        return record.owner_credential

    def _resolve_inference(
        self,
        record: TaskRecord,
        model_key: tuple[str, str],
    ) -> None:
        self._active_models.discard(model_key)
        self.reservation_manager.set_inference_operation(
            record.instance_id,
            record.model_id,
            "RESOLVED",
        )
        record.inference_started = False

    def _mark_inference_uncertain(
        self,
        record: TaskRecord,
        model_key: tuple[str, str],
        code: str,
        category: str,
        reason: str,
        *,
        retry_safe: bool,
        http_status: int | None = None,
    ) -> None:
        self._active_models.discard(model_key)
        self._unresolved_models.add(model_key)
        self.reservation_manager.set_inference_operation(
            record.instance_id,
            record.model_id,
            "RECOVERY_REQUIRED",
        )
        if record.reservation_id:
            credential = self._reservation_credential(record)
            if credential:
                protected = self.reservation_manager.mark_reservation_recovery_required(
                    record.reservation_id,
                    credential,
                )
                if "error" in protected:
                    record.cleanup_error = {
                        "code": str(
                            protected["error"].get(
                                "code",
                                "RECOVERY_PROTECTION_FAILED",
                            )
                        ),
                        "message": str(
                            protected["error"].get(
                                "message",
                                "Reservation recovery protection failed.",
                            )
                        ),
                    }
                else:
                    record.reservation_status = protected.get("reservation_state")
        details = {"http_status": http_status} if http_status is not None else {}
        if not record.allow_model_lifecycle_changes:
            details.update(
                {
                    "allow_model_lifecycle_changes": False,
                    "observed_model_state": record.observed_model_state,
                    "loading_attempted": False,
                    "unloading_attempted": False,
                    "inference_attempted": record.inference_attempted,
                    "reservation_cleanup_status": record.reservation_status,
                }
            )
        failure = self._failure(
            code,
            category,
            reason,
            outcome_definitive=False,
            retry_safe=retry_safe,
            reconciliation_required=True,
            details=details or None,
        )
        record.failure = failure
        self._transition(
            record,
            "TIMED_OUT" if code == "INFERENCE_TIMEOUT" else "RECOVERY_REQUIRED",
        )
        record.inference_started = False
        record.owner_credential = None

    async def _await_before_deadline(self, awaitable: Any, deadline: float) -> Any:
        remaining = self._remaining(deadline)
        if remaining <= 0:
            raise TimeoutError
        return await asyncio.wait_for(awaitable, timeout=remaining)

    def _model_load_timeout(
        self,
        deadline: float,
        connection_timeout_seconds: float,
    ) -> float:
        remaining = self._remaining(deadline)
        loading_budget = (remaining - 7 * connection_timeout_seconds) / 2
        if loading_budget <= 0:
            return 0
        return min(self.limits.max_model_load_seconds, loading_budget)

    def _remaining(self, deadline: float) -> float:
        return max(0.0, deadline - self._monotonic())

    def _manager_failure(
        self,
        result: dict[str, Any],
        *,
        reservation: bool,
    ) -> dict[str, Any]:
        error = result.get("error")
        source_code = error.get("code") if isinstance(error, dict) else "UNKNOWN"
        mapping = {
            "INSTANCE_NOT_FOUND": "INSTANCE_UNAVAILABLE",
            "INSTANCE_DISABLED": "INSTANCE_UNAVAILABLE",
            "INSTANCE_OFFLINE": "INSTANCE_UNAVAILABLE",
            "INSTANCE_BUSY": "INSTANCE_BUSY",
            "MODEL_NOT_FOUND": "MODEL_NOT_INSTALLED",
            "MODEL_NOT_INSTALLED": "MODEL_NOT_INSTALLED",
            "RESERVATION_OWNER_MISMATCH": "RESERVATION_OWNER_MISMATCH",
            "RECOVERY_REQUIRED": "RECOVERY_REQUIRED",
        }
        if source_code in mapping:
            code = mapping[source_code]
        elif reservation or str(source_code).startswith("RESERVATION"):
            code = "RESERVATION_INVALID"
        else:
            code = "MODEL_LOAD_BLOCKED"
        message = (
            error.get("message")
            if isinstance(error, dict)
            else "The reservation or model readiness check failed."
        )
        return self._failure(
            code,
            "reservation" if reservation else "model",
            str(message),
            retry_safe=code not in {"RECOVERY_REQUIRED", "RESERVATION_OWNER_MISMATCH"},
            reconciliation_required=code == "RECOVERY_REQUIRED",
            details={
                "source_code": source_code,
                "admission_evidence": result.get("admission_evidence"),
                "reason_code": result.get("reason_code"),
            },
        )

    def _eligibility_failure(self, eligibility: dict[str, Any]) -> dict[str, Any]:
        reason = eligibility.get("reason_code")
        if reason == "MODEL_NOT_INSTALLED":
            code = "MODEL_NOT_INSTALLED"
        elif reason == "INSTANCE_OFFLINE":
            code = "INSTANCE_UNAVAILABLE"
        elif reason == "RECOVERY_REQUIRED":
            code = "RECOVERY_REQUIRED"
        else:
            code = "MODEL_LOAD_BLOCKED"
        return self._failure(
            code,
            "model",
            "The selected model is not eligible for task execution.",
            retry_safe=code not in {"RECOVERY_REQUIRED"},
            reconciliation_required=code == "RECOVERY_REQUIRED",
            details={
                "reason_code": reason,
                "eligibility": eligibility.get("eligibility"),
                "resource_assessment": eligibility.get("resource_assessment"),
                "resource_evidence": eligibility.get("resource_evidence"),
                "protected_models": eligibility.get("protected_models", []),
            },
        )

    def _execution_metadata(self, result: InferenceResult) -> dict[str, Any]:
        return {
            "finish_reason": result.finish_reason,
            "response_bytes": result.response_bytes,
            "usage": result.usage,
        }

    def _failure(
        self,
        code: str,
        category: str,
        reason: str,
        *,
        outcome_definitive: bool = True,
        retry_safe: bool = False,
        reconciliation_required: bool = False,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        failure: dict[str, Any] = {
            "code": code,
            "category": category,
            "message": reason,
            "outcome_definitive": outcome_definitive,
            "retry_safe": retry_safe,
            "reconciliation_required": reconciliation_required,
        }
        if details:
            failure["details"] = details
        return failure

    def _standalone_error(
        self,
        task_id: str | None,
        instance_id: str | None,
        model_id: str | None,
        code: str,
        category: str,
        reason: str,
        *,
        retry_safe: bool,
    ) -> dict[str, Any]:
        return {
            "task_id": task_id,
            "instance_id": instance_id,
            "model_id": model_id,
            "task_state": "FAILED",
            "error": self._failure(
                code,
                category,
                reason,
                retry_safe=retry_safe,
            ),
        }

    def _status_fields(self, record: TaskRecord) -> dict[str, Any]:
        response = {
            "task_id": record.task_id,
            "instance_id": record.instance_id,
            "model_id": record.model_id,
            "task_state": record.state,
            "submitted_at": record.submitted_at,
            "started_at": record.started_at,
            "completed_at": record.completed_at,
            "failure_category": (
                record.failure.get("category") if record.failure else None
            ),
            "failure_reason": (
                record.failure.get("message") if record.failure else None
            ),
            "outcome_definitive": (
                bool(record.failure.get("outcome_definitive"))
                if record.failure
                else record.state in {"COMPLETED", "FAILED"}
            ),
            "reconciliation_required": (
                bool(record.failure.get("reconciliation_required"))
                if record.failure
                else record.cleanup_error is not None
            ),
            "reservation_id": record.reservation_id,
            "reservation_ownership": record.reservation_ownership,
            "reservation_status": record.reservation_status,
            "allow_model_lifecycle_changes": record.allow_model_lifecycle_changes,
        }
        if not record.allow_model_lifecycle_changes:
            response.update(
                observed_model_state=record.observed_model_state,
                loading_attempted=False,
                unloading_attempted=False,
                inference_attempted=record.inference_attempted,
            )
        return response

    def _status_response(self, record: TaskRecord) -> dict[str, Any]:
        response = self._status_fields(record)
        if record.failure is not None:
            response["error"] = record.failure
        if record.cleanup_error is not None:
            response["cleanup_error"] = record.cleanup_error
        return response

    def _submission_response(
        self,
        record: TaskRecord,
        *,
        duplicate: bool = False,
    ) -> dict[str, Any]:
        response = self._status_response(record)
        if record.state == "COMPLETED":
            response["result"] = record.result
            response["output_mode"] = record.output_mode
            response["execution"] = record.execution
        if duplicate:
            response["duplicate"] = True
        return response

    def _fingerprint(
        self,
        instance_id: str,
        model_id: str,
        prompt: str,
        output_mode: str,
        timeout_seconds: float,
        max_output_tokens: int,
        json_schema: dict[str, Any] | None,
        reservation_id: str | None,
        owner_credential: str | None,
        allow_model_lifecycle_changes: bool,
    ) -> str:
        request = {
            "instance_id": instance_id,
            "model_id": model_id,
            "prompt": prompt,
            "output_mode": output_mode,
            "timeout_seconds": timeout_seconds,
            "max_output_tokens": max_output_tokens,
            "json_schema": json_schema,
            "reservation_id": reservation_id,
            "owner_credential": owner_credential,
            "allow_model_lifecycle_changes": allow_model_lifecycle_changes,
        }
        serialized = json.dumps(
            request,
            sort_keys=True,
            ensure_ascii=True,
            allow_nan=True,
            separators=(",", ":"),
            default=str,
        ).encode("utf-8")
        return hashlib.sha256(serialized).hexdigest()

    def _now(self) -> str:
        return datetime.now(UTC).isoformat()

    def _transition(self, record: TaskRecord, state: TaskState) -> None:
        if state not in _TASK_TRANSITIONS[record.state]:
            raise RuntimeError(
                f"Invalid task state transition: {record.state} -> {state}"
            )
        record.state = state
