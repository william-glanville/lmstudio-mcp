import asyncio
from pathlib import Path

import httpx
import pytest
import respx

from lmstudio_mcp.loading import LoadingOperation, LoadingOperationStatus
from lmstudio_mcp.registry import InstanceConfig, InstanceRegistry
from lmstudio_mcp.reservations import ReservationManager, ReservationState

ROOT = Path(__file__).resolve().parents[1]


def make_instance(
    instance_id: str = "test-primary",
    base_url: str = "http://127.0.0.1:1234",
    operating_mode: str = "SHARED_UNVERIFIED",
    max_concurrent_tasks: int = 1,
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
            "max_concurrent_tasks": max_concurrent_tasks,
            "allow_automatic_loading": True,
            "allow_automatic_unloading": False,
            "operating_mode": operating_mode,
            "tags": ["test"],
        }
    )


def make_manager(mode: str = "TRUSTED_EXCLUSIVE", capacity: int = 1):
    instances = [
        make_instance(
            operating_mode=mode,
            max_concurrent_tasks=capacity,
        ),
        make_instance(
            instance_id="test-secondary",
            base_url="http://127.0.0.1:1235",
            operating_mode=mode,
            max_concurrent_tasks=capacity,
        ),
    ]
    return ReservationManager(InstanceRegistry(instances=instances))


def native_payload(model_id: str = "publisher/model", state: str = "loaded"):
    return {
        "data": [
            {
                "id": model_id,
                "object": "model",
                "type": "llm",
                "state": state,
                "max_context_length": 32768,
                "capabilities": ["tool_use"],
            }
        ],
        "object": "list",
    }


def mock_live_inventory(base_url: str = "http://127.0.0.1:1234", state: str = "loaded"):
    respx.get(f"{base_url}/api/v0/models").mock(
        return_value=httpx.Response(200, json=native_payload(state=state))
    )
    respx.get(f"{base_url}/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "publisher/model", "object": "model"}], "object": "list"},
        )
    )


def test_operating_mode_defaults_conservatively():
    instance = make_instance(operating_mode="SHARED_UNVERIFIED")
    assert instance.operating_mode == "SHARED_UNVERIFIED"
    with pytest.raises(ValueError):
        make_instance(operating_mode="UNKNOWN")


@respx.mock
@pytest.mark.asyncio
async def test_trusted_exclusive_ready():
    mock_live_inventory()
    manager = make_manager()
    result = await manager.instance_readiness("test-primary", "publisher/model")
    assert result["readiness"] == "READY"
    assert result["available"] is True
    assert result["exclusivity_basis"] == "ADMINISTRATOR_DECLARED"


@respx.mock
@pytest.mark.asyncio
async def test_f2_06_recovery_blocks_one_instance_without_blocking_another():
    mock_live_inventory()
    secondary_url = "http://127.0.0.1:1235"
    mock_live_inventory(base_url=secondary_url, state="not-loaded")
    secondary_runtime = {"loaded": False}

    def load_secondary(request: httpx.Request) -> httpx.Response:
        secondary_runtime["loaded"] = True
        return httpx.Response(
            200,
            json={"instance_id": "publisher/model", "status": "loaded"},
        )
    load_route = respx.post(f"{secondary_url}/api/v1/models/load").mock(
        side_effect=load_secondary
    )
    respx.get(f"{secondary_url}/api/v1/models").mock(
        side_effect=lambda request: httpx.Response(
            200,
            json={
                "models": [
                    {
                        "key": "publisher/model",
                        "loaded_instances": (
                            [{"id": "publisher/model"}]
                            if secondary_runtime["loaded"]
                            else []
                        ),
                    }
                ]
            },
        )
    )
    manager = make_manager(capacity=1)
    primary_reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-primary",
        300,
    )
    primary_state = manager._reservations[primary_reservation["reservation_id"]]
    operation = LoadingOperation(
        instance_id="test-primary",
        model_id="publisher/model",
        reservation_id=primary_reservation["reservation_id"],
        status=LoadingOperationStatus.RECOVERY_REQUIRED,
        started_at=manager._utc_now(),
        completed_at=manager._utc_now(),
        loading_attempted=True,
        loading_succeeded=False,
        readiness_confirmed=False,
        endpoint="/api/v1/models/load",
        reason_code="READINESS_UNKNOWN",
        diagnostic="Reconciliation could not establish the operation outcome.",
    )
    manager._loading_results[
        (primary_reservation["reservation_id"], "publisher/model")
    ] = operation
    manager._loading_operations["test-primary"].add("publisher/model")
    manager._mark_reservation_recovery_required(primary_state)

    primary_readiness = await manager.instance_readiness(
        "test-primary",
        "publisher/model",
    )
    primary_eligibility = await manager.model_load_eligibility(
        "test-primary",
        "publisher/model",
        primary_reservation["reservation_id"],
        primary_reservation["owner_credential"],
    )
    primary_new_reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-primary-new",
        300,
    )
    secondary_readiness = await manager.instance_readiness(
        "test-secondary",
        "publisher/model",
    )
    secondary_reservation = await manager.reserve_instance(
        "test-secondary",
        "publisher/model",
        "task-secondary",
        300,
    )
    secondary_load = await manager.load_model(
        "test-secondary",
        "publisher/model",
        secondary_reservation["reservation_id"],
        secondary_reservation["owner_credential"],
    )

    assert primary_readiness["health"] == "ONLINE"
    assert primary_readiness["readiness"] == "UNKNOWN"
    assert primary_readiness["reason_code"] == "RECOVERY_REQUIRED"
    assert primary_eligibility["error"]["code"] == "RECOVERY_REQUIRED"
    assert primary_new_reservation["error"]["code"] == "RECOVERY_REQUIRED"
    assert secondary_readiness["health"] == "ONLINE"
    assert secondary_readiness["readiness"] == "READY"
    assert secondary_reservation["reservation_state"] == "RESERVED"
    assert secondary_load["operation_status"] == "READY"
    assert load_route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_shared_instance_is_blocked():
    mock_live_inventory()
    manager = make_manager(mode="SHARED_UNVERIFIED")
    result = await manager.instance_readiness("test-primary", "publisher/model")
    assert result["readiness"] == "UNKNOWN"
    assert result["available"] is False
    assert result["exclusivity_basis"] == "UNVERIFIED"
    assert "Extern" in result["limitation"]


@respx.mock
@pytest.mark.asyncio
async def test_busy_instance():
    mock_live_inventory()
    manager = make_manager(capacity=1)
    first = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    second = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-2",
        300,
    )
    assert "reservation_id" in first
    assert second["error"]["code"] == "INSTANCE_BUSY"


@respx.mock
@pytest.mark.asyncio
async def test_two_simultaneous_reservations_only_one_succeeds():
    mock_live_inventory()
    manager = make_manager(capacity=1)
    results = await asyncio.gather(
        manager.reserve_instance("test-primary", "publisher/model", "task-a", 300),
        manager.reserve_instance("test-primary", "publisher/model", "task-b", 300),
    )
    successes = [result for result in results if "reservation_id" in result]
    rejections = [result for result in results if "error" in result]
    assert len(successes) == 1
    assert len(rejections) == 1
    assert rejections[0]["error"]["code"] in {"INSTANCE_BUSY", "RESERVATION_CONFLICT"}


@respx.mock
@pytest.mark.asyncio
async def test_duplicate_acquisition_is_idempotent():
    mock_live_inventory()
    manager = make_manager()
    first = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    second = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    assert first["reservation_id"] == second["reservation_id"]


@respx.mock
@pytest.mark.asyncio
async def test_conflicting_task_id_reuse():
    mock_live_inventory()
    manager = make_manager()
    await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    second = await manager.reserve_instance(
        "test-primary",
        "publisher/other",
        "task-1",
        300,
    )
    assert second["error"]["code"] == "RESERVATION_CONFLICT"


@respx.mock
@pytest.mark.asyncio
async def test_renew_release_and_owner_validation():
    mock_live_inventory()
    manager = make_manager()
    reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    renewal = await manager.renew_reservation(
        reservation["reservation_id"],
        reservation["owner_credential"],
        100,
    )
    assert "reservation_id" in renewal
    duplicate = await manager.renew_reservation(
        reservation["reservation_id"],
        reservation["owner_credential"],
        100,
    )
    assert duplicate["lease_expiration_timestamp"] == renewal["lease_expiration_timestamp"]
    mismatch = await manager.renew_reservation(
        reservation["reservation_id"],
        "wrong-owner",
        100,
    )
    assert mismatch["error"]["code"] == "RESERVATION_OWNER_MISMATCH"
    released = await manager.release_reservation(
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert released["reservation_state"] == ReservationState.RELEASED
    duplicate_release = await manager.release_reservation(
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert duplicate_release["reservation_state"] == ReservationState.RELEASED


@respx.mock
@pytest.mark.asyncio
async def test_active_workload_protects_capacity_and_lease():
    mock_live_inventory()
    manager = make_manager()
    reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    activated = manager.activate_reservation(
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert activated["reservation_state"] == ReservationState.ACTIVE
    manager._reservations[reservation["reservation_id"]].expires_at = (
        manager._utc_now()
    )
    assert (
        manager._active_reservation_count("test-primary")
        == 1
    )
    second = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-2",
        300,
    )
    assert second["error"]["code"] == "INSTANCE_BUSY"


@respx.mock
@pytest.mark.asyncio
async def test_expired_reserved_lease_is_reclaimed():
    mock_live_inventory()
    manager = make_manager()
    reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    manager._reservations[reservation["reservation_id"]].expires_at = (
        manager._utc_now()
    )
    assert manager._active_reservation_count("test-primary") == 0
    assert (
        manager._reservations[reservation["reservation_id"]].state
        == ReservationState.EXPIRED
    )


@respx.mock
@pytest.mark.asyncio
async def test_loading_eligibility_loaded_model():
    mock_live_inventory()
    manager = make_manager()
    reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    result = await manager.model_load_eligibility(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["eligibility"] == "ELIGIBLE"
    assert result["model_loaded"] is True
    assert result["loading_required"] is False
    assert result["automatic_eviction"] == "PROHIBITED"


@respx.mock
@pytest.mark.asyncio
async def test_loading_eligibility_unloaded_resource_unknown():
    mock_live_inventory(state="not-loaded")
    manager = make_manager()
    reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    result = await manager.model_load_eligibility(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["eligibility"] == "ELIGIBLE"
    assert result["resource_assessment"] == "OPERATOR_PROVISIONED_UNVERIFIED"


@respx.mock
@pytest.mark.asyncio
async def test_loading_eligibility_sufficient_resources():
    mock_live_inventory(state="not-loaded")
    manager = make_manager()
    manager.set_resource_evidence("test-primary", "SUFFICIENT")
    reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    result = await manager.model_load_eligibility(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["eligibility"] == "ELIGIBLE"
    assert result["eviction_requirement"] == "NONE"


@respx.mock
@pytest.mark.asyncio
async def test_loading_eligibility_invalid_owner():
    mock_live_inventory()
    manager = make_manager()
    reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    result = await manager.model_load_eligibility(
        "test-primary",
        "publisher/model",
        reservation["reservation_id"],
        "wrong-owner",
    )
    assert result["error"]["code"] == "RESERVATION_OWNER_MISMATCH"


@respx.mock
@pytest.mark.asyncio
async def test_model_not_installed_is_distinct():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [{
                    "id": "publisher/model",
                    "object": "model",
                    "state": "not-loaded",
                }],
                "object": "list",
            },
        )
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(200, json={"models": []})
    )
    manager = make_manager()
    reservation = await manager.reserve_instance(
        "test-primary",
        "publisher/model",
        "task-1",
        300,
    )
    assert "reservation_id" in reservation
    manager._reservations[reservation["reservation_id"]].model_id = "publisher/missing"
    result = await manager.model_load_eligibility(
        "test-primary",
        "publisher/missing",
        reservation["reservation_id"],
        reservation["owner_credential"],
    )
    assert result["reason_code"] == "MODEL_NOT_INSTALLED"
