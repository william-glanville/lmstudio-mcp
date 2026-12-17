import asyncio
import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx

from lmstudio_mcp.health import HealthResult, HealthState
from lmstudio_mcp.inference import (
    InferenceAdapter,
    InferenceExecutionError,
    InferenceResult,
)
from lmstudio_mcp.loading import LoadingAdapter
from lmstudio_mcp.registry import InstanceConfig, InstanceRegistry
from lmstudio_mcp.reservations import ReservationManager
from lmstudio_mcp.tasks import TaskManager

MODEL_ID = "publisher/model"
BASE_URL = "http://127.0.0.1:1234"


def make_instance(**overrides) -> InstanceConfig:
    values = {
        "instance_id": "test-primary",
        "display_name": "Test instance",
        "base_url": BASE_URL,
        "enabled": True,
        "authentication_mode": "none",
        "credential_env": None,
        "connection_timeout_seconds": 5,
        "inference_timeout_seconds": 180,
        "max_concurrent_tasks": 1,
        "allow_automatic_loading": True,
        "allow_automatic_unloading": False,
        "operating_mode": "TRUSTED_EXCLUSIVE",
        "tags": ["test"],
    }
    values.update(overrides)
    return InstanceConfig.model_validate(values)


class OnlineHealth:
    async def check(self, instance):
        return HealthResult(instance.instance_id, HealthState.ONLINE)


class Inventory:
    def __init__(self, models):
        self.models = models

    async def list_models(self, instance):
        models = self.models.get(instance.instance_id, self.models)
        if not isinstance(models, dict):
            models = self.models
        return {
            "instance_id": instance.instance_id,
            "models": [
                {
                    "instance_id": instance.instance_id,
                    "model_id": model_id,
                    "state": state,
                    "openai_compatible": True,
                }
                for model_id, state in models.items()
            ],
        }


class ReadyLoading:
    def __init__(self, loaded=None, *, models=None):
        self.loaded = set(loaded or ())
        self.models = models
        self.load_calls = 0
        self.unload_calls = 0
        self.last_call = None
        self.load_error = None
        self.load_error_state = None
        self.load_response = None
        self.unload_error = None

    def _model_states(self, instance):
        if self.models is None:
            return None
        models = self.models.get(instance.instance_id, self.models)
        return models if isinstance(models, dict) else self.models

    def _loaded_ids(self, instance):
        models = self._model_states(instance)
        if models is not None:
            return {
                model_id for model_id, state in models.items() if state == "LOADED"
            }
        return self.loaded

    def _set_model_state(self, instance, model_id, state):
        models = self._model_states(instance)
        if models is not None:
            models[model_id] = state
        if state == "LOADED":
            self.loaded.add(model_id)
        else:
            self.loaded.discard(model_id)

    async def confirm_v1_loaded(
        self,
        instance,
        model_id,
        timeout_seconds,
        headers,
    ):
        self.last_call = (instance, timeout_seconds, headers)
        ready = model_id in self._loaded_ids(instance)
        return ready, "READY" if ready else "NOT_READY"

    async def confirm_v1_unloaded(
        self,
        instance,
        model_id,
        timeout_seconds,
        headers,
    ):
        self.last_call = (instance, timeout_seconds, headers)
        unloaded = model_id not in self._loaded_ids(instance)
        return unloaded, "READY" if unloaded else "NOT_READY"

    async def v1_loaded_ids(self, instance, timeout_seconds, headers):
        self.last_call = (instance, timeout_seconds, headers)
        return sorted(self._loaded_ids(instance)), 200

    async def post_unload(self, instance, model_id, timeout_seconds, headers):
        self.unload_calls += 1
        self.last_call = (instance, timeout_seconds, headers)
        if self.unload_error is not None:
            raise self.unload_error
        self._set_model_state(instance, model_id, "INSTALLED")
        return httpx.Response(200, json={"instance_id": model_id})

    async def post_load(self, instance, model_id, timeout_seconds, headers):
        self.load_calls += 1
        self.last_call = (instance, timeout_seconds, headers)
        if self.load_error is not None:
            if self.load_error_state is not None:
                self._set_model_state(instance, model_id, self.load_error_state)
            raise self.load_error
        if self.load_response is not None:
            return self.load_response
        self._set_model_state(instance, model_id, "LOADED")
        return httpx.Response(
            200,
            json={"status": "loaded", "instance_id": model_id},
        )


class FakeInference:
    def __init__(self, result=None, error=None, started=None, release=None):
        self.result = result or InferenceResult("answer", "stop", None, 100)
        self.error = error
        self.started = started
        self.release = release
        self.calls = 0
        self.last_call = None

    async def execute(self, *_args, **_kwargs):
        self.calls += 1
        self.last_call = (_args, _kwargs)
        if self.started is not None:
            self.started.set()
        if self.release is not None:
            await self.release.wait()
        if self.error is not None:
            raise self.error
        return self.result


def make_manager(
    *,
    models=None,
    max_concurrent_tasks=1,
    allow_automatic_loading=True,
    allow_automatic_unloading=False,
    lifecycle_policy="RETAIN_LOADED",
    resource_evidence="UNKNOWN",
    inference=None,
):
    instance = make_instance(
        max_concurrent_tasks=max_concurrent_tasks,
        allow_automatic_loading=allow_automatic_loading,
        allow_automatic_unloading=allow_automatic_unloading,
        model_lifecycle_policy=lifecycle_policy,
    )
    if models is None:
        models = {MODEL_ID: "LOADED"}
    initial_models = models.get(instance.instance_id, models)
    if not isinstance(initial_models, dict):
        initial_models = models
    loading = ReadyLoading(
        (
            model_id
            for model_id, state in initial_models.items()
            if state == "LOADED"
        ),
        models=models,
    )
    reservation_manager = ReservationManager(
        InstanceRegistry(instances=[instance]),
        health_adapter=OnlineHealth(),
        inventory_adapter=Inventory(models),
        loading_adapter=loading,
    )
    reservation_manager.set_resource_evidence(instance.instance_id, resource_evidence)
    fake_inference = inference or FakeInference()
    return (
        reservation_manager,
        TaskManager(reservation_manager, fake_inference),
        fake_inference,
        loading,
    )


def request(**overrides):
    values = {
        "task_id": "task-1",
        "instance_id": "test-primary",
        "model_id": MODEL_ID,
        "prompt": "Answer briefly.",
        "output_mode": "text",
        "timeout_seconds": 20,
        "max_output_tokens": 128,
    }
    values.update(overrides)
    return values


@pytest.mark.asyncio
async def test_text_submission_completes_releases_and_deduplicates():
    reservation_manager, tasks, inference, _ = make_manager(
        inference=FakeInference(InferenceResult("hello", "stop", {"completion_tokens": 1}, 80))
    )

    first = await tasks.submit_task(**request())
    duplicate = await tasks.submit_task(**request())

    assert first["task_state"] == "COMPLETED"
    assert first["result"] == "hello"
    assert first["execution"]["usage"] == {"completion_tokens": 1}
    assert first["reservation_status"] == "RELEASED"
    assert duplicate["duplicate"] is True
    assert duplicate["result"] == "hello"
    assert first["allow_model_lifecycle_changes"] is True
    assert inference.calls == 1
    assert reservation_manager.reservation_for_task("task-1")["reservation_state"] == "RELEASED"
    status = tasks.task_status("task-1")
    assert status["task_state"] == "COMPLETED"
    assert status["completed_at"] is not None
    assert "result" not in status


@pytest.mark.asyncio
async def test_json_output_is_parsed_and_schema_validated():
    _, tasks, inference, _ = make_manager(
        inference=FakeInference(InferenceResult('{"answer":"yes"}', "stop", None, 40))
    )

    result = await tasks.submit_task(
        **request(
            output_mode="json",
            json_schema={
                "type": "object",
                "properties": {"answer": {"type": "string"}},
                "required": ["answer"],
            },
        )
    )

    assert result["task_state"] == "COMPLETED"
    assert result["result"] == {"answer": "yes"}
    assert inference.calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("content", "schema", "code"),
    [
        ("{bad json", {"type": "object"}, "INVALID_OUTPUT"),
        ('{"answer":1}', {"type": "object", "properties": {"answer": {"type": "string"}}}, "INVALID_OUTPUT"),
        ('{"answer":"ok"}', {"type": "not-a-json-schema-type"}, "INVALID_JSON_SCHEMA"),
    ],
)
async def test_invalid_json_and_schema_are_reported_without_repair(content, schema, code):
    _, tasks, inference, _ = make_manager(
        inference=FakeInference(InferenceResult(content, "stop", None, len(content)))
    )

    result = await tasks.submit_task(
        **request(output_mode="json", json_schema=schema)
    )

    assert result["task_state"] == "FAILED"
    assert result["error"]["code"] == code
    assert inference.calls == (0 if code == "INVALID_JSON_SCHEMA" else 1)
    if code == "INVALID_OUTPUT" and content.startswith('{"answer":1}'):
        assert result["error"]["details"]["validation_errors"][0]["instance_path"] == [
            "answer"
        ]
    duplicate = await tasks.submit_task(
        **request(output_mode="json", json_schema=schema)
    )
    assert duplicate["duplicate"] is True
    assert inference.calls == (0 if code == "INVALID_JSON_SCHEMA" else 1)


@pytest.mark.asyncio
async def test_definitive_output_failure_does_not_disable_instance():
    class InvalidThenValid:
        def __init__(self):
            self.results = [
                InferenceResult("{invalid", "stop", None, 20),
                InferenceResult("healthy", "stop", None, 20),
            ]
            self.calls = 0
            self.last_call = None

        async def execute(self, *_args, **_kwargs):
            self.last_call = (_args, _kwargs)
            self.calls += 1
            return self.results.pop(0)

    inference = InvalidThenValid()
    _, tasks, _, _ = make_manager(inference=inference)

    failed = await tasks.submit_task(
        **request(output_mode="json", json_schema={"type": "object"})
    )
    succeeded = await tasks.submit_task(**request(task_id="task-2"))

    assert failed["task_state"] == "FAILED"
    assert failed["error"]["code"] == "INVALID_OUTPUT"
    failed_status = tasks.task_status("task-1")
    assert failed_status["failure_category"] == "output"
    assert failed_status["completed_at"] is not None
    assert succeeded["task_state"] == "COMPLETED"
    assert succeeded["result"] == "healthy"
    assert inference.calls == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"task_id": ""}, "INVALID_REQUEST"),
        ({"task_id": "t" * 129}, "INVALID_REQUEST"),
        ({"instance_id": ""}, "INVALID_REQUEST"),
        ({"model_id": ""}, "INVALID_REQUEST"),
        ({"prompt": "  "}, "INVALID_REQUEST"),
        ({"prompt": "x" * 32_769}, "INVALID_REQUEST"),
        ({"output_mode": "unsupported"}, "INVALID_REQUEST"),
        ({"timeout_seconds": 0}, "INVALID_REQUEST"),
        ({"timeout_seconds": 3_601}, "INVALID_REQUEST"),
        ({"max_output_tokens": 0}, "INVALID_REQUEST"),
        ({"max_output_tokens": 4_097}, "INVALID_REQUEST"),
        ({"output_mode": "json"}, "INVALID_REQUEST"),
        ({"reservation_id": "reservation-only"}, "INVALID_REQUEST"),
    ],
)
async def test_invalid_submission_inputs_are_rejected_before_inference(overrides, code):
    _, tasks, inference, _ = make_manager()

    result = await tasks.submit_task(**request(**overrides))

    assert result["error"]["code"] == code
    assert inference.calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("value", ["false", 0, None])
async def test_lifecycle_restriction_rejects_non_boolean_values(value):
    reservation_manager, tasks, inference, loading = make_manager()

    result = await tasks.submit_task(
        **request(allow_model_lifecycle_changes=value)
    )

    assert result["error"]["code"] == "INVALID_REQUEST"
    assert inference.calls == 0
    assert loading.load_calls == 0
    assert loading.unload_calls == 0
    assert "reservation_id" not in reservation_manager.reservation_for_task("task-1")


@pytest.mark.asyncio
async def test_restricted_task_rejects_installed_model_without_lifecycle_or_inference():
    reservation_manager, tasks, inference, loading = make_manager(
        models={MODEL_ID: "INSTALLED"},
    )

    result = await tasks.submit_task(
        **request(allow_model_lifecycle_changes=False)
    )

    assert result["task_state"] == "FAILED"
    assert result["error"]["code"] == "MODEL_NOT_LOADED"
    assert result["allow_model_lifecycle_changes"] is False
    assert result["observed_model_state"] == "INSTALLED"
    assert result["loading_attempted"] is False
    assert result["unloading_attempted"] is False
    assert result["inference_attempted"] is False
    assert result["error"]["details"]["reservation_cleanup_status"] == "RELEASED"
    assert reservation_manager.reservation_for_task("task-1")[
        "reservation_state"
    ] == "RELEASED"
    assert loading.load_calls == 0
    assert loading.unload_calls == 0
    assert inference.calls == 0


@pytest.mark.asyncio
async def test_restricted_task_rechecks_residency_after_active_protection(monkeypatch):
    reservation_manager, tasks, inference, loading = make_manager()
    activate = reservation_manager.activate_reservation
    inventory_checked_active = False

    def activate_then_unload(reservation_id, owner_credential):
        nonlocal inventory_checked_active
        result = activate(reservation_id, owner_credential)
        assert result["reservation_state"] == "ACTIVE"
        reservation_manager.inventory_adapter.models[MODEL_ID] = "INSTALLED"
        loading._set_model_state(
            reservation_manager.registry.get("test-primary"),
            MODEL_ID,
            "INSTALLED",
        )
        inventory_checked_active = True
        return result

    monkeypatch.setattr(
        reservation_manager,
        "activate_reservation",
        activate_then_unload,
    )

    result = await tasks.submit_task(
        **request(allow_model_lifecycle_changes=False)
    )

    assert inventory_checked_active
    assert result["task_state"] == "FAILED"
    assert result["error"]["code"] == "MODEL_NOT_LOADED"
    assert result["observed_model_state"] == "INSTALLED"
    assert result["reservation_status"] == "RELEASED"
    assert loading.load_calls == 0
    assert loading.unload_calls == 0
    assert inference.calls == 0


@pytest.mark.asyncio
async def test_restricted_task_preserves_protection_when_residency_is_uncertain(
    monkeypatch,
):
    reservation_manager, tasks, inference, loading = make_manager()
    activate = reservation_manager.activate_reservation

    def activate_then_make_unknown(reservation_id, owner_credential):
        result = activate(reservation_id, owner_credential)
        reservation_manager.inventory_adapter.models[MODEL_ID] = "UNKNOWN"
        loading._set_model_state(
            reservation_manager.registry.get("test-primary"),
            MODEL_ID,
            "UNKNOWN",
        )
        return result

    monkeypatch.setattr(
        reservation_manager,
        "activate_reservation",
        activate_then_make_unknown,
    )

    result = await tasks.submit_task(
        **request(allow_model_lifecycle_changes=False)
    )

    assert result["task_state"] == "RECOVERY_REQUIRED"
    assert result["error"]["code"] == "RECOVERY_REQUIRED"
    assert result["error"]["reconciliation_required"] is True
    assert result["observed_model_state"] == "UNKNOWN"
    assert result["reservation_status"] == "RECOVERY_REQUIRED"
    assert reservation_manager.reservation_for_task("task-1")[
        "reservation_state"
    ] == "RECOVERY_REQUIRED"
    assert loading.load_calls == 0
    assert loading.unload_calls == 0
    assert inference.calls == 0


@pytest.mark.asyncio
async def test_restricted_task_preserves_caller_owned_reservation():
    reservation_manager, tasks, inference, loading = make_manager()
    reservation = await reservation_manager.reserve_instance(
        "test-primary",
        MODEL_ID,
        "caller-task",
        300,
    )

    result = await tasks.submit_task(
        **request(
            task_id="caller-task",
            reservation_id=reservation["reservation_id"],
            owner_credential=reservation["owner_credential"],
            allow_model_lifecycle_changes=False,
        )
    )

    assert result["task_state"] == "COMPLETED"
    assert result["allow_model_lifecycle_changes"] is False
    assert result["observed_model_state"] == "LOADED"
    assert result["loading_attempted"] is False
    assert result["unloading_attempted"] is False
    assert result["inference_attempted"] is True
    assert result["reservation_ownership"] == "caller"
    assert result["reservation_status"] == "ACTIVE"
    assert reservation_manager.reservation_for_task("caller-task")[
        "reservation_state"
    ] == "ACTIVE"
    assert loading.load_calls == 0
    assert loading.unload_calls == 0
    assert inference.calls == 1


@pytest.mark.asyncio
async def test_lifecycle_permission_participates_in_task_idempotency():
    _, tasks, inference, _ = make_manager()

    first = await tasks.submit_task(**request())
    duplicate = await tasks.submit_task(
        **request(allow_model_lifecycle_changes=True)
    )
    conflict = await tasks.submit_task(
        **request(allow_model_lifecycle_changes=False)
    )

    assert first["task_state"] == "COMPLETED"
    assert duplicate["duplicate"] is True
    assert conflict["error"]["code"] == "TASK_ID_CONFLICT"
    assert inference.calls == 1


@pytest.mark.asyncio
@respx.mock
async def test_restricted_task_http_transport_sends_only_one_inference_post():
    instance = make_instance(
        allow_automatic_unloading=True,
        model_lifecycle_policy="MANAGED_IDLE_EVICTION",
    )
    reservation_manager = ReservationManager(
        InstanceRegistry(instances=[instance]),
        health_adapter=OnlineHealth(),
        inventory_adapter=Inventory({MODEL_ID: "LOADED"}),
        loading_adapter=LoadingAdapter(),
    )
    tasks = TaskManager(reservation_manager, InferenceAdapter())
    respx.get(f"{BASE_URL}/api/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={
                "models": [
                    {
                        "key": MODEL_ID,
                        "loaded_instances": [{"id": MODEL_ID, "config": {}}],
                    }
                ]
            },
        )
    )
    load_route = respx.post(f"{BASE_URL}/api/v1/models/load").mock(
        return_value=httpx.Response(200, json={"status": "loaded"})
    )
    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        return_value=httpx.Response(200, json={"status": "unloaded"})
    )
    inference_route = respx.post(f"{BASE_URL}/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"content": "restricted result"},
                        "finish_reason": "stop",
                    }
                ]
            },
        )
    )

    result = await tasks.submit_task(
        **request(allow_model_lifecycle_changes=False)
    )

    assert result["task_state"] == "COMPLETED"
    assert result["result"] == "restricted result"
    assert result["observed_model_state"] == "LOADED"
    assert result["loading_attempted"] is False
    assert result["unloading_attempted"] is False
    assert result["inference_attempted"] is True
    assert inference_route.call_count == 1
    assert json.loads(inference_route.calls[0].request.content)["model"] == MODEL_ID
    assert load_route.call_count == 0
    assert unload_route.call_count == 0


@pytest.mark.asyncio
@respx.mock
async def test_restricted_unloaded_model_sends_no_http_posts():
    instance = make_instance(
        allow_automatic_unloading=True,
        model_lifecycle_policy="MANAGED_IDLE_EVICTION",
    )
    reservation_manager = ReservationManager(
        InstanceRegistry(instances=[instance]),
        health_adapter=OnlineHealth(),
        inventory_adapter=Inventory({MODEL_ID: "INSTALLED"}),
        loading_adapter=LoadingAdapter(),
    )
    tasks = TaskManager(reservation_manager, InferenceAdapter())
    load_route = respx.post(f"{BASE_URL}/api/v1/models/load").mock(
        return_value=httpx.Response(200, json={"status": "loaded"})
    )
    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        return_value=httpx.Response(200, json={"status": "unloaded"})
    )
    inference_route = respx.post(f"{BASE_URL}/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"content": "must not run"},
                        "finish_reason": "stop",
                    }
                ]
            },
        )
    )

    result = await tasks.submit_task(
        **request(allow_model_lifecycle_changes=False)
    )

    assert result["task_state"] == "FAILED"
    assert result["error"]["code"] == "MODEL_NOT_LOADED"
    assert result["loading_attempted"] is False
    assert result["unloading_attempted"] is False
    assert result["inference_attempted"] is False
    assert load_route.call_count == 0
    assert unload_route.call_count == 0
    assert inference_route.call_count == 0


@pytest.mark.asyncio
@respx.mock
async def test_active_restricted_task_blocks_concurrent_model_unload():
    started = asyncio.Event()
    release = asyncio.Event()
    instance = make_instance(
        max_concurrent_tasks=2,
        allow_automatic_unloading=True,
        model_lifecycle_policy="MANAGED_IDLE_EVICTION",
    )
    reservation_manager = ReservationManager(
        InstanceRegistry(instances=[instance]),
        health_adapter=OnlineHealth(),
        inventory_adapter=Inventory({MODEL_ID: "LOADED"}),
        loading_adapter=LoadingAdapter(),
    )
    inference = FakeInference(started=started, release=release)
    tasks = TaskManager(reservation_manager, inference)
    respx.get(f"{BASE_URL}/api/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={
                "models": [
                    {
                        "key": MODEL_ID,
                        "loaded_instances": [{"id": MODEL_ID, "config": {}}],
                    }
                ]
            },
        )
    )
    load_route = respx.post(f"{BASE_URL}/api/v1/models/load").mock(
        return_value=httpx.Response(200, json={"status": "loaded"})
    )
    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        return_value=httpx.Response(200, json={"status": "unloaded"})
    )

    running = asyncio.create_task(
        tasks.submit_task(**request(allow_model_lifecycle_changes=False))
    )
    await asyncio.wait_for(started.wait(), timeout=1)
    reservation = reservation_manager.reservation_for_task("task-1")

    idle = await reservation_manager.idle_model_eligibility(
        "test-primary",
        MODEL_ID,
    )
    unload = await reservation_manager.unload_idle_model(
        "test-primary",
        MODEL_ID,
        reservation["reservation_id"],
        reservation["owner_credential"],
    )

    assert reservation["reservation_state"] == "ACTIVE"
    assert idle["eligibility"] == "BLOCKED"
    assert idle["reason_code"] == "MODEL_IN_USE"
    assert unload["operation_status"] == "BLOCKED"
    assert unload_route.call_count == 0
    assert load_route.call_count == 0
    assert inference.calls == 1

    release.set()
    result = await running

    assert result["task_state"] == "COMPLETED"
    assert result["reservation_status"] == "RELEASED"


@pytest.mark.asyncio
async def test_protected_loaded_model_blocks_task_loading():
    models = {MODEL_ID: "INSTALLED", "publisher/protected": "LOADED"}
    reservation_manager, tasks, inference, loading = make_manager(
        models=models,
        max_concurrent_tasks=2,
        resource_evidence="SUFFICIENT",
        allow_automatic_unloading=True,
        lifecycle_policy="MANAGED_IDLE_EVICTION",
    )
    protected = await reservation_manager.reserve_instance(
        "test-primary",
        "publisher/protected",
        "protected-task",
        300,
    )
    reservation_manager.activate_reservation(
        protected["reservation_id"],
        protected["owner_credential"],
    )

    result = await tasks.submit_task(**request())

    assert result["task_state"] == "FAILED"
    assert result["error"]["code"] == "MODEL_LOAD_BLOCKED"
    assert result["error"]["details"]["protected_models"] == ["publisher/protected"]
    assert loading.load_calls == 0
    assert inference.calls == 0


@pytest.mark.asyncio
async def test_duplicate_task_id_with_different_content_is_rejected():
    _, tasks, inference, _ = make_manager()

    await tasks.submit_task(**request())
    conflict = await tasks.submit_task(**request(prompt="different"))

    assert conflict["error"]["code"] == "TASK_ID_CONFLICT"
    assert inference.calls == 1


@pytest.mark.asyncio
async def test_caller_reservation_is_validated_and_not_released():
    reservation_manager, tasks, _, _ = make_manager()
    reservation = await reservation_manager.reserve_instance(
        "test-primary",
        MODEL_ID,
        "caller-task",
        300,
    )

    result = await tasks.submit_task(
        **request(
            task_id="caller-task",
            reservation_id=reservation["reservation_id"],
            owner_credential=reservation["owner_credential"],
        )
    )

    assert result["task_state"] == "COMPLETED"
    assert result["reservation_ownership"] == "caller"
    assert result["reservation_status"] == "ACTIVE"
    assert reservation_manager.reservation_for_task("caller-task")[
        "reservation_state"
    ] == "ACTIVE"


@pytest.mark.asyncio
async def test_already_loaded_model_can_run_when_automatic_loading_is_disabled():
    _, tasks, inference, loading = make_manager(allow_automatic_loading=False)

    result = await tasks.submit_task(**request())

    assert result["task_state"] == "COMPLETED"
    assert inference.calls == 1
    assert loading.load_calls == 0
    assert loading.unload_calls == 0


@pytest.mark.asyncio
async def test_caller_reservation_owner_mismatch_is_rejected():
    reservation_manager, tasks, inference, _ = make_manager()
    reservation = await reservation_manager.reserve_instance(
        "test-primary",
        MODEL_ID,
        "caller-task",
        300,
    )

    result = await tasks.submit_task(
        **request(
            task_id="caller-task",
            reservation_id=reservation["reservation_id"],
            owner_credential="not-the-owner",
        )
    )

    assert result["error"]["code"] == "RESERVATION_OWNER_MISMATCH"
    assert inference.calls == 0
    assert reservation_manager.reservation_for_task("caller-task")[
        "reservation_state"
    ] == "RESERVED"


@pytest.mark.asyncio
async def test_expired_caller_reservation_is_rejected():
    reservation_manager, tasks, inference, _ = make_manager()
    reservation = await reservation_manager.reserve_instance(
        "test-primary",
        MODEL_ID,
        "caller-task",
        300,
    )
    reservation_manager._reservations[
        reservation["reservation_id"]
    ].expires_at = datetime.now(UTC) - timedelta(seconds=1)

    result = await tasks.submit_task(
        **request(
            task_id="caller-task",
            reservation_id=reservation["reservation_id"],
            owner_credential=reservation["owner_credential"],
        )
    )

    assert result["error"]["code"] == "RESERVATION_INVALID"
    assert inference.calls == 0


@pytest.mark.asyncio
async def test_unknown_resource_evidence_does_not_block_operator_provisioned_loading():
    reservation_manager, tasks, inference, loading = make_manager(
        models={MODEL_ID: "INSTALLED"},
        resource_evidence="UNKNOWN",
    )

    result = await tasks.submit_task(**request(timeout_seconds=120))

    assert result["task_state"] == "COMPLETED"
    assert loading.load_calls == 1
    assert loading.unload_calls == 0
    assert inference.calls == 1
    assert reservation_manager.reservation_for_task("task-1")[
        "reservation_state"
    ] == "RELEASED"


@pytest.mark.asyncio
async def test_explicit_resource_insufficiency_still_blocks_model_loading():
    _, tasks, inference, loading = make_manager(
        models={MODEL_ID: "INSTALLED"},
        resource_evidence="INSUFFICIENT",
    )

    result = await tasks.submit_task(**request(timeout_seconds=120))

    assert result["task_state"] == "FAILED"
    assert result["error"]["details"]["reason_code"] == "RESOURCE_UNAVAILABLE"
    assert loading.load_calls == 0
    assert loading.unload_calls == 0
    assert inference.calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lifecycle_flag",
    [None, True],
    ids=["omitted-default", "explicit-true"],
)
async def test_task_loading_uses_managed_idle_eviction_and_selected_model(
    lifecycle_flag,
):
    idle_model_id = "publisher/idle"
    models = {MODEL_ID: "INSTALLED", idle_model_id: "LOADED"}
    reservation_manager, tasks, inference, loading = make_manager(
        models=models,
        resource_evidence="UNKNOWN",
        allow_automatic_unloading=True,
        lifecycle_policy="MANAGED_IDLE_EVICTION",
    )

    submission = request(timeout_seconds=120)
    if lifecycle_flag is not None:
        submission["allow_model_lifecycle_changes"] = lifecycle_flag
    result = await tasks.submit_task(**submission)

    assert result["task_state"] == "COMPLETED"
    assert loading.unload_calls == 1
    assert loading.load_calls == 1
    assert models == {MODEL_ID: "LOADED", idle_model_id: "INSTALLED"}
    assert inference.calls == 1
    assert inference.last_call[0][1] == MODEL_ID
    assert result["reservation_status"] == "RELEASED"
    load_operation = reservation_manager._loading_results[
        (result["reservation_id"], MODEL_ID)
    ]
    unload_operation = reservation_manager._unload_results[
        (result["reservation_id"], idle_model_id)
    ]
    assert load_operation.gateway_unloaded_models == [idle_model_id]
    assert unload_operation.status.value == "UNLOADED"


@pytest.mark.asyncio
async def test_lifecycle_manager_blocks_task_load_when_unloading_is_not_authorized():
    models = {MODEL_ID: "INSTALLED", "publisher/idle": "LOADED"}
    reservation_manager, _, _, loading = make_manager(
        models=models,
        resource_evidence="SUFFICIENT",
        allow_automatic_unloading=True,
        lifecycle_policy="MANAGED_IDLE_EVICTION",
    )
    reservation = await reservation_manager.reserve_instance(
        "test-primary",
        MODEL_ID,
        "task-load",
        300,
    )

    result = await reservation_manager.load_model(
        "test-primary",
        MODEL_ID,
        reservation["reservation_id"],
        reservation["owner_credential"],
        60,
        allow_unloading=False,
    )

    assert result["operation_status"] == "BLOCKED"
    assert result["reason_code"] == "MODEL_LOAD_BLOCKED"
    assert loading.load_calls == 0


@pytest.mark.asyncio
async def test_loading_reuses_manager_when_no_eviction_is_required():
    models = {MODEL_ID: "INSTALLED"}
    _, tasks, inference, loading = make_manager(
        models=models,
        resource_evidence="SUFFICIENT",
    )

    result = await tasks.submit_task(**request(timeout_seconds=120))

    assert result["task_state"] == "COMPLETED"
    assert loading.load_calls == 1
    assert loading.unload_calls == 0
    assert inference.calls == 1
    assert inference.last_call[0][1] == MODEL_ID


@pytest.mark.asyncio
async def test_protected_model_prevents_eviction_without_releasing_protection():
    protected_model_id = "publisher/protected"
    models = {MODEL_ID: "INSTALLED", protected_model_id: "LOADED"}
    reservation_manager, tasks, inference, loading = make_manager(
        models=models,
        max_concurrent_tasks=2,
        allow_automatic_unloading=True,
        lifecycle_policy="MANAGED_IDLE_EVICTION",
    )
    protected = await reservation_manager.reserve_instance(
        "test-primary",
        protected_model_id,
        "protected-task",
        300,
    )
    reservation_manager.activate_reservation(
        protected["reservation_id"],
        protected["owner_credential"],
    )

    result = await tasks.submit_task(**request())

    assert result["task_state"] == "FAILED"
    assert result["error"]["code"] == "MODEL_LOAD_BLOCKED"
    assert result["error"]["details"]["protected_models"] == [
        protected_model_id
    ]
    assert loading.unload_calls == 0
    assert loading.load_calls == 0
    assert inference.calls == 0
    assert reservation_manager.reservation_for_task("protected-task")[
        "reservation_state"
    ] == "ACTIVE"


@pytest.mark.asyncio
async def test_uncertain_idle_unload_keeps_task_reservation_and_other_instance_available():
    idle_model_id = "publisher/idle"
    primary = make_instance(
        allow_automatic_unloading=True,
        model_lifecycle_policy="MANAGED_IDLE_EVICTION",
    )
    secondary = make_instance(
        instance_id="test-secondary",
        base_url="http://127.0.0.1:1235",
    )
    models = {
        primary.instance_id: {MODEL_ID: "INSTALLED", idle_model_id: "LOADED"},
        secondary.instance_id: {MODEL_ID: "LOADED"},
    }
    loading = ReadyLoading(models=models)
    loading.unload_error = httpx.TimeoutException("unload outcome unknown")
    reservation_manager = ReservationManager(
        InstanceRegistry(instances=[primary, secondary]),
        health_adapter=OnlineHealth(),
        inventory_adapter=Inventory(models),
        loading_adapter=loading,
    )
    reservation_manager.set_resource_evidence(primary.instance_id, "UNKNOWN")
    inference = FakeInference()
    tasks = TaskManager(reservation_manager, inference)

    uncertain = await tasks.submit_task(
        **request(timeout_seconds=120),
    )
    unaffected = await tasks.submit_task(
        **request(
            task_id="secondary-task",
            instance_id=secondary.instance_id,
            timeout_seconds=20,
        ),
    )

    assert uncertain["task_state"] == "RECOVERY_REQUIRED"
    assert uncertain["error"]["reconciliation_required"] is True
    assert uncertain["reservation_status"] == "RECOVERY_REQUIRED"
    assert reservation_manager.reservation_for_task("task-1")[
        "reservation_state"
    ] == "RECOVERY_REQUIRED"
    assert loading.unload_calls == 1
    assert loading.load_calls == 0
    assert unaffected["task_state"] == "COMPLETED"
    assert inference.calls == 1
    assert inference.last_call[0][0].instance_id == secondary.instance_id


@pytest.mark.asyncio
async def test_uncertain_selected_model_load_keeps_reservation_without_retry():
    _, tasks, inference, loading = make_manager(
        models={MODEL_ID: "INSTALLED"},
        resource_evidence="UNKNOWN",
    )
    loading.load_error = httpx.TimeoutException("load outcome unknown")
    loading.load_error_state = "LOADING"

    result = await tasks.submit_task(**request(timeout_seconds=120))

    assert result["task_state"] == "RECOVERY_REQUIRED"
    assert result["error"]["reconciliation_required"] is True
    assert result["reservation_status"] == "RECOVERY_REQUIRED"
    assert loading.load_calls == 1
    assert loading.unload_calls == 0
    assert inference.calls == 0


@pytest.mark.asyncio
async def test_successful_unload_is_recorded_when_selected_model_load_fails():
    idle_model_id = "publisher/idle"
    models = {MODEL_ID: "INSTALLED", idle_model_id: "LOADED"}
    reservation_manager, tasks, inference, loading = make_manager(
        models=models,
        resource_evidence="UNKNOWN",
        allow_automatic_unloading=True,
        lifecycle_policy="MANAGED_IDLE_EVICTION",
    )
    loading.load_response = httpx.Response(
        400,
        json={"error": "selected model load rejected"},
    )

    result = await tasks.submit_task(**request(timeout_seconds=120))

    assert result["task_state"] == "FAILED"
    assert result["error"]["details"]["operation_status"] == "FAILED"
    assert result["error"]["details"]["reason_code"] == "MODEL_LOAD_FAILED"
    assert result["error"]["details"]["gateway_unloaded_models"] == [
        idle_model_id
    ]
    assert loading.unload_calls == 1
    assert loading.load_calls == 1
    assert models == {MODEL_ID: "INSTALLED", idle_model_id: "INSTALLED"}
    assert inference.calls == 0
    assert result["reservation_status"] == "RELEASED"
    unload_operation = reservation_manager._unload_results[
        (result["reservation_id"], idle_model_id)
    ]
    assert unload_operation.status.value == "UNLOADED"


@pytest.mark.asyncio
async def test_caller_reservation_is_preserved_through_managed_lifecycle_preparation():
    idle_model_id = "publisher/idle"
    models = {MODEL_ID: "INSTALLED", idle_model_id: "LOADED"}
    reservation_manager, tasks, inference, loading = make_manager(
        models=models,
        resource_evidence="UNKNOWN",
        allow_automatic_unloading=True,
        lifecycle_policy="MANAGED_IDLE_EVICTION",
    )
    reservation = await reservation_manager.reserve_instance(
        "test-primary",
        MODEL_ID,
        "caller-lifecycle-task",
        300,
    )

    result = await tasks.submit_task(
        **request(
            task_id="caller-lifecycle-task",
            timeout_seconds=120,
            reservation_id=reservation["reservation_id"],
            owner_credential=reservation["owner_credential"],
        )
    )

    assert result["task_state"] == "COMPLETED"
    assert result["reservation_ownership"] == "caller"
    assert result["reservation_status"] == "ACTIVE"
    assert loading.unload_calls == 1
    assert loading.load_calls == 1
    assert inference.calls == 1
    assert reservation_manager.reservation_for_task("caller-lifecycle-task")[
        "reservation_state"
    ] == "ACTIVE"


@pytest.mark.asyncio
async def test_retain_loaded_policy_blocks_task_eviction():
    idle_model_id = "publisher/idle"
    models = {MODEL_ID: "INSTALLED", idle_model_id: "LOADED"}
    reservation_manager, tasks, inference, loading = make_manager(
        models=models,
        resource_evidence="UNKNOWN",
        lifecycle_policy="RETAIN_LOADED",
    )

    result = await tasks.submit_task(**request(timeout_seconds=120))

    assert result["task_state"] == "FAILED"
    assert result["error"]["details"]["reason_code"] == (
        "LIFECYCLE_POLICY_RETAINS_LOADED"
    )
    assert loading.unload_calls == 0
    assert loading.load_calls == 0
    assert inference.calls == 0
    assert reservation_manager.reservation_for_task("task-1")[
        "reservation_state"
    ] == "RELEASED"


@pytest.mark.asyncio
async def test_concurrent_tasks_cannot_duplicate_lifecycle_or_inference():
    idle_model_id = "publisher/idle"
    models = {MODEL_ID: "INSTALLED", idle_model_id: "LOADED"}
    started = asyncio.Event()
    release = asyncio.Event()
    inference = FakeInference(started=started, release=release)
    _, tasks, _, loading = make_manager(
        models=models,
        resource_evidence="UNKNOWN",
        allow_automatic_unloading=True,
        lifecycle_policy="MANAGED_IDLE_EVICTION",
        inference=inference,
    )
    first_task = asyncio.create_task(
        tasks.submit_task(**request(timeout_seconds=120))
    )
    await asyncio.wait_for(started.wait(), timeout=1)

    second = await tasks.submit_task(
        **request(task_id="concurrent-task", timeout_seconds=120)
    )

    assert second["task_state"] == "FAILED"
    assert second["error"]["code"] == "INSTANCE_BUSY"
    assert loading.unload_calls == 1
    assert loading.load_calls == 1
    assert inference.calls == 1

    release.set()
    assert (await first_task)["task_state"] == "COMPLETED"


@pytest.mark.asyncio
async def test_uncertain_inference_preserves_reservation_and_blocks_instance():
    inference = FakeInference(
        error=InferenceExecutionError(
            "INFERENCE_TIMEOUT",
            "timeout",
            "runtime completion is unknown",
            outcome_definitive=False,
            retry_safe=False,
            reconciliation_required=True,
        )
    )
    reservation_manager, tasks, _, _ = make_manager(inference=inference)

    result = await tasks.submit_task(**request())
    reservation = reservation_manager.reservation_for_task("task-1")

    assert result["task_state"] == "TIMED_OUT"
    assert result["error"]["outcome_definitive"] is False
    assert result["reconciliation_required"] is True
    assert "owner_credential" not in result
    assert reservation["reservation_state"] == "RECOVERY_REQUIRED"
    duplicate = await tasks.submit_task(**request())
    assert duplicate["duplicate"] is True
    assert duplicate["task_state"] == "TIMED_OUT"
    assert inference.calls == 1
    released = await reservation_manager.release_reservation(
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert released["error"]["code"] == "RECOVERY_REQUIRED"
    assert (await reservation_manager.instance_readiness("test-primary", MODEL_ID))[
        "reason_code"
    ] == "RECOVERY_REQUIRED"


@pytest.mark.asyncio
async def test_mcp_request_cancellation_marks_inference_unresolved():
    started = asyncio.Event()
    release = asyncio.Event()
    reservation_manager, tasks, _, _ = make_manager(
        inference=FakeInference(started=started, release=release)
    )
    running = asyncio.create_task(tasks.submit_task(**request()))

    await asyncio.wait_for(started.wait(), timeout=1)
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running

    status = tasks.task_status("task-1")
    reservation = reservation_manager.reservation_for_task("task-1")
    assert status["task_state"] == "RECOVERY_REQUIRED"
    assert status["reconciliation_required"] is True
    assert reservation["reservation_state"] == "RECOVERY_REQUIRED"


@pytest.mark.asyncio
async def test_uncertain_inference_on_one_instance_does_not_disable_another():
    class FirstUncertainThenSuccess:
        def __init__(self):
            self.calls = 0

        async def execute(self, *_args, **_kwargs):
            self.last_call = (_args, _kwargs)
            self.calls += 1
            if self.calls == 1:
                raise InferenceExecutionError(
                    "INFERENCE_TIMEOUT",
                    "timeout",
                    "runtime completion is unknown",
                    outcome_definitive=False,
                    retry_safe=False,
                    reconciliation_required=True,
                )
            return InferenceResult("second instance", "stop", None, 100)

    primary = make_instance()
    secondary = make_instance(
        instance_id="test-secondary",
        base_url="http://127.0.0.1:1235",
    )
    reservation_manager = ReservationManager(
        InstanceRegistry(instances=[primary, secondary]),
        health_adapter=OnlineHealth(),
        inventory_adapter=Inventory({MODEL_ID: "LOADED"}),
        loading_adapter=ReadyLoading({MODEL_ID}),
    )
    inference = FirstUncertainThenSuccess()
    tasks = TaskManager(reservation_manager, inference)

    first = await tasks.submit_task(**request())
    second = await tasks.submit_task(
        **request(task_id="task-2", instance_id="test-secondary")
    )

    assert first["task_state"] == "TIMED_OUT"
    assert second["task_state"] == "COMPLETED"
    assert second["result"] == "second instance"


@pytest.mark.asyncio
async def test_duplicate_while_running_and_cancel_unsupported_do_not_stop_inference():
    started = asyncio.Event()
    release = asyncio.Event()
    inference = FakeInference(started=started, release=release)
    _, tasks, _, _ = make_manager(inference=inference)
    running = asyncio.create_task(tasks.submit_task(**request()))

    await asyncio.wait_for(started.wait(), timeout=1)
    duplicate = await tasks.submit_task(**request())
    cancelled = tasks.cancel_task("task-1")

    assert duplicate["duplicate"] is True
    assert duplicate["task_state"] == "RUNNING"
    assert cancelled["error"]["code"] == "CANCELLATION_UNSUPPORTED"
    assert cancelled["cancellation_confirmed"] is False
    assert inference.calls == 1

    release.set()
    assert (await running)["task_state"] == "COMPLETED"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lifecycle_flag",
    [None, False],
    ids=["default-lifecycle", "restricted-lifecycle"],
)
async def test_capacity_one_rejects_another_running_task(lifecycle_flag):
    started = asyncio.Event()
    release = asyncio.Event()
    inference = FakeInference(started=started, release=release)
    _, tasks, _, _ = make_manager(inference=inference)
    task_options = (
        {}
        if lifecycle_flag is None
        else {"allow_model_lifecycle_changes": lifecycle_flag}
    )
    running = asyncio.create_task(tasks.submit_task(**request(**task_options)))

    await asyncio.wait_for(started.wait(), timeout=1)
    second = await tasks.submit_task(
        **request(task_id="task-2", **task_options)
    )

    assert second["task_state"] == "FAILED"
    assert second["error"]["code"] == "INSTANCE_BUSY"
    assert inference.calls == 1

    release.set()
    assert (await running)["task_state"] == "COMPLETED"


@pytest.mark.asyncio
@respx.mock
async def test_inference_adapter_sends_explicit_model_and_structured_output_request():
    route = respx.post(f"{BASE_URL}/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"content": '{"ok":true}'},
                        "finish_reason": "stop",
                    }
                ]
            },
        )
    )
    adapter = InferenceAdapter()
    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}}

    result = await adapter.execute(
        make_instance(),
        MODEL_ID,
        "return JSON",
        64,
        10,
        1024,
        schema,
    )

    sent = json.loads(route.calls[0].request.content)
    assert sent["model"] == MODEL_ID
    assert sent["max_tokens"] == 64
    assert sent["stream"] is False
    assert sent["response_format"]["json_schema"]["schema"] == schema
    assert result.content == '{"ok":true}'


@pytest.mark.asyncio
@respx.mock
async def test_inference_adapter_classifies_context_errors_and_response_limits():
    route = respx.post(f"{BASE_URL}/v1/chat/completions").mock(
        return_value=httpx.Response(
            400,
            json={"error": {"code": "context_length_exceeded"}},
        )
    )
    adapter = InferenceAdapter()
    with pytest.raises(InferenceExecutionError) as context_error:
        await adapter.execute(make_instance(), MODEL_ID, "prompt", 10, 5, 1024)
    assert context_error.value.code == "CONTEXT_EXCEEDED"
    assert context_error.value.outcome_definitive is True
    assert route.called

    route.mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"content": "x" * 100},
                        "finish_reason": "stop",
                    }
                ]
            },
        )
    )
    with pytest.raises(InferenceExecutionError) as size_error:
        await adapter.execute(make_instance(), MODEL_ID, "prompt", 10, 5, 32)
    assert size_error.value.code == "OUTPUT_LIMIT_EXCEEDED"
    assert size_error.value.reconciliation_required is True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("content", "finish_reason", "code"),
    [
        ("", "stop", "INVALID_OUTPUT"),
        ("partial result", "length", "OUTPUT_LIMIT_EXCEEDED"),
    ],
)
async def test_empty_and_truncated_results_are_terminal_failures(
    content,
    finish_reason,
    code,
):
    _, tasks, inference, _ = make_manager(
        inference=FakeInference(
            InferenceResult(content, finish_reason, None, len(content))
        )
    )

    result = await tasks.submit_task(**request())

    assert result["task_state"] == "FAILED"
    assert result["error"]["code"] == code
    assert result["outcome_definitive"] is True
    assert inference.calls == 1


@pytest.mark.asyncio
@respx.mock
async def test_reasoning_only_truncated_completion_is_output_limit_without_retry():
    model_id = "nvidia/nemotron-3-nano-4b"
    _, tasks, _, _ = make_manager(
        models={model_id: "LOADED"},
        inference=InferenceAdapter(),
    )
    completion = {
        "id": "chatcmpl-9qsib26ncas17eeelv2ilv",
        "created": 1797474385,
        "model": model_id,
        "choices": [
            {
                "message": {
                    "content": "",
                    "reasoning_content": "[redacted fixture reasoning]",
                },
                "finish_reason": "length",
            }
        ],
        "usage": {
            "prompt_tokens": 19,
            "completion_tokens": 64,
            "completion_tokens_details": {"reasoning_tokens": 65},
        },
    }
    inference_route = respx.post(
        f"{BASE_URL}/v1/chat/completions"
    ).mock(return_value=httpx.Response(200, json=completion))

    result = await tasks.submit_task(
        **request(
            model_id=model_id,
            prompt="not executed",
            output_mode="json",
            json_schema={"type": "object"},
            max_output_tokens=64,
            allow_model_lifecycle_changes=False,
        )
    )

    assert result["task_state"] == "FAILED"
    assert result["error"]["code"] == "OUTPUT_LIMIT_EXCEEDED"
    assert result["error"]["retry_safe"] is False
    assert result["inference_attempted"] is True
    assert inference_route.call_count == 1
    assert "redacted fixture reasoning" not in json.dumps(result)
    assert "result" not in result


@pytest.mark.asyncio
@respx.mock
async def test_inference_adapter_marks_read_timeout_as_uncertain():
    respx.post(f"{BASE_URL}/v1/chat/completions").mock(
        side_effect=httpx.ReadTimeout("runtime did not finish")
    )
    with pytest.raises(InferenceExecutionError) as timeout_error:
        await InferenceAdapter().execute(
            make_instance(),
            MODEL_ID,
            "prompt",
            10,
            1,
            1024,
        )

    assert timeout_error.value.code == "INFERENCE_TIMEOUT"
    assert timeout_error.value.outcome_definitive is False
    assert timeout_error.value.reconciliation_required is True


@pytest.mark.asyncio
@respx.mock
async def test_inference_adapter_uses_configured_bearer_credential(monkeypatch):
    route = respx.post(f"{BASE_URL}/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"content": "authenticated"},
                        "finish_reason": "stop",
                    }
                ]
            },
        )
    )
    monkeypatch.setenv("LMSTUDIO_TEST_TOKEN", "test-token")
    instance = make_instance(
        authentication_mode="bearer_env",
        credential_env="LMSTUDIO_TEST_TOKEN",
    )

    await InferenceAdapter().execute(instance, MODEL_ID, "prompt", 10, 5, 1024)

    assert route.calls[0].request.headers["Authorization"] == "Bearer test-token"
