"""LM-01 MCP stdio server for instance registry and read-only health checks."""

import asyncio

from mcp.server.mcpserver import MCPServer

from lmstudio_mcp.health import HealthAdapter
from lmstudio_mcp.registry import load_registry

registry = load_registry()
health_adapter = HealthAdapter()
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


async def run() -> None:
    await server.run_stdio_async()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
