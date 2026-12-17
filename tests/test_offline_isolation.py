import httpx
import pytest
from offline_network_guard import OutboundNetworkBlocked


@pytest.mark.asyncio
async def test_unmocked_httpx_request_is_blocked_by_offline_guard(
    offline_network_guard,
):
    async with httpx.AsyncClient(trust_env=False) as client:
        with pytest.raises(OutboundNetworkBlocked):
            await client.get("http://192.0.2.1:1234/test-only")

    assert len(offline_network_guard) == 1
    assert offline_network_guard[0] in {
        "anyio.connect_tcp",
        "socket.connect",
        "socket.connect_ex",
        "socket.getaddrinfo",
    }
