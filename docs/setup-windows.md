# Windows setup

## Prerequisites

- Windows 10 or Windows 11.
- Visual Studio Code.
- Python 3.12 or newer. Python 3.13 or newer is recommended for the supported package set.
- Internet access during the initial dependency installation.

LM Studio is not required for LM-00.

## Create and activate the virtual environment

Open PowerShell in the repository root and run:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If Python 3.13 is not available, select a direct Python 3.12+ executable and create the environment with that interpreter:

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

For this repository, copy `.vscode/mcp.example.json` to `.vscode/mcp.json`. VS Code also exposes a user-level MCP configuration through the Command Palette entry `MCP: Open User Configuration`. Keep the stdio command in either location:

```json
{
  "servers": {
    "lmstudio-gateway": {
      "type": "stdio",
      "command": "${workspaceFolder}\\.venv\\Scripts\\python.exe",
      "args": ["-m", "lmstudio_mcp.server"]
    }
  }
}
```

The placeholder entry point intentionally exits with a Gate 01-not-implemented message. LM-00 does not establish MCP tool discovery or LM Studio connectivity.

## Run tests and lint

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check . --exclude .venv
.\.venv\Scripts\python.exe -m compileall -q src tests
```

## Configure the instance example

Copy `config/instances.example.yaml` to `config/instances.yaml` only if local overrides are needed. `config/instances.yaml` is intentionally ignored by Git. Never commit credentials. Store secrets in environment variables and reference them with `credential_env`.

The example endpoint `http://127.0.0.1:1234` is illustrative. LM-00 does not scan for, connect to, or modify LM Studio.

## Common setup failures

- **No `py -3.13` command:** use an installed direct Python 3.12+ executable, or install a supported interpreter separately.
- **Activation is blocked:** do not change global execution policy. Invoke the virtual-environment executables directly with `.\.venv\Scripts\python.exe`.
- **Wrong interpreter selected:** run `Python: Select Interpreter` and select `.venv\Scripts\python.exe`.
- **A dependency is missing:** restore the lock set with `.\.venv\Scripts\python.exe -m pip install -r requirements.lock`.
- **Import failures:** reinstall the package with `.\.venv\Scripts\python.exe -m pip install --no-deps -e .`.

## Environment recovery

Delete the project-local environment and recreate it:

```powershell
Remove-Item -Recurse -Force .venv
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
```
