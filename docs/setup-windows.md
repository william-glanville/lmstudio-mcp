# Windows setup

## Prerequisites

- Windows 10 or Windows 11.
- Visual Studio Code.
- Python 3.15.2 or compatible Python 3.15 interpreter.
- Internet access during the initial dependency installation.

LM Studio is not required for LM-00.

## Create and activate the virtual environment

Open PowerShell in the repository root and run:

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If `py -3.15` is not available, select a direct Python 3.15 executable and create the environment with that interpreter:

```powershell
& "C:\Python315\python.exe" -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Do not use activation or interpreter paths that modify the global user PATH.

## Install dependencies reproducibly

Install the verified lock set and project in editable mode:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
```

The resolved versions are recorded in `requirements.lock`. The dependency-management tool is pip.

## VS Code interpreter

Open the Command Palette and run `Python: Select Interpreter`. Choose:

```text
<repository-root>\.venv\Scripts\python.exe
```

Do not select a global `python`, a Windows Store alias, or an interpreter outside the repository. The MCP example uses `${workspaceFolder}\.venv\Scripts\python.exe`, so it does not embed a user-profile path.

## MCP configuration

The supported native workspace configuration is `.mcp.json`. VS Code also exposes the legacy `.vscode/mcp.json` format, but do not add duplicate registrations:

```json
{
  "mcpServers": {
    "lmstudio-mcp": {
      "type": "stdio",
      "command": "D:\\GitHub\\lmstudio-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "lmstudio_mcp.server"],
      "tools": ["*"]
    }
  }
}
```

Use the repository's approved interpreter and gateway module. Do not add `cwd`; registry resolution is relative to the installed gateway module and loads `config/instances.yaml` or falls back to `config/instances.example.yaml`.

MCP activation is client-specific. Do not restart VS Code or terminate gateway processes unless a separate gate explicitly authorizes that action.

## Run tests and lint

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check . --exclude .venv
.\.venv\Scripts\python.exe -m compileall -q src tests
```

The autouse pytest fixture blocks unmocked outbound sockets. Offline MCP subprocess tests use an empty synthetic registry and must not be used to infer live LM Studio readiness.

## Configure the instance example

Copy `config/instances.example.yaml` to `config/instances.yaml` only if local overrides are needed. `config/instances.yaml` is intentionally ignored by Git. Never commit credentials. Store secrets in environment variables and reference them with `credential_env`.

The example endpoint `http://127.0.0.1:1234` is illustrative. LM-00 does not scan for, connect to, or modify LM Studio.

## Operational safeguards

- LM Studio health and inventory are read-only gateway operations.
- Task execution is synchronous and process-local.
- `submit_task` can acquire and release a gateway-owned reservation.
- Use `allow_model_lifecycle_changes: false` when the selected model must already be loaded and task-initiated loading or unloading must be prohibited.
- Do not repeat or force-release uncertain reservations.
- Do not infer historical task or reservation state after a gateway restart.
- Live inference, model loading, model unloading, downloads and restarts require separate authorization.

## Common setup failures

- **No `py -3.15` command:** use an installed direct Python 3.15 executable, or install a supported interpreter separately.
- **Activation is blocked:** do not change global execution policy. Invoke the virtual-environment executables directly with `.\.venv\Scripts\python.exe`.
- **Wrong interpreter selected:** run `Python: Select Interpreter` and select `.venv\Scripts\python.exe`.
- **A dependency is missing:** restore the lock set with `.\.venv\Scripts\python.exe -m pip install -r requirements.lock`.
- **Import failures:** reinstall the package with `.\.venv\Scripts\python.exe -m pip install --no-deps -e .`.

## Environment recovery

Delete the project-local environment and recreate it:

```powershell
Remove-Item -Recurse -Force .venv
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
```
