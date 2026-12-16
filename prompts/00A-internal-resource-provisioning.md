# LM-00.A: Internal Resource Access Architecture Preparation

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-00.A  
**Status:** Architecture preparation only  
**Prerequisite:** LM-00 completed and reviewed  
**Next gate:** LM-01, requiring separate approval

## 1. Objective

Extend the LM Studio MCP project's architecture and documentation to accommodate future access to internal network resources.

The intended architecture must eventually support authorised AI agents accessing internal files and services through controlled MCP tools.

Potential resources include:

- Local Windows files.
- Windows network shares.
- Internal SQL Server instances.
- SQL Server Reporting Services.
- Internal HTTP APIs.

**This gate authorises architectural preparation only.**

Do not implement filesystem access, network resource discovery, database connections or file modification tools.

## 2. Preserve LM-00

Before making changes:

1. Read `AGENTS.md`.
2. Read the LM-00 implementation handback.
3. Inspect the current repository.
4. Record Git status.
5. Inspect existing architecture documentation.
6. Identify any architectural decisions already implemented.

Preserve:

- Python 3.12+.
- Official Python MCP SDK.
- stdio transport.
- Existing virtual environment.
- Dependency lockfile.
- Existing MCP configuration.
- Existing tests.
- Existing LM Studio configuration.

Do not recreate the project.

Do not replace validated LM-00 components.

## 3. Architectural separation

Maintain two logically independent capabilities.

### LM Studio Inference Gateway

Responsible for:

- LM Studio instance discovery.
- Model inventory.
- Model selection supplied by GitHub Copilot.
- Model loading.
- Inference.
- Task monitoring.

### Internal Resource Gateway

Future capability responsible for:

- Resource discovery.
- Authorised file reading.
- Controlled file creation.
- Controlled file modification.
- Resource metadata.
- Integrity verification.
- Access auditing.

The two gateways may share common infrastructure and configuration conventions.

However, resource access must not depend on a particular LM Studio model.

A local model must not automatically inherit the filesystem or network permissions of the gateway.

## 4. Future resource providers

Design for independently configurable resource providers.

Anticipated provider types:

1. Local filesystem.
2. Windows network shares.
3. SQL Server.
4. SSRS.
5. Internal HTTP APIs.

These are future extension points.

Do not implement provider connections during LM-00.A.

Do not introduce dependencies for unused providers.

## 5. Identity and authorisation

Document a future authorisation model that distinguishes:

- Requesting agent identity.
- MCP gateway execution identity.
- Target resource permissions.
- User approval.
- Operation authorisation.

The gateway must not assume that authentication to an MCP server automatically grants unrestricted access to its underlying resources.

Future resource access must use explicit permissions.

### Windows authentication

Design for Windows Integrated Authentication where appropriate.

Do not implement identity delegation during this gate.

Do not assume that a cloud-hosted agent can automatically delegate a Windows identity to an internal service.

### Resource permissions

Future access must support:

- Read-only permissions.
- Controlled write permissions.
- Resource-specific restrictions.
- Explicitly configured allowed locations.
- Denied locations.
- Audit records.

Do not introduce broad administrative permissions.

## 6. Future filesystem operations

Document the anticipated operations.

### Read operations

- List authorised directories.
- List authorised files.
- Read authorised files.
- Retrieve file metadata.
- Calculate file hashes.

### Write operations

- Create files.
- Apply controlled patches.
- Replace existing files.
- Create directories.

Write operations must eventually require:

1. An authorised destination.
2. An explicit write permission.
3. An expected original hash for existing files.
4. Concurrency protection.
5. Atomic replacement where supported.
6. Recovery or backup capability.
7. Post-write verification.
8. An audit record.

Do not implement these operations now.

## 7. Resource access boundaries

The future resource gateway must not provide unrestricted access to:

- Entire local disks.
- Arbitrary network shares.
- Operating-system credentials.
- Private keys.
- Unapproved databases.
- Unapproved internal services.

Access must be restricted to explicitly configured resources.

Do not automatically scan the network.

Do not infer permissions from network reachability.

## 8. Local versus cloud-hosted agents

Document the distinction between:

### GitHub Copilot running locally

May use a locally configured MCP gateway subject to operating-system permissions and client authorisation.

### Cloud-hosted agents

Require a supported, authenticated connection to an internal execution service.

A local stdio MCP configuration must not be presented as automatically accessible to cloud-hosted agents.

### Microsoft 365 Copilot

Future access requires a supported connector or MCP integration and the appropriate organisational permissions.

Do not assume that a GitHub Copilot MCP configuration is automatically available to Microsoft 365 Copilot.

## 9. Configuration architecture

Extend the architectural design to accommodate future resource configuration.

Anticipated information includes:

- Resource provider ID.
- Provider type.
- Endpoint or root location.
- Enabled status.
- Authentication configuration.
- Credential reference.
- Allowed operations.
- Allowed resource scope.
- Audit policy.

Do not add live resource endpoints.

Do not add credentials.

Do not create a database.

Keep the existing LM Studio instance registry unchanged unless a documented architectural conflict requires a change.

## 10. Project organisation

Recommend a maintainable structure for future resource providers.

Prefer separation between:

- LM Studio inference implementation.
- Resource-provider interfaces.
- Authentication and authorisation.
- Audit logging.
- Configuration.

Do not move existing implementation files unnecessarily.

Do not create empty implementation modules solely to represent future features.

Documentation-only changes are preferred for LM-00.A.

## 11. Documentation deliverables

Create or update:

`docs/internal-resource-architecture.md`

Document:

1. Architectural objectives.
2. Gateway separation.
3. Resource-provider interfaces.
4. Identity boundaries.
5. Authorisation model.
6. Future filesystem operations.
7. Write safeguards.
8. Local versus cloud agent access.
9. Network security.
10. Future implementation gates.

Update:

`docs/architecture.md`

Add references to the future Internal Resource Gateway.

Update:

`README.md`

Briefly describe the planned capability and its current implementation status.

Update:

`AGENTS.md`

Record the architectural boundary:

**Inference tools must not be granted unrestricted internal resource access.**

## 12. Future implementation gates

Document these proposed gates without implementing them.

### RES-01: Read-only resource access

Filesystem and authorised network-share discovery and reading.

### RES-02: Controlled resource modification

File creation, patching, replacement and verification.

### RES-03: Authentication and auditing

Identity handling, resource authorisation, access logging and recovery.

### RES-04: Additional resource providers

SQL Server, SSRS and internal HTTP APIs.

### RES-05: Copilot client integration

Integration with supported local and cloud-hosted Copilot environments.

These are proposals requiring future approval.

## 13. Validation

Verify:

1. LM-00 functionality remains unchanged.
2. Existing tests still pass.
3. Dependency lockfile remains unchanged.
4. No resource-access tools were implemented.
5. No network connections were introduced.
6. No credentials were introduced.
7. No database objects were created.
8. No existing project behaviour was removed.
9. Documentation is internally consistent.
10. Future implementation boundaries are explicit.

Execute existing tests where available.

Do not report unexecuted tests as PASS.

## 14. Restrictions

Do not:

- Implement filesystem tools.
- Read or modify internal network files.
- Connect to SQL Server.
- Connect to SSRS.
- Implement internal HTTP clients.
- Introduce network scanning.
- Change authentication settings.
- Modify Windows permissions.
- Install additional dependencies.
- Modify existing MCP tool contracts.
- Implement LM-01 or later gates.
- Commit or push.

Stop if an architectural change requires modifying validated LM-00 functionality.

Request approval before such changes.

## 15. Required handback

### A. Verdict

PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL

### B. Files changed

Exact paths.

### C. Architecture

Summarise:

- Inference gateway responsibilities.
- Resource gateway responsibilities.
- Shared infrastructure.
- Identity boundaries.
- Security controls.

### D. Validation

Provide actual test results.

### E. Deferred functionality

Explicitly identify all resource-access functionality not implemented.

### F. Next action

Confirm whether LM-01 can proceed without modification.

Do not automatically begin LM-01.

## 16. Completion criteria

LM-00.A is complete when:

1. Internal resource access is represented in the architecture.
2. Inference and resource access remain logically separated.
3. Identity and authorisation boundaries are documented.
4. Future filesystem write safeguards are documented.
5. Local and cloud-hosted agent limitations are documented.
6. Future RES gates are identified.
7. Existing LM-00 functionality is preserved.
8. Existing tests pass.
9. No resource-access implementation occurs.
10. No unauthorised changes occur.

### Expected outcome

**LM-00.A ARCHITECTURE PREPARATION: COMPLETE**

**LM-00 FUNCTIONALITY: PRESERVED**

**INTERNAL RESOURCE ACCESS: DESIGN ONLY**

**FILESYSTEM OPERATIONS: NOT IMPLEMENTED**

**NETWORK RESOURCE ACCESS: NOT IMPLEMENTED**

**LM-01: READY FOR SEPARATE AUTHORISATION**

END OF LM-00.A.