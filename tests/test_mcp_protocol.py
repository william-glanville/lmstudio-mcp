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
    async def idle_model_eligibility(
        self,
        instance_id: str,
        model_id: str,
    ) -> dict:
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
        return {
            "instance_id": instance_id,
            "model_id": model_id,
            "reservation_id": reservation_id,
            "operation_status": "READY",
        }


@pytest.mark.asyncio
async def test_mcp_protocol_discovers_and_invokes_lifecycle_tools(monkeypatch):
    monkeypatch.setattr(
        server_module,
        "reservation_manager",
        MockReservationManager(),
    )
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
