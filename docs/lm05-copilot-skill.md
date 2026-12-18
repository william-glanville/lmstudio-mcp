# LM-05 Copilot Skill

## Repository source

The source Skill is at [skills/lmstudio-local-delegation/SKILL.md](../skills/lmstudio-local-delegation/SKILL.md).

LM-05 creates repository source only. It does not install, publish or invoke the Skill.

## Supported Skill format

The source uses YAML frontmatter with:

- `name`
- `description`

The installed MCP SDK remains independent from the Skill format. Inspect published MCP tools using `tool.input_schema`; the serialized protocol field is `inputSchema`.

## Installation conventions

The repository source can be inspected directly but is not evidence of global installation or automatic discovery.

The available VS Code/Copilot environment has not verified a workspace or user-scope auto-discovery convention for this repository-created source directory. Before separate LM-05.V authorization:

1. Use the installed Copilot/VS Code documentation or supported Skill management interface.
2. Copy or reference the repository source only through an explicit supported location.
3. Verify discovery with a static or user-visible Skill list.
4. Do not modify user settings or global skill directories during repository development.

Do not infer that `skills/lmstudio-local-delegation/` is discoverable just because it exists in the repository.

## MCP startup

The gateway uses stdio:

```text
.venv\Scripts\python.exe -m lmstudio_mcp.server
```

The MCP client must discover tools and use the published JSON schemas. Do not launch the isolated test subprocess for live delegation.

## Invocation procedure

Before local delegation:

1. Establish task and data authorisation.
2. Discover configured instances and model inventory.
3. Select an exact instance and model.
4. Inspect health and readiness.
5. Prepare bounded text or JSON input.
6. Call `submit_task` with a unique task ID.
7. Inspect the returned task state and use `task_status` only for recorded status.
8. Validate output semantically and independently.

Prefer gateway-managed reservations through `submit_task`. Use `allow_model_lifecycle_changes=false` only when the task must use an already-loaded model.

## Removal and rollback

LM-05 creates no installation. Remove source changes through repository change control. Do not delete pre-existing work. Actual installation removal, when separately performed, must use the Copilot/VS Code supported Skill management mechanism.

## Compatibility

- Validated environment: Python 3.15.2.
- MCP SDK: 2.3.0.
- VS Code: 1.150.0.
- VS Code build: c1c08d4bc39acf595a956a93846b9cd257d466af.
- Python 3.12 compatibility remains unverified because the gate did not install or test that interpreter.
- Workspace/user-scope Copilot Skill auto-discovery is NOT VERIFIED.
- Actual Copilot Skill invocation is NOT VERIFIED.
