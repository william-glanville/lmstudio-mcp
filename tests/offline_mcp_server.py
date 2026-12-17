import os

from offline_network_guard import install_network_guard


class RuntimeAccessForbidden:
    def __getattr__(self, _name):
        raise AssertionError("The offline MCP subprocess accessed runtime services.")


def main():
    install_network_guard(
        attempt_log=os.environ.get("LMSTUDIO_OFFLINE_GUARD_LOG"),
    )

    import lmstudio_mcp.registry as registry_module
    from lmstudio_mcp.registry import InstanceRegistry

    offline_registry = InstanceRegistry(instances=[])
    registry_module.load_registry = lambda *_args, **_kwargs: offline_registry

    import lmstudio_mcp.server as server_module

    server_module.registry = offline_registry
    server_module.health_adapter = RuntimeAccessForbidden()
    server_module.inventory_adapter = RuntimeAccessForbidden()
    server_module.reservation_manager = RuntimeAccessForbidden()
    server_module.task_manager = RuntimeAccessForbidden()

    if os.environ.get("LMSTUDIO_OFFLINE_TEST") != "1":
        raise RuntimeError(
            "The isolated MCP test launcher requires its test marker."
        )

    server_module.main()


if __name__ == "__main__":
    main()
