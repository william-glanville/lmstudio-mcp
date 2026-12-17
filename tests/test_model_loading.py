
import httpx
import pytest
import respx

from lmstudio_mcp.loading import LoadingAdapter
from lmstudio_mcp.registry import InstanceConfig, InstanceRegistry
from lmstudio_mcp.reservations import ReservationManager


def make_instance(
    instance_id: str = "test-primary",
    base_url: str = "http://127.0.0.1:1234",
) -> InstanceConfig:
    return InstanceConfig.model_validate(
        {
            "instance_id": instance_id,
            "display_name": "Test instance",
            "base_url": base_url,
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
    )


def native_payload(model_id: str = "publisher/model", state: str = "not-loaded"):
    return {
        "data": [
            {
                "id": model_id,
                "object": "model",
                "type": "llm",
                "state": state,
                "max_context_length": 32768,
                "size_bytes": 100,
            }
        ],
        "object": "list",
    }


def v1_payload(model_id: str = "publisher/model", loaded: bool = False):
    return {
        "models": [
            {
                "key": model_id,
                "type": "llm",
                "size_bytes": 100,
                "loaded_instances": (
                    [{"id": model_id, "config": {"context_length": 4096}}]
                    if loaded
                    else []
                ),
            }
        ]
    }


def mock_inventory(state: str = "not-loaded", base_url: str = "http://127.0.0.1:1234"):
    respx.get(f"{base_url}/api/v0/models").mock(
        return_value=httpx.Response(200, json=native_payload(state=state))
    )
    respx.get(f"{base_url}/api/v1/models").mock(
        return_value=httpx.Response(
            200,
            json=v1_payload(loaded=state == "loaded"),
        )
    )
    respx.get(f"{base_url}/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "publisher/model", "object": "model"}], "object": "list"},
        )
    )


def make_manager(
    resource_evidence: str = "SUFFICIENT",
):
    instance = make_instance()
    manager = ReservationManager(
        InstanceRegistry(instances=[instance]),
        loading_adapter=LoadingAdapter(),
    )
    manager.set_resource_evidence("test-primary", resource_evidence)
    return manager


async def reserve(manager: ReservationManager, task_id: str = "task-1"):
    return await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        task_id,
        300,
    )


@respx.mock
@pytest.mark.asyncio
async def test_already_loaded_is_idempotent():
    mock_inventory(state="loaded")
    post = respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        return_value=httpx.Response(200, json={"status": "loaded"})
    )
    manager = make_manager(resource_evidence="UNKNOWN")
    reservation = await reserve(manager)
    first = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    second = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert first["operation_status"] == "ALREADY_LOADED"
    assert second["operation_status"] == "ALREADY_LOADED"
    assert not post.called


@respx.mock
@pytest.mark.asyncio
async def test_successful_loading_and_readiness_confirmation():
    mock_inventory(state="not-loaded")
    respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        return_value=httpx.Response(
            200,
            json={
                "type": "llm",
                "instance_id": "publisher/model",
                "load_time_seconds": 1.25,
                "status": "loaded",
            },
        )
    )
    respx.get("http://127.0.0.1:1234/api/v1/models").mock(
        return_value=httpx.Response(
            200,
            json=v1_payload(loaded=True),
        )
    )
    manager = make_manager()
    reservation = await reserve(manager)
    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
        30,
    )
    assert result["operation_status"] == "READY"
    assert result["loading_attempted"] is True
    assert result["loading_succeeded"] is True
    assert result["readiness_confirmed"] is True
    assert result["reason_code"] == "LOADED_AND_READY"
    assert result["instance_health"] == "ONLINE"
    assert result["admission_readiness"] == "BUSY"
    assert result["instance_accepting_new_work"] is False
    assert result["reservation_status"] == "RESERVED"
    assert result["failure_category"] is None


@respx.mock
@pytest.mark.asyncio
async def test_unknown_resource_evidence_allows_operator_provisioned_loading():
    mock_inventory()
    post = respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        return_value=httpx.Response(500)
    )
    manager = make_manager(resource_evidence="UNKNOWN")
    reservation = await reserve(manager)
    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["operation_status"] == "FAILED"
    assert result["reason_code"] == "MODEL_LOAD_FAILED"
    assert result["loaded_models_after"] == []
    assert result["outcome_definitive"] is True
    assert result["reconciliation_required"] is False
    assert result["http_status"] == 500
    assert post.called


@respx.mock
@pytest.mark.asyncio
async def test_insufficient_resources_block_loading():
    mock_inventory()
    post = respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        return_value=httpx.Response(500)
    )
    manager = make_manager(resource_evidence="INSUFFICIENT")
    reservation = await reserve(manager)
    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["operation_status"] == "BLOCKED"
    assert result["reason_code"] == "RESOURCE_UNAVAILABLE"
    assert not post.called


@respx.mock
@pytest.mark.asyncio
async def test_invalid_reservation_owner():
    mock_inventory()
    manager = make_manager()
    reservation = await reserve(manager)
    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        "wrong-owner",
    )
    assert result["error"]["code"] == "RESERVATION_OWNER_MISMATCH"


@respx.mock
@pytest.mark.asyncio
async def test_authentication_failure():
    mock_inventory()
    respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        return_value=httpx.Response(401)
    )
    manager = make_manager()
    reservation = await reserve(manager)
    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["reason_code"] == "AUTHENTICATION_FAILED"
    assert result["operation_status"] == "BLOCKED"
    assert result["failure_category"] == "AUTHENTICATION"
    assert result["outcome_definitive"] is True
    assert result["reconciliation_required"] is False


@respx.mock
@pytest.mark.asyncio
async def test_loading_timeout_preserves_uncertain_operation():
    runtime_state = {"state": "not-loaded"}
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        side_effect=lambda request: httpx.Response(
            200,
            json=native_payload(state=runtime_state["state"]),
        )
    )
    respx.get("http://127.0.0.1:1234/api/v1/models").mock(
        return_value=httpx.Response(200, json=v1_payload(loaded=False))
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "publisher/model", "object": "model"}]},
        )
    )

    def timeout_during_load(request: httpx.Request) -> httpx.Response:
        runtime_state["state"] = "loading"
        raise httpx.TimeoutException("timeout")

    load_route = respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        side_effect=timeout_during_load
    )
    manager = make_manager()
    reservation = await reserve(manager)
    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
        1,
    )
    runtime_state["state"] = "not-loaded"
    reconciled = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
        1,
    )
    assert result["operation_status"] == "RECOVERY_REQUIRED"
    assert result["reason_code"] == "READINESS_UNKNOWN"
    assert reconciled["operation_status"] == "FAILED"
    assert reconciled["reason_code"] == "MODEL_LOAD_FAILED"
    assert reconciled["outcome_definitive"] is True
    assert reconciled["reconciliation_required"] is False
    assert result["reservation_id"] == reservation["reservation_id"]
    assert load_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_f2_02_http_rejection_with_loading_model_remains_unresolved():
    runtime_state = {"state": "not-loaded"}
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        side_effect=lambda request: httpx.Response(
            200,
            json=native_payload(state=runtime_state["state"]),
        )
    )
    respx.get("http://127.0.0.1:1234/api/v1/models").mock(
        side_effect=lambda request: httpx.Response(
            200,
            json=v1_payload(loaded=runtime_state["state"] == "loaded"),
        )
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "publisher/model", "object": "model"}]},
        )
    )

    def rejected_while_loading(request: httpx.Request) -> httpx.Response:
        runtime_state["state"] = "loading"
        return httpx.Response(400, json={"error": "ambiguous rejection"})

    load_route = respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        side_effect=rejected_while_loading
    )
    manager = make_manager()
    reservation = await reserve(manager)

    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )

    assert result["operation_status"] == "RECOVERY_REQUIRED"
    assert result["outcome_definitive"] is False
    assert result["reconciliation_required"] is True
    assert result["retry_same_operation_safe"] is False
    assert result["reservation_status"] == "RECOVERY_REQUIRED"
    assert result["failure_category"] == "OUTCOME_UNCERTAIN"
    assert result["failure_reason"]["code"] == "READINESS_UNKNOWN"
    assert result["http_status"] == 400
    assert result["instance_health"] == "ONLINE"
    assert result["admission_readiness"] == "UNKNOWN"
    assert result["instance_accepting_new_work"] is False
    assert load_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_f2_02b_native_inventory_absence_is_not_terminal_evidence():
    runtime = {"request_sent": False}

    def native_inventory(request: httpx.Request) -> httpx.Response:
        models = [] if runtime["request_sent"] else native_payload()["data"]
        return httpx.Response(200, json={"data": models})

    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        side_effect=native_inventory
    )
    respx.get("http://127.0.0.1:1234/api/v1/models").mock(
        return_value=httpx.Response(200, json=v1_payload(loaded=False))
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "publisher/model", "object": "model"}]},
        )
    )

    def disappear_after_rejection(request: httpx.Request) -> httpx.Response:
        runtime["request_sent"] = True
        return httpx.Response(400, json={"error": "ambiguous rejection"})

    load_route = respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        side_effect=disappear_after_rejection
    )
    manager = make_manager()
    reservation = await reserve(manager)

    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )

    assert result["operation_status"] == "RECOVERY_REQUIRED"
    assert result["outcome_definitive"] is False
    assert result["reconciliation_required"] is True
    assert result["reservation_status"] == "RECOVERY_REQUIRED"
    assert "absence alone" in result["diagnostic"]
    assert load_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_f2_03_timeout_reconciles_to_delayed_success_without_retry():
    runtime_state = {"state": "not-loaded"}
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        side_effect=lambda request: httpx.Response(
            200,
            json=native_payload(state=runtime_state["state"]),
        )
    )
    respx.get("http://127.0.0.1:1234/api/v1/models").mock(
        side_effect=lambda request: httpx.Response(
            200,
            json=v1_payload(loaded=runtime_state["state"] == "loaded"),
        )
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "publisher/model", "object": "model"}]},
        )
    )

    def timeout_during_load(request: httpx.Request) -> httpx.Response:
        runtime_state["state"] = "loading"
        raise httpx.TimeoutException("load timed out")

    load_route = respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        side_effect=timeout_during_load
    )
    manager = make_manager()
    reservation = await reserve(manager)

    unresolved = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
        1,
    )
    runtime_state["state"] = "loaded"
    reconciled = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
        1,
    )

    assert unresolved["operation_status"] == "RECOVERY_REQUIRED"
    assert unresolved["retry_same_operation_safe"] is False
    assert reconciled["operation_status"] == "READY"
    assert reconciled["outcome_definitive"] is True
    assert reconciled["reconciliation_required"] is False
    assert reconciled["failure_category"] is None
    assert load_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_f2_13_unavailable_reconciliation_keeps_instance_recovery_local():
    runtime = {"fail_native_once": False}

    def native_inventory(request: httpx.Request) -> httpx.Response:
        if runtime["fail_native_once"]:
            runtime["fail_native_once"] = False
            return httpx.Response(503)
        return httpx.Response(200, json=native_payload())

    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        side_effect=native_inventory
    )
    respx.get("http://127.0.0.1:1234/api/v1/models").mock(
        return_value=httpx.Response(200, json=v1_payload(loaded=False))
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "publisher/model", "object": "model"}]},
        )
    )

    def timeout_after_submission(request: httpx.Request) -> httpx.Response:
        runtime["fail_native_once"] = True
        raise httpx.TimeoutException("load timed out")

    load_route = respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        side_effect=timeout_after_submission
    )
    manager = make_manager()
    reservation = await reserve(manager)

    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
        1,
    )
    later_reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-later",
        300,
    )

    assert result["operation_status"] == "RECOVERY_REQUIRED"
    assert result["instance_health"] == "ONLINE"
    assert result["admission_readiness"] == "UNKNOWN"
    assert result["instance_accepting_new_work"] is False
    assert result["reservation_status"] == "RECOVERY_REQUIRED"
    assert result["reconciliation_required"] is True
    assert result["failure_category"] == "OUTCOME_UNCERTAIN"
    assert result["failure_reason"]["code"] == "READINESS_UNKNOWN"
    assert later_reservation["error"]["code"] == "RECOVERY_REQUIRED"
    assert load_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_f2_08_new_authorized_request_after_failure_is_not_blacklisted():
    runtime_state = {"state": "not-loaded"}
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        side_effect=lambda request: httpx.Response(
            200,
            json=native_payload(state=runtime_state["state"]),
        )
    )
    respx.get("http://127.0.0.1:1234/api/v1/models").mock(
        side_effect=lambda request: httpx.Response(
            200,
            json=v1_payload(loaded=runtime_state["state"] == "loaded"),
        )
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "publisher/model", "object": "model"}]},
        )
    )
    load_calls = 0

    def load(request: httpx.Request) -> httpx.Response:
        nonlocal load_calls
        load_calls += 1
        if load_calls == 1:
            return httpx.Response(400, json={"error": "terminal rejection"})
        runtime_state["state"] = "loaded"
        return httpx.Response(
            200,
            json={"instance_id": "publisher/model", "status": "loaded"},
        )

    load_route = respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        side_effect=load
    )
    manager = make_manager()
    first_reservation = await reserve(manager, "task-first")
    failed = await manager.load_model(
        "test-primary",
        "publisher/model",
        first_reservation["reservation_id"],
        first_reservation["owner_credential"],
    )
    released = await manager.release_reservation(
        first_reservation["reservation_id"],
        first_reservation["owner_credential"],
    )
    second_reservation = await reserve(manager, "task-second")
    succeeded = await manager.load_model(
        "test-primary",
        "publisher/model",
        second_reservation["reservation_id"],
        second_reservation["owner_credential"],
    )

    assert failed["operation_status"] == "FAILED"
    assert failed["outcome_definitive"] is True
    assert failed["failure_category"] == "MODEL_OPERATION"
    assert failed["failure_reason"]["code"] == "MODEL_LOAD_FAILED"
    assert failed["http_status"] == 400
    assert failed["instance_health"] == "ONLINE"
    assert failed["admission_readiness"] == "BUSY"
    assert failed["instance_accepting_new_work"] is False
    assert failed["reservation_status"] == "RESERVED"
    assert failed["retry_same_operation_safe"] is True
    assert first_reservation["owner_credential"] not in str(failed)
    assert released["reservation_state"] == "RELEASED"
    assert succeeded["operation_status"] == "READY"
    assert load_route.call_count == 2


@respx.mock
@pytest.mark.asyncio
async def test_unexpected_loading_response():
    mock_inventory()
    respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        return_value=httpx.Response(
            200,
            json={"unexpected": "response"},
        )
    )
    manager = make_manager()
    reservation = await reserve(manager)
    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["operation_status"] == "FAILED"
    assert result["reason_code"] == "MODEL_LOAD_FAILED"


@respx.mock
@pytest.mark.asyncio
async def test_duplicate_loading_request_is_idempotent():
    mock_inventory()
    load_route = respx.post("http://127.0.0.1:1234/api/v1/models/load").mock(
        return_value=httpx.Response(
            200,
            json={
                "instance_id": "publisher/model",
                "status": "loaded",
            },
        )
    )
    respx.get("http://127.0.0.1:1234/api/v1/models").mock(
        return_value=httpx.Response(
            200,
            json=v1_payload(loaded=True),
        )
    )
    manager = make_manager()
    reservation = await reserve(manager)
    first = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    second = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert first["operation_status"] == "READY"
    assert second["operation_status"] == "READY"
    assert load_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_loading_while_another_model_load_in_progress():
    mock_inventory()
    manager = make_manager()
    reservation = await reserve(manager)
    manager.set_loading_operation("test-primary", "other/model")
    result = await manager.load_model(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["operation_status"] == "BLOCKED"
    assert result["reason_code"] == "MODEL_LOADING"
