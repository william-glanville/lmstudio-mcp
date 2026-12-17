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
        return {
            "instance_id": instance.instance_id,
            "models": [
                {
                    "instance_id": instance.instance_id,
                    "model_id": model_id,
                    "state": state,
                    "openai_compatible": True,
                }
                for model_id, state in self.models.items()
            ],
        }


class ReadyLoading:
    def __init__(self, loaded=None):
        self.loaded = set(loaded or ())
        self.load_calls = 0
        self.last_call = None

    async def confirm_v1_loaded(
        self,
        instance,
        model_id,
        timeout_seconds,
        headers,
    ):
        self.last_call = (instance, timeout_seconds, headers)
        return model_id in self.loaded, "READY" if model_id in self.loaded else "NOT_READY"

    async def v1_loaded_ids(self, instance, timeout_seconds, headers):
        self.last_call = (instance, timeout_seconds, headers)
        return sorted(self.loaded), 200

    async def post_load(self, instance, model_id, timeout_seconds, headers):
        self.load_calls += 1
        self.last_call = (instance, timeout_seconds, headers)
        self.loaded.add(model_id)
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
    loading = ReadyLoading(
        model_id for model_id, state in models.items() if state == "LOADED"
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
async def test_unknown_resource_evidence_blocks_loading():
    reservation_manager, tasks, inference, loading = make_manager(
        models={MODEL_ID: "INSTALLED"},
        resource_evidence="UNKNOWN",
    )

    result = await tasks.submit_task(**request())

    assert result["task_state"] == "FAILED"
    assert result["error"]["code"] == "MODEL_LOAD_BLOCKED"
    assert result["error"]["details"]["resource_assessment"] == (
        "OPERATOR_PROVISIONED_UNVERIFIED"
    )
    assert loading.load_calls == 0
    assert inference.calls == 0
    assert reservation_manager.reservation_for_task("task-1")[
        "reservation_state"
    ] == "RELEASED"


@pytest.mark.asyncio
async def test_task_loading_never_evicts_an_idle_model():
    models = {MODEL_ID: "INSTALLED", "publisher/idle": "LOADED"}
    _, tasks, inference, loading = make_manager(
        models=models,
        resource_evidence="SUFFICIENT",
        allow_automatic_unloading=True,
        lifecycle_policy="MANAGED_IDLE_EVICTION",
    )

    result = await tasks.submit_task(**request())

    assert result["task_state"] == "FAILED"
    assert result["error"]["code"] == "MODEL_LOAD_BLOCKED"
    assert result["error"]["details"]["automatic_eviction"] == "PROHIBITED"
    assert loading.load_calls == 0
    assert inference.calls == 0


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
async def test_loading_reuses_manager_without_automatic_eviction():
    models = {MODEL_ID: "INSTALLED"}
    _, tasks, inference, loading = make_manager(
        models=models,
        resource_evidence="SUFFICIENT",
    )

    result = await tasks.submit_task(**request(timeout_seconds=120))

    assert result["task_state"] == "COMPLETED"
    assert loading.load_calls == 1
    assert inference.calls == 1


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
async def test_capacity_one_rejects_another_running_task():
    started = asyncio.Event()
    release = asyncio.Event()
    inference = FakeInference(started=started, release=release)
    _, tasks, _, _ = make_manager(inference=inference)
    running = asyncio.create_task(tasks.submit_task(**request()))

    await asyncio.wait_for(started.wait(), timeout=1)
    second = await tasks.submit_task(**request(task_id="task-2"))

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
