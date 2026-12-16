# LM Studio Multi-Instance MCP Gateway

**Status:** project scaffold only. No live integration is implemented or verified.

## Architecture
Python 3.12+, official MCP Python SDK (stdio), HTTPX for LM Studio APIs, Pydantic for validation, pytest for tests. One configured local instance first; additional allowlisted network instances later. GitHub Copilot chooses both instance and model; gateway validates and executes without silent substitution.

## Workflow
1. Open this folder in VS Code. Read `AGENTS.md`.
2. Submit `prompts/00-project-setup.md` to GitHub Copilot Agent.
3. Review its handback, then submit `prompts/01-instance-registry.md` only after approval.
4. Continue sequentially through `prompts/06-operational-validation.md`, approving each gate independently.
5. `prompts/07-skill-package.md` describes the reusable delegation Skill handback and packaging after LM-05.

## Initial setup (after Gate 00)
Use a Python 3.12 virtual environment, install the project in editable mode with test dependencies, and run pytest. Gate 00 owns dependency selection and lock/pinning. Do not assume this scaffold is executable before Gate 00.

## Configuration
See `config/instances.example.yaml`. Never commit real tokens or secrets. For remote instances, use approved TLS and authentication; do not bypass certificate verification. Do not network scan.

## Acceptance
Distinguish STATIC, XML/XSD, MOCK, LIVE CONNECTION, LIVE INFERENCE and USER-VERIFIED tests. `PASS_WITH_LIMITATIONS` is not equivalent to end-to-end PASS.
