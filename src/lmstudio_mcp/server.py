"""LM-01 MCP stdio server for instance registry and read-only health checks."""

import asyncio
from typing import Any, Literal

from mcp.server.mcpserver import MCPServer
from pydantic import StrictBool

from lmstudio_mcp.health import HealthAdapter
from lmstudio_mcp.inventory import InventoryAdapter
from lmstudio_mcp.registry import load_registry
from lmstudio_mcp.reservations import DEFAULT_LEASE_SECONDS, ReservationManager
from lmstudio_mcp.tasks import TaskManager

registry = load_registry()
health_adapter = HealthAdapter()
inventory_adapter = InventoryAdapter()
reservation_manager = ReservationManager(registry, health_adapter, inventory_adapter)
task_manager = TaskManager(reservation_manager)
server = MCPServer(name="lmstudio-instance-registry", version="0.1.0")


@server.tool(
    name="list_instances",
    description="List configured LM Studio instances without connecting to them.",
)
def list_instances() -> dict:
    return {
        "instances": [
            {
                "instance_id": instance.instance_id,
                "display_name": instance.display_name,
                "enabled": instance.enabled,
                "base_url": str(instance.base_url),
                "authentication_mode": instance.authentication_mode,
                "tags": instance.tags,
                "operating_mode": instance.operating_mode,
                "model_lifecycle_policy": instance.model_lifecycle_policy.value,
            }
            for instance in registry.instances
        ]
    }


@server.tool(
    name="instance_health",
    description="Check the read-only health of one explicitly configured LM Studio instance.",
)
async def instance_health(instance_id: str) -> dict:
    instance = registry.get(instance_id)
    if instance is None:
        return {
            "error": {
                "code": "INSTANCE_NOT_FOUND",
                "message": "No configured instance exists for the supplied instance_id.",
            }
        }
    if not instance.enabled:
        return {
            "instance_id": instance.instance_id,
            "state": "UNKNOWN",
            "error": {
                "code": "INSTANCE_DISABLED",
                "message": "The configured instance is disabled.",
            },
        }

    result = await health_adapter.check(instance)
    return result.to_dict()


@server.tool(
    name="list_models",
    description="Read-only model inventory for one configured instance or all enabled instances.",
)
async def list_models(instance_id: str | None = None) -> dict:
    if instance_id is not None:
        instance = registry.get(instance_id)
        if instance is None:
            return {
                "error": {
                    "code": "INSTANCE_NOT_FOUND",
                    "message": "No configured instance exists for the supplied instance_id.",
                }
            }
        if not instance.enabled:
            return {
                "instance_id": instance.instance_id,
                "models": [],
                "error": {
                    "code": "INSTANCE_DISABLED",
                    "message": "The configured instance is disabled.",
                },
            }
        return await inventory_adapter.list_models(instance)

    return {
        "instances": [
            await inventory_adapter.list_models(instance)
            for instance in registry.instances
            if instance.enabled
        ]
    }


@server.tool(
    name="model_info",
    description="Read-only metadata for one model on one explicitly configured instance.",
)
async def model_info(instance_id: str, model_id: str) -> dict:
    instance = registry.get(instance_id)
    if instance is None:
        return {
            "error": {
                "code": "INSTANCE_NOT_FOUND",
                "message": "No configured instance exists for the supplied instance_id.",
            }
        }
    if not instance.enabled:
        return {
            "instance_id": instance.instance_id,
            "error": {
                "code": "INSTANCE_DISABLED",
                "message": "The configured instance is disabled.",
            },
        }

    inventory = await inventory_adapter.list_models(instance)
    for model in inventory.get("models", []):
        if model.get("model_id") == model_id:
            return model
    if "error" in inventory:
        return inventory
    return {
        "instance_id": instance_id,
        "model_id": model_id,
        "error": {
            "code": "MODEL_NOT_FOUND",
            "message": "The model is not present in this instance's inventory.",
        },
    }


@server.tool(
    name="instance_readiness",
    description="Report instance readiness for a specific model without changing model state.",
)
async def instance_readiness(instance_id: str, model_id: str) -> dict:
    return await reservation_manager.instance_readiness(instance_id, model_id)


@server.tool(
    name="reserve_instance",
    description="Atomically reserve one workload capacity slot for a configured instance.",
)
async def reserve_instance(
    instance_id: str,
    model_id: str,
    task_id: str,
    lease_seconds: float = DEFAULT_LEASE_SECONDS,
) -> dict:
    return await reservation_manager.reserve_instance(
        instance_id,
        model_id,
        task_id,
        lease_seconds,
    )


@server.tool(
    name="renew_reservation",
    description="Renew a workload reservation using its secure ownership credential.",
)
async def renew_reservation(
    reservation_id: str,
    owner_credential: str,
    requested_extension: float,
) -> dict:
    return await reservation_manager.renew_reservation(
        reservation_id,
        owner_credential,
        requested_extension,
    )


@server.tool(
    name="release_reservation",
    description="Release a workload reservation using its secure ownership credential.",
)
async def release_reservation(
    reservation_id: str,
    owner_credential: str,
) -> dict:
    return await reservation_manager.release_reservation(
        reservation_id,
        owner_credential,
    )


@server.tool(
    name="model_load_eligibility",
    description="Evaluate model-loading eligibility without loading or unloading a model.",
)
async def model_load_eligibility(
    instance_id: str,
    model_id: str,
    reservation_id: str,
    owner_credential: str,
) -> dict:
    return await reservation_manager.model_load_eligibility(
        instance_id,
        model_id,
        reservation_id,
        owner_credential,
    )


@server.tool(
    name="idle_model_eligibility",
    description="Determine whether a loaded model is idle and eligible for managed unloading.",
)
async def idle_model_eligibility(instance_id: str, model_id: str) -> dict:
    return await reservation_manager.idle_model_eligibility(
        instance_id,
        model_id,
    )


@server.tool(
    name="unload_idle_model",
    description="Unload an explicitly selected loaded model only when it is confirmed idle.",
)
async def unload_idle_model(
    instance_id: str,
    model_id: str,
    reservation_id: str,
    owner_credential: str,
    unloading_timeout_seconds: float = 300.0,
) -> dict:
    return await reservation_manager.unload_idle_model(
        instance_id,
        model_id,
        reservation_id,
        owner_credential,
        unloading_timeout_seconds,
    )


@server.tool(
    name="load_model",
    description="Controlled read/loaded-model operation: load an explicitly selected model using a valid reservation.",
)
async def load_model(
    instance_id: str,
    model_id: str,
    reservation_id: str,
    owner_credential: str,
    loading_timeout_seconds: float = 300.0,
) -> dict:
    return await reservation_manager.load_model(
        instance_id,
        model_id,
        reservation_id,
        owner_credential,
        loading_timeout_seconds,
    )


@server.tool(
    name="submit_task",
    description="Execute a bounded inference task on the explicitly selected LM Studio instance and model.",
)
async def submit_task(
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
    allow_model_lifecycle_changes: StrictBool = True,
) -> dict[str, Any]:
    return await task_manager.submit_task(
        task_id,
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


@server.tool(
    name="task_status",
    description="Read the current process-local status of a submitted inference task.",
)
async def task_status(task_id: str) -> dict[str, Any]:
    return task_manager.task_status(task_id)


@server.tool(
    name="cancel_task",
    description="Report whether a task can be cancelled; LM Studio cancellation is currently unsupported.",
)
async def cancel_task(task_id: str) -> dict[str, Any]:
    return task_manager.cancel_task(task_id)


async def run() -> None:
    await server.run_stdio_async()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
