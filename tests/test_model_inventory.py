import httpx
import pytest
import respx

from lmstudio_mcp.inventory import InventoryAdapter, ModelState
from lmstudio_mcp.registry import InstanceConfig
from lmstudio_mcp.server import list_models, model_info


def make_instance(
    instance_id: str = "test-primary",
    base_url: str = "http://127.0.0.1:1234",
    **overrides,
) -> InstanceConfig:
    values = {
        "instance_id": instance_id,
        "display_name": "Test instance",
        "base_url": base_url,
        "enabled": True,
        "authentication_mode": "none",
        "credential_env": None,
        "connection_timeout_seconds": 5,
        "inference_timeout_seconds": 180,
        "max_concurrent_tasks": 1,
        "allow_automatic_loading": False,
        "allow_automatic_unloading": False,
        "tags": ["test"],
    }
    values.update(overrides)
    return InstanceConfig.model_validate(values)


NATIVE_MODELS = {
    "data": [
        {
            "id": "publisher/same-model",
            "object": "model",
            "type": "llm",
            "quantization": "Q4_K_M",
            "state": "loaded",
            "max_context_length": 32768,
            "capabilities": ["tool_use"],
        },
        {
            "id": "publisher/unloaded-model",
            "object": "model",
            "type": "llm",
            "state": "not-loaded",
        },
    ],
    "object": "list",
}


@respx.mock
@pytest.mark.asyncio
async def test_native_and_openai_inventory():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json=NATIVE_MODELS)
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {"id": "publisher/same-model", "object": "model"},
                    {"id": "publisher/unloaded-model", "object": "model"},
                ],
                "object": "list",
            },
        )
    )

    result = await InventoryAdapter().list_models(make_instance())

    assert len(result["models"]) == 2
    loaded = result["models"][0]
    assert loaded["instance_id"] == "test-primary"
    assert loaded["model_id"] == "publisher/same-model"
    assert loaded["state"] == ModelState.LOADED
    assert loaded["context_capacity"] == 32768
    assert loaded["quantization"] == "Q4_K_M"
    assert loaded["model_type"] == "llm"
    assert loaded["inference_features"] == ["tool_use"]
    assert loaded["openai_compatible"] is True
    assert result["models"][1]["state"] == ModelState.INSTALLED


@respx.mock
@pytest.mark.asyncio
async def test_duplicate_model_ids_remain_instance_scoped():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json=NATIVE_MODELS)
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(404)
    )
    respx.get("http://127.0.0.1:1235/api/v0/models").mock(
        return_value=httpx.Response(200, json=NATIVE_MODELS)
    )
    respx.get("http://127.0.0.1:1235/v1/models").mock(
        return_value=httpx.Response(404)
    )

    adapter = InventoryAdapter()
    first = await adapter.list_models(make_instance(base_url="http://127.0.0.1:1234"))
    second = await adapter.list_models(
        make_instance(
            instance_id="test-secondary",
            base_url="http://127.0.0.1:1235",
        )
    )

    assert first["models"][0]["model_id"] == second["models"][0]["model_id"]
    assert first["models"][0]["instance_id"] == "test-primary"
    assert second["models"][0]["instance_id"] == "test-secondary"


@respx.mock
@pytest.mark.asyncio
async def test_missing_fields_report_unknown_without_guesses():
    payload = {
        "data": [{"id": "publisher/minimal", "state": "not-loaded"}],
        "object": "list",
    }
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json=payload)
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(404)
    )

    result = await InventoryAdapter().list_models(make_instance())
    model = result["models"][0]

    assert model["state"] == ModelState.INSTALLED
    assert model["inference_features"] == "UNKNOWN"
    assert "context_capacity" not in model
    assert "quantization" not in model
    assert "model_type" not in model
    assert "size" not in model
    assert "size_bytes" not in model


@respx.mock
@pytest.mark.asyncio
async def test_incompatible_native_api_version():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json={"unexpected": []})
    )
    result = await InventoryAdapter().list_models(make_instance())
    assert result["models"] == []
    assert result["error"]["code"] == "INCOMPATIBLE_API"


@respx.mock
@pytest.mark.asyncio
async def test_authentication_failure(monkeypatch):
    monkeypatch.setenv("LM_STUDIO_TEST_TOKEN", "test-token")
    route = respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(401)
    )
    result = await InventoryAdapter().list_models(
        make_instance(
            authentication_mode="bearer_env",
            credential_env="LM_STUDIO_TEST_TOKEN",
        )
    )
    assert route.called
    assert result["error"]["code"] == "AUTHENTICATION_FAILED"


@respx.mock
@pytest.mark.asyncio
async def test_partial_inventory_when_openai_endpoint_is_unavailable():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json=NATIVE_MODELS)
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(404)
    )

    result = await InventoryAdapter().list_models(make_instance())

    assert len(result["models"]) == 2
    assert result["partial"] is True
    assert result["warning"]["code"] == "OPENAI_INVENTORY_UNAVAILABLE"


@respx.mock
@pytest.mark.asyncio
async def test_model_not_found_behavior_is_structured():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json=NATIVE_MODELS)
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [], "object": "list"})
    )

    inventory = await InventoryAdapter().list_models(make_instance())
    found = next(
        model
        for model in inventory["models"]
        if model["model_id"] == "publisher/same-model"
    )
    assert found["model_id"] == "publisher/same-model"
    assert all(
        model["model_id"] != "publisher/missing"
        for model in inventory["models"]
    )


@pytest.mark.parametrize(
    ("reported", "expected"),
    [
        ("loading", ModelState.LOADING),
        ("unloading", ModelState.UNLOADING),
        ("unavailable", ModelState.UNAVAILABLE),
        ("error", ModelState.ERROR),
        ("new-future-state", ModelState.UNKNOWN),
        (None, ModelState.UNKNOWN),
    ],
)
def test_explicit_model_state_mapping(reported, expected):
    normalized = InventoryAdapter()._normalize_model(
        make_instance(),
        {"id": "publisher/model", "state": reported},
        False,
    )
    assert normalized["state"] == expected


@respx.mock
@pytest.mark.asyncio
async def test_offline_inventory_does_not_infer_models():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        side_effect=httpx.ConnectError("offline")
    )
    result = await InventoryAdapter().list_models(make_instance())
    assert result["models"] == []
    assert result["error"]["code"] == "CONNECTION_FAILED"


@respx.mock
@pytest.mark.asyncio
async def test_mcp_model_info_not_found():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json=NATIVE_MODELS)
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [], "object": "list"})
    )

    result = await model_info("local-primary", "publisher/missing")
    assert result["error"]["code"] == "MODEL_NOT_FOUND"


@pytest.mark.asyncio
async def test_mcp_model_info_unknown_instance():
    result = await model_info("unknown-instance", "publisher/model")
    assert result["error"]["code"] == "INSTANCE_NOT_FOUND"


@respx.mock
@pytest.mark.asyncio
async def test_mcp_list_models():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json=NATIVE_MODELS)
    )
    respx.get("http://127.0.0.1:1234/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [], "object": "list"})
    )

    result = await list_models("local-primary")
    assert result["instance_id"] == "local-primary"
    assert len(result["models"]) == 2
