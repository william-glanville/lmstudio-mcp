# Internal resource architecture

## 1. Architectural objectives

The intended architecture provides future, controlled access to authorised internal resources. It is not a general network scanner or administrative interface.

Supported provider concepts are local files, Windows network shares, SQL Server, SQL Server Reporting Services (SSRS) and internal HTTP APIs. LM-00.A implements none of these providers or connections.

## 2. Gateway separation

### LM Studio Inference Gateway

Responsibilities remain limited to configured instance discovery, model inventory, explicit model selection, guarded model loading, inference, and task monitoring. GitHub Copilot supplies model and instance choices.

### Internal Resource Gateway

The future resource gateway owns resource discovery, authorised reads and controlled writes, provider metadata, integrity verification and access auditing. It must not assume that a local model can access resources merely because the same process is running under a privileged identity.

The two gateways may share Python, MCP transport conventions and configuration documentation, but resource access must not depend on LM Studio availability or model state.

## 3. Resource-provider interfaces

Future providers should implement stable interfaces without sharing provider credentials or permissions:

- A provider identity and provider type.
- An enabled status.
- An endpoint or authorised root.
- Authentication and credential references.
- Explicitly allowed operations.
- Allowed and denied resource scopes.
- Audit policy.
- Provider capability metadata.

Anticipated provider types are local filesystem, Windows network share, SQL Server, SSRS and internal HTTP API. Provider dependencies must be introduced only when a separately approved gate requires them.

Recommended separation is:

- LM Studio inference implementation.
- Resource-provider interfaces.
- Authentication and authorisation.
- Audit logging.
- Configuration and policy validation.

Existing implementation files should remain in place until a future gate has a demonstrated need to move or split them.

## 4. Identity boundaries

The design distinguishes four identities and authorisations:

1. **Requesting agent identity:** the Copilot or MCP client requesting an operation.
2. **MCP gateway execution identity:** the Windows or service identity used to start and run the gateway.
3. **Target resource permissions:** permissions enforced by the target file, share or service.
4. **User approval:** explicit human approval for operations that require elevated trust or write access.

Successful MCP authentication does not grant resource access. Every operation requires resource-specific policy approval and must be checked against target-resource permissions.

Windows Integrated Authentication may be appropriate for local or internal resources. The gateway must not assume cloud or delegated agents can automatically reuse a Windows identity.

## 5. Authorisation model

Future access policy should support:

- Read-only permissions.
- Controlled write permissions.
- Resource-specific operations.
- Explicit allowed locations.
- Explicit denied locations.
- Audit records.
- Short-lived or revocable credentials where supported.

The gateway must not grant:

- Entire local disks.
- Arbitrary network shares.
- Operating-system credentials.
- Private keys.
- Unapproved databases.
- Unapproved internal services.

Access must follow an explicit allowlist. The gateway must not scan networks or infer permissions from network reachability.

## 6. Future filesystem operations

### Read operations

- List explicitly authorised directories.
- List explicitly authorised files.
- Read authorised files.
- Retrieve file metadata.
- Calculate file hashes.

### Write operations

- Create files.
- Apply controlled patches.
- Replace existing files.
- Create directories.

No filesystem operation is implemented by LM-00.A.

## 7. Write safeguards

Before a future existing-file replacement or patch, the implementation must require:

1. An authorised destination.
2. An explicit write permission.
3. The expected original content hash.
4. Concurrency protection.
5. Atomic replacement where the target supports it.
6. A recovery or backup capability.
7. Post-write verification.
8. An audit record containing the actor, operation, target and result.

Write failures must leave enough evidence to recover or determine whether the target changed. Broad overwrite behaviour is prohibited.

## 8. Local and cloud agent access

### GitHub Copilot running locally

A local VS Code client may use a locally configured stdio MCP gateway subject to operating-system permissions and explicit client approval. This does not make all local resources authorised.

### Cloud-hosted agents

Cloud-hosted agents require an authenticated, supported internal execution or MCP service. A local stdio configuration is not automatically reachable or authorised from a cloud environment.

Cloud execution must not receive an unrestricted Windows identity or credentials. The resource gateway must verify the requesting identity and operation against explicit policy.

### Microsoft 365 Copilot

Microsoft 365 Copilot access requires a supported connector or MCP integration and appropriate organisational permissions. The GitHub Copilot workspace configuration must not be presented as automatically available to Microsoft 365 Copilot.

## 9. Network security

Future provider access must use:

- Explicitly approved endpoints.
- TLS verification enabled.
- Approved authentication and credential references.
- No credential storage in repository files.
- No network scanning.
- No certificate-validation bypass.
- Resource and operation allowlists.

The existing LM Studio instance registry remains independent. Internal resource configuration must not add live endpoints or credentials.

## 10. Future implementation gates

- **RES-01: Read-only resource access:** authorised filesystem and network-share discovery and reading.
- **RES-02: Authentication and auditing:** establish identity handling, resource authorisation, access logging and recovery before enabling write operations.
- **RES-03: Controlled resource modification:** file creation, patching, replacement and verification, governed by RES-02 controls.
- **RES-04: Additional resource providers:** SQL Server, SSRS and internal HTTP APIs.
- **RES-05: Copilot client integration:** integration with supported local and cloud-hosted Copilot environments.

RES-01 read-only access must still enforce explicit resource allowlists and target-resource permissions. RES-02 controls must be verified before RES-03 write operations are enabled.

Each proposed gate requires separate approval. LM-00.A does not implement them.
