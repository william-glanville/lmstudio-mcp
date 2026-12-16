# GATE LM-00: Project setup and preflight

You are GitHub Copilot Agent implementing **only LM-00** in this standalone Python MCP gateway repository. Read `AGENTS.md`, `README.md`, `docs/architecture.md`, and inspect every scaffold file. Inspect git status and preserve unrelated work. Do not implement LM-01+ or contact remote hosts.

## Tasks
1. Verify Windows environment, Python >=3.12, VS Code, LM Studio installation/version if accessible, and local API availability without changing LM Studio state. Record actual results; do not assume installed versions.
2. Verify current official MCP Python SDK and LM Studio APIs against available documentation. Choose and pin compatible dependencies with a reproducible install procedure; do not fabricate version numbers.
3. Finish package entrypoint, lint/test configuration, developer commands and packaging metadata. Keep the server non-operational until LM-01 rather than claim working inference.
4. Provide `docs/setup-windows.md`, a VS Code MCP example with explicit Python interpreter path guidance, and safe example configuration. Never embed credentials.
5. Add tests for package import and configuration examples. Run actual tests and report output.

## Stop conditions
Stop if a dependency cannot be installed or required version cannot be confirmed; report BLOCKED, not PASS. No commits, pushes, model loading, database changes or publication.

## Handback
Files changed; environment facts; pinned dependencies; exact commands and test output; PASS/PASS_WITH_LIMITATIONS/BLOCKED/FAIL; NOT RUN checks; request approval for LM-01.
