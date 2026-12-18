# Skill packaging

LM-07 packages the accepted `lmstudio-local-delegation` Skill without installing or activating it.

## Purpose and scope

The package contains only `SKILL.md`. It does not include the MCP gateway, model configuration, credentials, logs or runtime state.

Packaging does not:

- Modify the accepted or workspace Skill.
- Start LM Studio.
- Execute inference.
- Load or unload models.
- Acquire or release reservations.
- Install or activate the package.
- Publish externally.

## Supported environment

Use the repository virtual environment. The accepted project baseline is Python 3.15; LM-07 was validated with Python 3.15.2 and MCP SDK 2.3.0. Compatibility with Python 3.12 or other versions is not required by this gate.

## Build

Run from any current directory:

```powershell
D:\GitHub\lmstudio-mcp\.venv\Scripts\python.exe D:\GitHub\lmstudio-mcp\scripts\build-skill-package.py
```

Or use repository-relative paths:

```powershell
.\.venv\Scripts\python.exe scripts\build-skill-package.py
```

The default output is `dist/releases/lmstudio-local-delegation-r1/`.

An explicit repository-relative or absolute output directory is supported:

```powershell
.\.venv\Scripts\python.exe scripts\build-skill-package.py --output-dir dist
```

An existing release directory is never overwritten. Rebuild validation requires a new approved release identifier:

```powershell
.\.venv\Scripts\python.exe scripts\build-skill-package.py --output-dir dist --release-id lmstudio-local-delegation-r2
```

## Validation-only mode

If exactly one release exists:

```powershell
.\.venv\Scripts\python.exe scripts\build-skill-package.py --validate-only
```

For multiple releases, select explicitly:

```powershell
.\.venv\Scripts\python.exe scripts\build-skill-package.py --validate-only --release-id lmstudio-local-delegation-r1
```

Validation-only creates disposable temporary extraction files and does not rebuild or modify source, baseline, allowlist or published artifacts.

## CLI help and exit codes

```powershell
.\.venv\Scripts\python.exe scripts\build-skill-package.py --help
```

Exit codes are:

- `0`: success
- `1`: generic packaging error
- `2`: invalid allowlist
- `3`: source baseline mismatch
- `4`: unsafe package content
- `5`: archive construction failure
- `6`: reproducibility failure
- `7`: manifest mismatch
- `8`: checksum mismatch
- `9`: extraction failure
- `10`: publication failure

## Source baseline and allowlist

`packaging/skill-source-baseline.json` records approved source bytes. It is not updated automatically.

`packaging/skill-package-allowlist.json` identifies permitted package files. Only `SKILL.md` is allowlisted.

If a source file changes, builds fail with source-baseline mismatch. Updating the baseline requires separate source acceptance; ordinary builds must not approve new bytes.

## Release contents

Each release directory contains:

- `lmstudio-local-delegation.zip`
- `lmstudio-local-delegation.manifest.json`
- `lmstudio-local-delegation.sha256`
- `lmstudio-local-delegation-validation.md`

The ZIP is deterministic: it uses normalized `/` paths, the fixed timestamp `1980-01-01 00:00:00`, Deflate level 9, stable permissions and lexicographic entry ordering.

Existing releases are immutable and preserved. R6.1 uses `lmstudio-local-delegation-r3` as the corrected script release; previously accepted r1 and r2 releases remain under `dist/releases/` and are not replaced or rebuilt.

## Repeatability

The script independently builds two archives from one verified staging snapshot and compares sizes and SHA-256 values.

A subsequent clean build must target a disposable output location and compare only the ZIP SHA-256 against the published package. It must not overwrite the original release.

## Installation

LM-07 does not install or activate the ZIP.

For an intended VS Code workspace target, the separately approved operator may copy the accepted `SKILL.md` to a supported workspace Skill location, preserve relative structure and verify discovery through the supported Copilot interface.

Do not modify user-level configuration during LM-07.

## Removal and rollback

Restore a previous accepted release by preserving it under `dist/releases/`. No stable `dist/current` pointer is created.

Removing a published release requires separately approved operator cleanup. No script action is provided for deleting prior releases.
