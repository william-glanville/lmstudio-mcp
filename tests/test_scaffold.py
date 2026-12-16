import importlib
import importlib.metadata
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_package_imports():
    package = importlib.import_module("lmstudio_mcp")
    assert package.__doc__


def test_package_metadata_is_valid():
    metadata = importlib.metadata.metadata("lmstudio-mcp-gateway")
    assert metadata["Name"] == "lmstudio-mcp-gateway"
    assert metadata["Version"] == "0.1.0"
    assert metadata["Requires-Python"] == ">=3.12"


def test_expected_modules_are_discoverable():
    assert importlib.util.find_spec("lmstudio_mcp") is not None
    assert importlib.util.find_spec("lmstudio_mcp.server") is not None


def test_example_yaml_parses_and_has_required_fields():
    config_path = ROOT / "config" / "instances.example.yaml"
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))

    assert isinstance(data, dict)
    instances = data["instances"]
    assert isinstance(instances, list)
    assert instances

    required = {
        "instance_id",
        "display_name",
        "base_url",
        "enabled",
        "authentication_mode",
        "credential_env",
        "connection_timeout_seconds",
        "inference_timeout_seconds",
        "max_concurrent_tasks",
        "allow_automatic_loading",
        "allow_automatic_unloading",
    }
    assert required <= instances[0].keys()


def test_example_yaml_has_no_literal_credentials_and_valid_local_endpoint():
    config_path = ROOT / "config" / "instances.example.yaml"
    text = config_path.read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    instance = data["instances"][0]

    assert "password" not in text.lower()
    assert "api_key:" not in text.lower()
    assert "bearer " not in text.lower()
    assert instance["credential_env"] is None

    parsed = urlparse(instance["base_url"])
    assert parsed.scheme in {"http", "https"}
    assert parsed.hostname


def test_test_discovery_and_development_dependencies():
    assert (ROOT / "tests").is_dir()
    for distribution in ("pytest", "pytest-asyncio", "respx", "ruff"):
        assert importlib.metadata.version(distribution)


def test_ruff_executes_successfully():
    result = subprocess.run(
        [sys.executable, "-m", "ruff", "check", ".", "--exclude", ".venv"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_python_compilation_succeeds():
    result = subprocess.run(
        [sys.executable, "-m", "compileall", "-q", "src", "tests"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
