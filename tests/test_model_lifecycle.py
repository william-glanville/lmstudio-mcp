import asyncio
from datetime import timedelta

import httpx
import pytest
import respx

from lmstudio_mcp.inventory import ModelState
from lmstudio_mcp.loading import (
    LoadingAdapter,
    LoadingOperation,
    LoadingOperationStatus,
)
from lmstudio_mcp.registry import InstanceConfig, InstanceRegistry
from lmstudio_mcp.reservations import ReservationManager

BASE_URL = "http://127.0.0.1:1234"


def make_manager(
    model_states: dict[str, str],
    lifecycle_policy: str = "MANAGED_IDLE_EVICTION",
) -> ReservationManager:
    instance = InstanceConfig.model_validate(
        {
            "instance_id": "test-primary",
            "display_name": "Test instance",
            "base_url": BASE_URL,
            "enabled": True,
            "authentication_mode": "none",
            "credential_env": None,
            "connection_timeout_seconds": 5,
            "inference_timeout_seconds": 180,
            "max_concurrent_tasks": 3,
            "allow_automatic_loading": True,
            "allow_automatic_unloading": True,
            "model_lifecycle_policy": lifecycle_policy,
            "operating_mode": "TRUSTED_EXCLUSIVE",
        }
    )
    manager = ReservationManager(
        InstanceRegistry(instances=[instance]),
        loading_adapter=LoadingAdapter(),
    )
    return manager


def mock_runtime(model_states: dict[str, str]) -> None:
    def native_inventory(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": model_id,
                        "type": "llm",
                        "state": state,
                        "size_bytes": 100,
                    }
                    for model_id, state in model_states.items()
                ]
            },
        )

    def v1_inventory(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "models": [
                    {
                        "key": model_id,
                        "type": "llm",
                        "loaded_instances": (
                            [{"id": model_id, "config": {}}]
                            if state == "loaded"
                            else []
                        ),
                    }
                    for model_id, state in model_states.items()
                ]
            },
        )

    respx.get(f"{BASE_URL}/api/v0/models").mock(side_effect=native_inventory)
    respx.get(f"{BASE_URL}/api/v1/models").mock(side_effect=v1_inventory)
    respx.get(f"{BASE_URL}/v1/models").mock(
        side_effect=lambda request: httpx.Response(
            200,
            json={
                "data": [
                    {"id": model_id, "object": "model"}
                    for model_id in model_states
                ]
            },
        )
    )


async def reserve(
    manager: ReservationManager,
    model_id: str = "model-b",
    task_id: str = "task-1",
) -> dict:
    return await manager.reserve_instance(
        "test-primary",
        model_id,
        task_id,
        300,
    )


@respx.mock
@pytest.mark.asyncio
async def test_idle_eligibility_protects_active_and_recovery_workloads():
    mock_runtime({"model-a": "loaded", "model-b": "not-loaded"})
    manager = make_manager({"model-a": "loaded", "model-b": "not-loaded"})

    idle = await manager.idle_model_eligibility("test-primary", "model-a")
    assert idle["eligibility"] == "ELIGIBLE"
    assert idle["gateway_workload_state"] == "LOADED_IDLE"

    manager.set_inference_operation("test-primary", "model-a")
    active = await manager.idle_model_eligibility("test-primary", "model-a")
    assert active["eligibility"] == "BLOCKED"
    assert active["reason_code"] == "MODEL_IN_USE"
    assert active["active_workload_count"] == 1

    manager.set_inference_operation(
        "test-primary",
        "model-a",
        "RECOVERY_REQUIRED",
    )
    uncertain = await manager.idle_model_eligibility("test-primary", "model-a")
    assert uncertain["eligibility"] == "UNKNOWN"
    assert uncertain["gateway_workload_state"] == "RECOVERY_REQUIRED"
    assert uncertain["unresolved_operation_count"] == 1

    manager.set_inference_operation("test-primary", None)
    manager.set_loading_operation("test-primary", "model-a")
    loading = await manager.idle_model_eligibility("test-primary", "model-a")
    assert loading["eligibility"] == "UNKNOWN"
    assert loading["unresolved_operation_count"] == 1


@respx.mock
@pytest.mark.asyncio
async def test_missing_model_with_unresolved_load_is_not_definitive_absence():
    model_states = {"model-b": "loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager, "model-b")
    model_states.clear()
    manager.set_loading_operation("test-primary", "model-b")

    result = await manager.model_load_eligibility(
        "test-primary",
        "model-b",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )

    assert result["eligibility"] == "UNKNOWN"
    assert result["reason_code"] == "RECOVERY_REQUIRED"


@respx.mock
@pytest.mark.asyncio
async def test_runtime_readiness_confirmation_polls_until_state_changes():
    instance = make_manager({"model-a": "loaded"}).registry.get("test-primary")
    assert instance is not None
    reads = 0

    def delayed_inventory(request: httpx.Request) -> httpx.Response:
        nonlocal reads
        reads += 1
        loaded = reads > 1
        return httpx.Response(
            200,
            json={
                "models": [
                    {
                        "key": "model-a",
                        "loaded_instances": (
                            [{"id": "model-a", "config": {}}] if loaded else []
                        ),
                    }
                ]
            },
        )

    route = respx.get(f"{BASE_URL}/api/v1/models").mock(
        side_effect=delayed_inventory
    )
    ready, reason = await LoadingAdapter().confirm_v1_loaded(
        instance,
        "model-a",
        1,
        {},
    )
    assert ready is True
    assert reason == "READY"
    assert route.call_count == 2


@respx.mock
@pytest.mark.asyncio
async def test_retain_loaded_policy_blocks_unload():
    model_states = {"model-a": "loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states, lifecycle_policy="RETAIN_LOADED")
    reservation = await reserve(manager)
    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        return_value=httpx.Response(200, json={"instance_id": "model-a"})
    )

    result = await manager.unload_idle_model(
        "test-primary",
        "model-a",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["operation_status"] == "BLOCKED"
    assert result["reason_code"] == "LIFECYCLE_POLICY_RETAINS_LOADED"
    assert not unload_route.called


@respx.mock
@pytest.mark.asyncio
async def test_valid_reservation_prevents_unload():
    model_states = {"model-a": "loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    target_reservation = await reserve(manager)
    await reserve(manager, "model-a", "other-task")
    unload = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        return_value=httpx.Response(200, json={"instance_id": "model-a"})
    )

    result = await manager.unload_idle_model(
        "test-primary",
        "model-a",
        target_reservation["reservation_id"],
        target_reservation["owner_credential"],
    )
    assert result["operation_status"] == "BLOCKED"
    assert result["reason_code"] == "MODEL_IN_USE"
    assert not unload.called


@respx.mock
@pytest.mark.asyncio
async def test_unload_requires_valid_reservation_ownership():
    model_states = {"model-a": "loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)
    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        return_value=httpx.Response(200, json={"instance_id": "model-a"})
    )

    result = await manager.unload_idle_model(
        "test-primary",
        "model-a",
        reservation["reservation_id"],
        "wrong-owner",
    )
    assert result["error"]["code"] == "RESERVATION_OWNER_MISMATCH"
    assert not unload_route.called


@respx.mock
@pytest.mark.asyncio
async def test_reservation_expiring_during_unload_preflight_prevents_request(
    monkeypatch,
):
    model_states = {"model-a": "loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)
    original = manager.idle_model_eligibility

    async def expire_after_eligibility(instance_id: str, model_id: str) -> dict:
        result = await original(instance_id, model_id)
        manager._reservations[reservation["reservation_id"]].expires_at = (
            manager._utc_now() - timedelta(seconds=1)
        )
        return result

    monkeypatch.setattr(manager, "idle_model_eligibility", expire_after_eligibility)
    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        return_value=httpx.Response(200, json={"instance_id": "model-a"})
    )

    result = await manager.unload_idle_model(
        "test-primary",
        "model-a",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["error"]["code"] == "RESERVATION_EXPIRED"
    assert not unload_route.called


@respx.mock
@pytest.mark.asyncio
async def test_reservation_expiring_during_load_preflight_prevents_request(
    monkeypatch,
):
    model_states = {"model-a": "not-loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)
    original = manager.model_load_eligibility

    async def expire_after_eligibility(
        instance_id: str,
        model_id: str,
        reservation_id: str,
        owner_credential: str,
    ) -> dict:
        result = await original(
            instance_id,
            model_id,
            reservation_id,
            owner_credential,
        )
        manager._reservations[reservation_id].expires_at = (
            manager._utc_now() - timedelta(seconds=1)
        )
        return result

    monkeypatch.setattr(manager, "model_load_eligibility", expire_after_eligibility)
    load_route = respx.post(f"{BASE_URL}/api/v1/models/load").mock(
        return_value=httpx.Response(
            200,
            json={"instance_id": "model-b", "status": "loaded"},
        )
    )

    result = await manager.load_model(
        "test-primary",
        "model-b",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["error"]["code"] == "RESERVATION_EXPIRED"
    assert not load_route.called


@respx.mock
@pytest.mark.asyncio
async def test_unload_is_confirmed_and_idempotent():
    model_states = {"model-a": "loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)

    def unload(request: httpx.Request) -> httpx.Response:
        model_states["model-a"] = "not-loaded"
        return httpx.Response(200, json={"instance_id": "model-a"})

    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        side_effect=unload
    )
    first = await manager.unload_idle_model(
        "test-primary",
        "model-a",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    second = await manager.unload_idle_model(
        "test-primary",
        "model-a",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )

    assert first["operation_status"] == "UNLOADED"
    assert first["unloading_attempted"] is True
    assert first["unloading_completed"] is True
    assert "model-a" not in first["loaded_models_after"]
    assert second == first
    assert unload_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_already_unloaded_model_does_not_send_unload_request():
    model_states = {"model-a": "not-loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)
    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        return_value=httpx.Response(200, json={"instance_id": "model-a"})
    )

    result = await manager.unload_idle_model(
        "test-primary",
        "model-a",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["operation_status"] == "ALREADY_UNLOADED"
    assert not result["unloading_attempted"]
    assert not unload_route.called


@respx.mock
@pytest.mark.asyncio
async def test_unload_timeout_preserves_reservation_without_retry():
    model_states = {"model-a": "loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)
    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        side_effect=httpx.TimeoutException("timeout")
    )

    first = await manager.unload_idle_model(
        "test-primary",
        "model-a",
        reservation["reservation_id"],
        reservation["owner_credential"],
        1,
    )
    second = await manager.unload_idle_model(
        "test-primary",
        "model-a",
        reservation["reservation_id"],
        reservation["owner_credential"],
        1,
    )

    assert first["operation_status"] == "TIMED_OUT"
    assert second["operation_status"] == "RECOVERY_REQUIRED"
    assert manager._reservations[reservation["reservation_id"]].state.value == (
        "RECOVERY_REQUIRED"
    )
    assert unload_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_concurrent_duplicate_unload_sends_one_request():
    model_states = {"model-a": "loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)
    request_started = asyncio.Event()
    finish_request = asyncio.Event()

    async def unload(request: httpx.Request) -> httpx.Response:
        request_started.set()
        await finish_request.wait()
        model_states["model-a"] = "not-loaded"
        return httpx.Response(200, json={"instance_id": "model-a"})

    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        side_effect=unload
    )
    first_task = asyncio.create_task(
        manager.unload_idle_model(
            "test-primary",
            "model-a",
            reservation["reservation_id"],
            reservation["owner_credential"],
        )
    )
    await request_started.wait()
    second = await manager.unload_idle_model(
        "test-primary",
        "model-a",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    finish_request.set()
    first = await first_task

    assert second["operation_status"] == "UNLOADING"
    assert first["operation_status"] == "UNLOADED"
    assert unload_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_multiple_idle_models_return_selection_unknown():
    model_states = {
        "model-a": "loaded",
        "model-b": "loaded",
        "model-c": "not-loaded",
    }
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager, "model-c")

    result = await manager.model_load_eligibility(
        "test-primary",
        "model-c",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["eligibility"] == "UNKNOWN"
    assert result["reason_code"] == "IDLE_MODEL_SELECTION_UNKNOWN"
    assert result["unloading_required"] is True
    assert result["unload_model_id"] is None
    assert result["automatic_eviction"] == "PROHIBITED"


@respx.mock
@pytest.mark.asyncio
async def test_load_unloads_only_idle_model_before_loading_selected_model():
    model_states = {"model-a": "loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)
    eligibility = await manager.model_load_eligibility(
        "test-primary",
        "model-b",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert eligibility["eligibility"] == "ELIGIBLE"
    assert eligibility["unloading_required"] is True
    assert eligibility["unload_model_id"] == "model-a"
    assert eligibility["automatic_eviction"] == "PERMITTED"

    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        side_effect=lambda request: (
            model_states.__setitem__("model-a", "not-loaded")
            or httpx.Response(200, json={"instance_id": "model-a"})
        )
    )
    load_route = respx.post(f"{BASE_URL}/api/v1/models/load").mock(
        side_effect=lambda request: (
            model_states.__setitem__("model-b", "loaded")
            or httpx.Response(
                200,
                json={"instance_id": "model-b", "status": "loaded"},
            )
        )
    )

    result = await manager.load_model(
        "test-primary",
        "model-b",
        reservation["reservation_id"],
        reservation["owner_credential"],
        10,
    )

    assert result["operation_status"] == "READY"
    assert result["gateway_unloaded_models"] == ["model-a"]
    assert unload_route.call_count == 1
    assert load_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_definitive_load_failure_after_unload_preserves_unload_record_and_releases():
    model_states = {
        "model-a": "loaded",
        "model-b": "not-loaded",
        "model-c": "not-loaded",
    }
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)

    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        side_effect=lambda request: (
            model_states.__setitem__("model-a", "not-loaded")
            or httpx.Response(200, json={"instance_id": "model-a"})
        )
    )
    load_route = respx.post(f"{BASE_URL}/api/v1/models/load").mock(
        return_value=httpx.Response(400, json={"error": "load rejected"})
    )

    result = await manager.load_model(
        "test-primary",
        "model-b",
        reservation["reservation_id"],
        reservation["owner_credential"],
        10,
    )

    unload_record = manager._unload_results[
        (reservation["reservation_id"], "model-a")
    ]
    assert result["operation_status"] == "FAILED"
    assert result["reason_code"] == "MODEL_LOAD_FAILED"
    assert result["loaded_models_after"] == []
    assert result["gateway_unloaded_models"] == ["model-a"]
    assert unload_record.status.value == "UNLOADED"
    assert unload_record.unloading_completed is True
    assert unload_route.call_count == 1
    assert load_route.call_count == 1
    readiness = await manager.instance_readiness("test-primary", "model-b")
    assert readiness["readiness"] == "READY"
    assert readiness["available"] is True

    released = await manager.release_reservation(
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert released["reservation_state"] == "RELEASED"
    next_reservation = await reserve(manager, "model-c", "task-2")
    assert next_reservation["reservation_state"] == "RESERVED"


@respx.mock
@pytest.mark.asyncio
async def test_definitive_load_failure_without_unload_allows_safe_reuse():
    model_states = {
        "model-a": "not-loaded",
        "model-b": "not-loaded",
        "model-c": "not-loaded",
    }
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)
    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        return_value=httpx.Response(200, json={"instance_id": "model-a"})
    )
    load_route = respx.post(f"{BASE_URL}/api/v1/models/load").mock(
        return_value=httpx.Response(400, json={"error": "load rejected"})
    )

    result = await manager.load_model(
        "test-primary",
        "model-b",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )

    assert result["operation_status"] == "FAILED"
    assert result["loaded_models_after"] == []
    assert result["gateway_unloaded_models"] == []
    assert not unload_route.called
    assert load_route.call_count == 1
    released = await manager.release_reservation(
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert released["reservation_state"] == "RELEASED"
    next_reservation = await reserve(manager, "model-c", "task-2")
    assert next_reservation["reservation_state"] == "RESERVED"


@respx.mock
@pytest.mark.asyncio
async def test_definitive_unload_failure_prevents_dependent_load():
    model_states = {"model-a": "loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)
    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        return_value=httpx.Response(400, json={"error": "unload rejected"})
    )
    load_route = respx.post(f"{BASE_URL}/api/v1/models/load").mock(
        return_value=httpx.Response(
            200,
            json={"instance_id": "model-b", "status": "loaded"},
        )
    )

    result = await manager.load_model(
        "test-primary",
        "model-b",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )

    unload_record = manager._unload_results[
        (reservation["reservation_id"], "model-a")
    ]
    assert result["operation_status"] == "BLOCKED"
    assert result["reason_code"] == "MODEL_UNLOAD_FAILED"
    assert result["loading_attempted"] is False
    assert unload_record.status.value == "FAILED"
    assert model_states["model-a"] == "loaded"
    assert unload_route.call_count == 1
    assert not load_route.called


@respx.mock
@pytest.mark.asyncio
async def test_unresolved_load_keeps_expired_reservation_capacity_until_reconciled():
    model_states = {"model-a": "loaded", "model-b": "not-loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    reservation = await reserve(manager)

    unload_route = respx.post(f"{BASE_URL}/api/v1/models/unload").mock(
        side_effect=lambda request: (
            model_states.__setitem__("model-a", "not-loaded")
            or httpx.Response(200, json={"instance_id": "model-a"})
        )
    )

    request_started = asyncio.Event()
    finish_request = asyncio.Event()

    async def timeout_during_load(request: httpx.Request) -> httpx.Response:
        model_states["model-b"] = "loading"
        manager._reservations[reservation["reservation_id"]].expires_at = (
            manager._utc_now() - timedelta(seconds=1)
        )
        request_started.set()
        await finish_request.wait()
        raise httpx.TimeoutException("load timed out")

    load_route = respx.post(f"{BASE_URL}/api/v1/models/load").mock(
        side_effect=timeout_during_load
    )
    load_task = asyncio.create_task(
        manager.load_model(
            "test-primary",
            "model-b",
            reservation["reservation_id"],
            reservation["owner_credential"],
            1,
        )
    )
    await request_started.wait()
    assert manager._active_reservation_count("test-primary") == 1
    unresolved_release = await manager.release_reservation(
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert unresolved_release["error"]["code"] == "RECOVERY_REQUIRED"
    finish_request.set()
    first = await load_task
    assert first["operation_status"] == "RECOVERY_REQUIRED"
    assert first["gateway_unloaded_models"] == ["model-a"]
    assert manager._unload_results[
        (reservation["reservation_id"], "model-a")
    ].status.value == "UNLOADED"

    readiness = await manager.instance_readiness("test-primary", "model-b")
    assert readiness["readiness"] == "UNKNOWN"
    assert readiness["reason_code"] == "RECOVERY_REQUIRED"
    assert readiness["recovery_models"] == ["model-b"]
    assert manager._active_reservation_count("test-primary") == 1
    blocked_release = await manager.release_reservation(
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert blocked_release["error"]["code"] == "RECOVERY_REQUIRED"

    model_states["model-b"] = "not-loaded"
    resolved = await manager.load_model(
        "test-primary",
        "model-b",
        reservation["reservation_id"],
        reservation["owner_credential"],
        1,
    )
    assert resolved["operation_status"] == "FAILED"
    assert resolved["reason_code"] == "MODEL_LOAD_FAILED"
    assert resolved["gateway_unloaded_models"] == ["model-a"]
    assert resolved["loaded_models_after"] == []
    assert manager._active_reservation_count("test-primary") == 0
    assert unload_route.call_count == 1
    assert load_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_concurrent_switches_do_not_send_a_second_load():
    model_states = {
        "model-a": "not-loaded",
        "model-b": "not-loaded",
        "model-c": "not-loaded",
    }
    mock_runtime(model_states)
    manager = make_manager(model_states)
    first_reservation = await reserve(manager, "model-b", "task-1")
    second_reservation = await reserve(manager, "model-c", "task-2")
    request_started = asyncio.Event()
    finish_request = asyncio.Event()

    async def load(request: httpx.Request) -> httpx.Response:
        request_started.set()
        await finish_request.wait()
        model_states["model-b"] = "loaded"
        return httpx.Response(
            200,
            json={"instance_id": "model-b", "status": "loaded"},
        )

    load_route = respx.post(f"{BASE_URL}/api/v1/models/load").mock(
        side_effect=load
    )
    first_task = asyncio.create_task(
        manager.load_model(
            "test-primary",
            "model-b",
            first_reservation["reservation_id"],
            first_reservation["owner_credential"],
            10,
        )
    )
    await request_started.wait()
    second = await manager.load_model(
        "test-primary",
        "model-c",
        second_reservation["reservation_id"],
        second_reservation["owner_credential"],
    )
    finish_request.set()
    first = await first_task

    assert second["operation_status"] == "BLOCKED"
    assert second["reason_code"] == "MODEL_LOADING"
    assert first["operation_status"] == "READY"
    assert load_route.call_count == 1


@pytest.mark.parametrize(
    ("protection", "expected_state"),
    [
        ("active", "LOADED_ACTIVE"),
        ("reserved", "LOADED_RESERVED"),
        ("unresolved", "RECOVERY_REQUIRED"),
    ],
)
@respx.mock
@pytest.mark.asyncio
async def test_protected_model_disappearance_is_reported_and_does_not_stick(
    protection: str,
    expected_state: str,
):
    model_states = {"model-a": "loaded", "model-b": "loaded"}
    mock_runtime(model_states)
    manager = make_manager(model_states)
    target_reservation = await reserve(manager, "model-b", "target-task")

    if protection in {"active", "reserved"}:
        protected_reservation = await reserve(manager, "model-a", "protected-task")
        if protection == "active":
            manager.activate_reservation(
                protected_reservation["reservation_id"],
                protected_reservation["owner_credential"],
            )
    else:
        manager.set_loading_operation("test-primary", "model-a")

    instance = manager.registry.get("test-primary")
    assert instance is not None
    assessment = manager._idle_assessment(
        instance,
        "model-a",
        {"state": ModelState.LOADED},
    )
    assert assessment["gateway_workload_state"] == expected_state
    assert assessment["idle_eligibility"] is False

    operation = LoadingOperation(
        instance_id="test-primary",
        model_id="model-b",
        reservation_id=target_reservation["reservation_id"],
        status=LoadingOperationStatus.RECOVERY_REQUIRED,
        started_at=manager._utc_now(),
        completed_at=None,
        loading_attempted=True,
        loading_succeeded=False,
        readiness_confirmed=False,
        endpoint="/api/v1/models/load",
        reason_code="LOADING_OUTCOME_UNCERTAIN",
        diagnostic="Load outcome is awaiting reconciliation.",
        loaded_models_before=["model-a", "model-b"],
        protected_models_before=["model-a"],
        idle_models_before=[],
    )
    manager._loading_results[
        (target_reservation["reservation_id"], "model-b")
    ] = operation
    manager._loading_operations["test-primary"].add("model-b")
    manager._mark_reservation_recovery_required(
        manager._reservations[target_reservation["reservation_id"]]
    )
    model_states["model-a"] = "not-loaded"

    reconciled = await manager._reconcile_loading_operation(
        instance,
        operation,
    )

    assert reconciled.status == LoadingOperationStatus.FAILED
    assert reconciled.loading_succeeded is True
    assert reconciled.protected_model_disappearance is True
    assert reconciled.protected_models_disappeared == ["model-a"]
    assert reconciled.unexpected_models_disappeared == ["model-a"]
    assert "model-a" in reconciled.diagnostic
    assert manager._reservations[target_reservation["reservation_id"]].state.value == (
        "RESERVED"
    )
    released = await manager.release_reservation(
        target_reservation["reservation_id"],
        target_reservation["owner_credential"],
    )
    assert released["reservation_state"] == "RELEASED"
