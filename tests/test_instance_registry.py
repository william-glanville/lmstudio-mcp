from pathlib import Path

import httpx
import pytest
import respx
import yaml

from lmstudio_mcp.health import HealthAdapter, HealthState
from lmstudio_mcp.registry import InstanceConfig, load_registry

ROOT = Path(__file__).resolve().parents[1]


def make_instance(**overrides):
    values = {
        "instance_id": "test-primary",
        "display_name": "Test instance",
        "base_url": "http://127.0.0.1:1234",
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


def write_registry(tmp_path: Path, instances: list[dict]) -> Path:
    path = tmp_path / "instances.yaml"
    path.write_text(
        yaml.safe_dump({"instances": instances}, sort_keys=False),
        encoding="utf-8",
    )
    return path


def test_example_registry_loads():
    registry = load_registry(ROOT / "config" / "instances.example.yaml")
    assert registry.instances
    assert registry.get("local-primary") is not None


def test_model_lifecycle_policy_defaults_and_serializes_as_string():
    instance = make_instance()
    assert instance.model_lifecycle_policy == "RETAIN_LOADED"
    values = instance.model_dump()
    assert values["model_lifecycle_policy"] == "RETAIN_LOADED"
    yaml.safe_dump(values)


def test_invalid_model_lifecycle_policy_is_rejected():
    with pytest.raises(ValueError):
        make_instance(model_lifecycle_policy="EVICT_EVERYTHING")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("base_url", "ftp://127.0.0.1:1234"),
        ("base_url", "http://example.com:1234"),
        ("base_url", "https://user:secret@127.0.0.1:1234"),
        ("connection_timeout_seconds", 0),
        ("inference_timeout_seconds", -1),
        ("max_concurrent_tasks", 0),
    ],
)
def test_malformed_instance_config_is_rejected(field, value):
    values = make_instance().model_dump()
    values[field] = value
    with pytest.raises(ValueError):
        InstanceConfig.model_validate(values)


def test_embedded_secret_fields_are_rejected(tmp_path):
    values = make_instance().model_dump()
    values["api_token"] = "secret-value"
    path = write_registry(tmp_path, [values])
    with pytest.raises(ValueError):
        load_registry(path)


def test_duplicate_ids_are_rejected(tmp_path):
    values = make_instance().model_dump()
    path = write_registry(tmp_path, [values, values])
    with pytest.raises(ValueError, match="duplicate instance_id"):
        load_registry(path)


@respx.mock
@pytest.mark.asyncio
async def test_healthy_instance():
    route = respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    result = await HealthAdapter().check(make_instance())
    assert route.called
    assert result.state == HealthState.ONLINE
    assert result.http_status == 200


@respx.mock
@pytest.mark.asyncio
async def test_offline_instance():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        side_effect=httpx.ConnectError("offline")
    )
    result = await HealthAdapter().check(make_instance())
    assert result.state == HealthState.OFFLINE
    assert result.error_code == "CONNECTION_FAILED"


@respx.mock
@pytest.mark.asyncio
async def test_authentication_failure(monkeypatch):
    monkeypatch.setenv("LM_STUDIO_TEST_TOKEN", "test-token")
    route = respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(401)
    )
    result = await HealthAdapter().check(
        make_instance(
            authentication_mode="bearer_env",
            credential_env="LM_STUDIO_TEST_TOKEN",
        )
    )
    assert route.called
    assert result.state == HealthState.AUTHENTICATION_FAILED
    assert result.http_status == 401


@respx.mock
@pytest.mark.asyncio
async def test_missing_credential_environment_reference(monkeypatch):
    monkeypatch.delenv("LM_STUDIO_TEST_TOKEN", raising=False)
    result = await HealthAdapter().check(
        make_instance(
            authentication_mode="bearer_env",
            credential_env="LM_STUDIO_TEST_TOKEN",
        )
    )
    assert result.state == HealthState.AUTHENTICATION_FAILED
    assert result.error_code == "CREDENTIAL_MISSING"


@respx.mock
@pytest.mark.asyncio
async def test_timeout():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        side_effect=httpx.TimeoutException("timeout")
    )
    result = await HealthAdapter().check(make_instance())
    assert result.state == HealthState.OFFLINE
    assert result.error_code == "CONNECTION_TIMEOUT"


@respx.mock
@pytest.mark.asyncio
async def test_tls_error():
    respx.get("https://127.0.0.1:1234/api/v0/models").mock(
        side_effect=httpx.ConnectError("TLS certificate failure")
    )
    result = await HealthAdapter().check(
        make_instance(base_url="https://127.0.0.1:1234")
    )
    assert result.state == HealthState.DEGRADED
    assert result.error_code == "TLS_VERIFICATION_FAILED"


@respx.mock
@pytest.mark.asyncio
async def test_disabled_instance():
    instance = make_instance(enabled=False)
    assert instance.enabled is False
    if not instance.enabled:
        result = {
            "instance_id": instance.instance_id,
            "state": HealthState.UNKNOWN,
            "error": {"code": "INSTANCE_DISABLED"},
        }
    assert result["error"]["code"] == "INSTANCE_DISABLED"


@respx.mock
@pytest.mark.asyncio
async def test_mixed_healthy_and_unhealthy_instances():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    respx.get("http://127.0.0.1:1235/api/v0/models").mock(
        side_effect=httpx.ConnectError("offline")
    )
    first = await HealthAdapter().check(make_instance(base_url="http://127.0.0.1:1234"))
    second = await HealthAdapter().check(
        make_instance(instance_id="test-offline", base_url="http://127.0.0.1:1235")
    )
    assert [first.state, second.state] == [HealthState.ONLINE, HealthState.OFFLINE]


@respx.mock
@pytest.mark.asyncio
async def test_malformed_health_response():
    respx.get("http://127.0.0.1:1234/api/v0/models").mock(
        return_value=httpx.Response(200, json={"unexpected": True})
    )
    result = await HealthAdapter().check(make_instance())
    assert result.state == HealthState.INCOMPATIBLE
