# LM Studio Multi-Instance MCP Gateway

**Status:** LM-00 environment setup and LM-00.A architecture preparation reported complete. LM Studio connectivity, model management and inference remain unimplemented; runtime verification is pending LM-01.

## Architecture
Python 3.12+, official MCP Python SDK (stdio), HTTPX for LM Studio APIs, Pydantic for validation, pytest for tests. One configured local instance first; additional allowlisted network instances later. GitHub Copilot chooses both instance and model; gateway validates and executes without silent substitution.

## Workflow
1. Open this folder in VS Code. Read `AGENTS.md`.
2. Submit `prompts/00-project-setup.md` to GitHub Copilot Agent.
3. Review the LM-00 handback, then submit `prompts/00A-internal-resource-provisioning.md` for the LM-00.A architecture-only gate.
4. Review the LM-00.A handback, then submit `prompts/01-instance-registry.md` only after separate approval.
5. Continue sequentially through `prompts/06-operational-validation.md`, approving each gate independently.
6. `prompts/07-skill-package.md` describes the reusable delegation Skill handback and packaging after LM-05.

## Initial setup (after Gate 00)
Use a Python 3.12 virtual environment, install the project in editable mode with test dependencies, and run pytest. Gate 00 owns dependency selection and lock/pinning. Do not assume this scaffold is executable before Gate 00.

## Configuration
See `config/instances.example.yaml`. Never commit real tokens or secrets. For remote instances, use approved TLS and authentication; do not bypass certificate verification. Do not network scan.

## LM-01 instance registry

LM-01 provides Pydantic validation and loading of an explicit instance allowlist, read-only HTTP health checks and two MCP stdio tools:

- `list_instances`: lists configured instances without network access.
- `instance_health`: checks only one explicitly configured and enabled instance.

The health adapter does not load or unload models and does not infer or scan endpoints. MCP tool discovery and live health remain separate from offline tests.

## Internal resource access

The project is being prepared for a future, separately authorised Internal Resource Gateway. That gateway will use explicit provider configuration and permissions for approved local files, network shares, internal databases and services. LM-00.A is architecture-only: no resource provider, filesystem tool, network client or database connection is implemented, and this capability does not depend on a local model.

See `docs/internal-resource-architecture.md` for the proposed separation, identity boundaries, write safeguards and future gate sequence.

## Acceptance
Distinguish STATIC, XML/XSD, MOCK, LIVE CONNECTION, LIVE INFERENCE and USER-VERIFIED tests. `PASS_WITH_LIMITATIONS` is not equivalent to end-to-end PASS.
