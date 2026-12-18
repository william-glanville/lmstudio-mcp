import json
import os
import re
import sys
from pathlib import Path

import pytest
import yaml
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SKILL_PATH = PROJECT_ROOT / "skills" / "lmstudio-local-delegation" / "SKILL.md"
SCENARIO_PATH = PROJECT_ROOT / "docs" / "lm05-scenario-matrix.md"


def test_skill_source_has_supported_frontmatter_and_required_guidance():
    text = SKILL_PATH.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    assert match is not None

    frontmatter = yaml.safe_load(match.group(1))
    assert frontmatter["name"] == "lmstudio-local-delegation"
    assert isinstance(frontmatter["description"], str)
    assert len(frontmatter["description"]) >= 100
    assert set(frontmatter) == {"name", "description"}

    for required in (
        "Responsibility boundary",
        "Data authorisation",
        "Model and instance selection",
        "Gateway admission",
        "Task submission",
        "Structured output",
        "Failure handling",
        "Result review and provenance",
        "Security restrictions",
        "Required examples",
        "Known limitations",
    ):
        assert required in text
    assert "implement another model-management service" not in text.lower()


def test_skill_has_no_embedded_credentials_or_unsupported_resource_claims():
    text = SKILL_PATH.read_text(encoding="utf-8").lower()
    assert "bearer " not in text
    assert "owner_credential:" not in text
    assert "password=" not in text

    for forbidden_claim in (
        "arbitrary shell access",
        "repository-write capability",
        "database execution",
        "network scanning",
        "credential access",
    ):
        assert forbidden_claim in text


def test_scenario_matrix_contains_s01_through_s20():
    text = SCENARIO_PATH.read_text(encoding="utf-8")
    for number in range(1, 21):
        scenario_id = f"S{number:02d}"
        assert re.search(rf"\| {scenario_id} \|", text)
        assert re.search(rf"\| {scenario_id} \|[^|]*\|[^|]*\|[^|]*\| PASS \|", text)


def test_skill_documentation_references_existing_files():
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    assert "skills/lmstudio-local-delegation/SKILL.md" in readme
    assert "docs/lm05-copilot-skill.md" in readme
    assert "docs/lm05-scenario-matrix.md" in readme

    install_doc = (PROJECT_ROOT / "docs" / "lm05-copilot-skill.md")
    assert install_doc.is_file()
    install_text = install_doc.read_text(encoding="utf-8")
    assert "Actual Copilot Skill invocation is NOT VERIFIED" in install_text
    assert "LM-05 creates repository source only" in install_text


@pytest.mark.asyncio
async def test_isolated_mcp_contract_for_skill_tools(
    tmp_path,
    offline_network_guard,
):
    env = os.environ.copy()
    tests_directory = str(PROJECT_ROOT / "tests")
    python_path = [tests_directory]
    if env.get("PYTHONPATH"):
        python_path.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(python_path)
    env["LMSTUDIO_OFFLINE_TEST"] = "1"
    guard_log = tmp_path / "lm05-blocked-network.txt"
    env["LMSTUDIO_OFFLINE_GUARD_LOG"] = str(guard_log)

    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "offline_mcp_server"],
        env=env,
        cwd=PROJECT_ROOT,
    )
    async with (
        stdio_client(parameters) as (read_stream, write_stream),
        ClientSession(read_stream, write_stream) as session,
    ):
        await session.initialize()
        result = await session.list_tools()
        tools = {tool.name: tool for tool in result.tools}

        required = {
            "list_instances",
            "instance_health",
            "list_models",
            "model_info",
            "instance_readiness",
            "submit_task",
            "task_status",
            "cancel_task",
        }
        assert required <= set(tools)

        submit = tools["submit_task"].input_schema
        properties = submit["properties"]
        required_submit = set(submit["required"])
        assert {
            "task_id",
            "instance_id",
            "model_id",
            "prompt",
            "output_mode",
            "timeout_seconds",
            "max_output_tokens",
        } <= required_submit
        assert {
            "json_schema",
            "reservation_id",
            "owner_credential",
            "allow_model_lifecycle_changes",
        } <= set(properties) - required_submit
        lifecycle = properties["allow_model_lifecycle_changes"]
        assert lifecycle["type"] == "boolean"
        assert lifecycle["default"] is True
        assert "allow_model_lifecycle_changes" not in required_submit

        configured = await session.call_tool("list_instances", {})
        assert json.loads(configured.content[0].text) == {"instances": []}

    assert offline_network_guard == []
    assert not guard_log.exists()
