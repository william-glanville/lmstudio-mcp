# Agent operating rules
- Read the requested gate prompt and this file first. Do not execute subsequent gates without explicit user approval.
- Inspect current files and git status before edits. Preserve unrelated work; do not commit, push, publish or modify external systems without authorisation.
- Keep this project independent of EPICS, Sales and SSRS repositories. Do not add database dependencies.
- GitHub Copilot owns model/instance selection. MCP tools expose facts, validate explicit selections and never silently reroute.
- Auto-load installed models only when enabled, supported, safe for active work and resources are sufficiently established. Never auto-evict. When safety cannot be established, return BLOCKED with evidence.
- Start with stdio MCP, Python 3.12, official MCP SDK, HTTPX, Pydantic, pytest. Verify installed versions and current LM Studio API before implementation.
- No arbitrary shell, filesystem writes, network scans or repository mutations exposed to delegated local models.
- Inference tools must not be granted unrestricted internal resource access. Internal-resource capabilities require a separate, explicitly authorised gateway and resource-specific permissions.
- Provide complete code, tests, changed-file list, actual test output and status: PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL. Label unrun tests NOT RUN.
