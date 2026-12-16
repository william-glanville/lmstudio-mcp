# LM-01.V: Live Connectivity and MCP Integration Verification

## Objective

Complete the outstanding LM-01 operational validation now that LM Studio has been started.

This is a **verification-only gate**.

Do not modify implementation files unless a genuine defect is identified. Report the defect and proposed correction before making changes.

## 1. Preflight

1. Read `AGENTS.md`.
2. Inspect the LM-01 implementation.
3. Record Git status.
4. Confirm the project virtual environment.
5. Confirm the installed MCP SDK version.
6. Confirm LM Studio's local API server is running.

Use the configured instance:

`local-primary`

Expected endpoint:

`http://127.0.0.1:1234`

Do not assume the server is reachable merely because the LM Studio application is open.

## 2. Live connectivity

Test the configured health endpoint:

`http://127.0.0.1:1234/api/v0/models`

Verify:

- TCP connection succeeds.
- HTTP response is successful.
- Response contains valid JSON.
- Response matches the expected LM Studio API structure.
- No authentication error occurs.
- No TLS or proxy issue interferes.

If the endpoint is unavailable, inspect the actual LM Studio API configuration before concluding that the implementation is defective.

Do not change LM Studio settings automatically.

## 3. Registry validation

Invoke `list_instances`.

Verify:

- `local-primary` is returned.
- Instance ID is correct.
- Endpoint is correct.
- Enabled status is correct.
- No credentials are exposed.
- No unconfigured instances are discovered.

## 4. Health validation

Invoke `instance_health` for `local-primary`.

Expected:

**ONLINE**

Verify that the result accurately represents the live endpoint.

Also test an unknown instance ID.

Expected structured error:

`INSTANCE_NOT_FOUND`

## 5. MCP stdio integration

Launch the MCP server through the project's supported stdio configuration.

Use the project virtual-environment Python interpreter.

Verify:

1. MCP server starts successfully.
2. MCP client initialisation succeeds.
3. `list_instances` is discoverable.
4. `instance_health` is discoverable.
5. Both tools can be invoked through the MCP protocol.
6. Tool responses are correctly structured.
7. No diagnostic output corrupts stdout protocol messages.

Where available, also verify tool discovery and invocation through GitHub Copilot Agent mode in VS Code.

Distinguish direct Python calls from actual MCP client calls.

## 6. Regression tests

Run:

- Complete pytest suite.
- Ruff.
- Python compilation.

Record actual results.

Do not claim tests passed unless executed.

## 7. Restrictions

Do not:

- Load models.
- Unload models.
- Download models.
- Execute inference.
- Modify databases.
- Access internal resource providers.
- Implement LM-02.
- Modify unrelated files.
- Commit or push.

## 8. Required handback

Report:

### A. Verdict

PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL

### B. Live LM Studio

- API endpoint.
- HTTP status.
- Response validation.
- Health classification.

### C. MCP integration

- Server startup.
- Tool discovery.
- Tool invocation.
- Response validation.
- GitHub Copilot integration, if tested.

### D. Regression tests

- Pytest results.
- Ruff results.
- Compilation results.

### E. Files changed

Identify any changes. Expected: none.

### F. Remaining limitations

Clearly identify unexecuted tests.

### G. Next action

If all required LM-01 validation succeeds, recommend LM-01 acceptance and request separate approval for LM-02.

Do not begin LM-02 automatically.

END OF LM-01.V.