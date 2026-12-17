import asyncio
import contextlib
import json
import sys
from pathlib import Path

import pytest
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.shared.memory import create_client_server_memory_streams

from lmstudio_mcp import server as server_module


class MockReservationManager:
    def __init__(self):
        self.lifecycle_calls = []

    async def idle_model_eligibility(
        self,
        instance_id: str,
        model_id: str,
    ) -> dict:
        self.lifecycle_calls.append(("idle", instance_id, model_id))
        return {
            "instance_id": instance_id,
            "model_id": model_id,
            "eligibility": "ELIGIBLE",
        }

    async def unload_idle_model(
        self,
        instance_id: str,
        model_id: str,
        reservation_id: str,
        owner_credential: str,
        unloading_timeout_seconds: float,
    ) -> dict:
        self.lifecycle_calls.append(
            ("unload", instance_id, model_id, reservation_id, owner_credential, unloading_timeout_seconds)
        )
        return {
            "instance_id": instance_id,
            "model_id": model_id,
            "reservation_id": reservation_id,
            "operation_status": "UNLOADED",
        }

    async def load_model(
        self,
        instance_id: str,
        model_id: str,
        reservation_id: str,
        owner_credential: str,
        loading_timeout_seconds: float,
    ) -> dict:
        self.lifecycle_calls.append(
            ("load", instance_id, model_id, reservation_id, owner_credential, loading_timeout_seconds)
        )
        return {
            "instance_id": instance_id,
            "model_id": model_id,
            "reservation_id": reservation_id,
            "operation_status": "READY",
        }


@pytest.mark.asyncio
async def test_mcp_protocol_discovers_and_invokes_lifecycle_tools(monkeypatch):
    mock_manager = MockReservationManager()
    monkeypatch.setattr(server_module, "reservation_manager", mock_manager)
    lowlevel_server = server_module.server._lowlevel_server

    async with create_client_server_memory_streams() as (client, server):
        server_task = asyncio.create_task(
            lowlevel_server.run(
                server[0],
                server[1],
                lowlevel_server.create_initialization_options(),
            )
        )
        try:
            async with ClientSession(client[0], client[1]) as session:
                await session.initialize()
                tool_result = await session.list_tools()
                tool_names = {tool.name for tool in tool_result.tools}
                assert {
                    "idle_model_eligibility",
                    "unload_idle_model",
                    "load_model",
                    "submit_task",
                    "task_status",
                    "cancel_task",
                } <= tool_names

                idle = await session.call_tool(
                    "idle_model_eligibility",
                    {"instance_id": "test-primary", "model_id": "model-a"},
                )
                unload = await session.call_tool(
                    "unload_idle_model",
                    {
                        "instance_id": "test-primary",
                        "model_id": "model-a",
                        "reservation_id": "reservation-1",
                        "owner_credential": "owner-secret",
                    },
                )
                load = await session.call_tool(
                    "load_model",
                    {
                        "instance_id": "test-primary",
                        "model_id": "model-b",
                        "reservation_id": "reservation-1",
                        "owner_credential": "owner-secret",
                    },
                )

                assert json.loads(idle.content[0].text)["eligibility"] == "ELIGIBLE"
                assert json.loads(unload.content[0].text)["operation_status"] == "UNLOADED"
                assert json.loads(load.content[0].text)["operation_status"] == "READY"
                assert mock_manager.lifecycle_calls[1][4] == "owner-secret"
                assert mock_manager.lifecycle_calls[2][4] == "owner-secret"
        finally:
            if not server_task.done():
                server_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await server_task


@pytest.mark.asyncio
async def test_mcp_stdio_startup_and_tool_discovery():
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "lmstudio_mcp.server"],
        cwd=Path(__file__).resolve().parents[1],
    )
    async with (
        stdio_client(parameters) as (read_stream, write_stream),
        ClientSession(read_stream, write_stream) as session,
    ):
        await asyncio.wait_for(session.initialize(), timeout=15)
        result = await asyncio.wait_for(session.list_tools(), timeout=15)
        names = {tool.name for tool in result.tools}
        assert "idle_model_eligibility" in names
        assert "unload_idle_model" in names
        assert "load_model" in names
        assert {"submit_task", "task_status", "cancel_task"} <= names


@pytest.mark.asyncio
async def test_mcp_task_tools_discover_and_invoke(monkeypatch):
    class MockTaskManager:
        async def submit_task(self, *args):
            return {
                "task_id": args[0],
                "task_state": "COMPLETED",
                "result": "offline mock",
            }

        def task_status(self, task_id):
            return {"task_id": task_id, "task_state": "COMPLETED"}

        def cancel_task(self, task_id):
            return {
                "task_id": task_id,
                "task_state": "RUNNING",
                "error": {"code": "CANCELLATION_UNSUPPORTED"},
            }

    monkeypatch.setattr(server_module, "task_manager", MockTaskManager())
    lowlevel_server = server_module.server._lowlevel_server

    async with create_client_server_memory_streams() as (client, server):
        server_task = asyncio.create_task(
            lowlevel_server.run(
                server[0],
                server[1],
                lowlevel_server.create_initialization_options(),
            )
        )
        try:
            async with ClientSession(client[0], client[1]) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                by_name = {tool.name: tool for tool in tools}
                submit_schema = by_name["submit_task"].input_schema
                assert {
                    "task_id",
                    "instance_id",
                    "model_id",
                    "prompt",
                    "output_mode",
                    "timeout_seconds",
                    "max_output_tokens",
                } <= set(submit_schema["required"])
                assert submit_schema["properties"]["output_mode"]["enum"] == [
                    "text",
                    "json",
                ]

                submitted = await session.call_tool(
                    "submit_task",
                    {
                        "task_id": "protocol-task",
                        "instance_id": "test-primary",
                        "model_id": "publisher/model",
                        "prompt": "hello",
                        "output_mode": "text",
                        "timeout_seconds": 10,
                        "max_output_tokens": 64,
                    },
                )
                status = await session.call_tool(
                    "task_status",
                    {"task_id": "protocol-task"},
                )
                cancelled = await session.call_tool(
                    "cancel_task",
                    {"task_id": "protocol-task"},
                )

                assert json.loads(submitted.content[0].text)["task_state"] == "COMPLETED"
                assert json.loads(status.content[0].text)["task_state"] == "COMPLETED"
                assert (
                    json.loads(cancelled.content[0].text)["error"]["code"]
                    == "CANCELLATION_UNSUPPORTED"
                )
        finally:
            if not server_task.done():
                server_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await server_task
