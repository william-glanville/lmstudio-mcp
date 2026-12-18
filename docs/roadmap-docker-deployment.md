# Docker deployment roadmap

This document is a design proposal only. It does not add Docker files or deploy containers.

## Proposed objective

Package the gateway and future management components while keeping inference-provider instances behind a controlled gateway boundary.

```text
Copilot/MCP client
      |
      v
MCP gateway container
      |
      v
Controlled provider network
      |
      v
LM Studio or compatible provider
```

## Design considerations

1. Containerised gateway
2. MCP transport strategy
3. Local stdio launcher versus authenticated HTTP MCP
4. Container networking
5. Provider endpoint reachability
6. Provider authentication
7. Configuration injection
8. Secret management
9. Persistent configuration
10. Process-local reservation limitations
11. Health checks
12. Logging
13. Resource limits
14. Restart behaviour
15. Configuration and container rollback
16. Windows and Linux host considerations

## Provider isolation

Docker alone does not hide provider endpoints. Isolation depends on network topology, firewall rules, container networking, provider binding addresses, authentication and routing policy.

## Provider compatibility

A future provider adapter should separate:

- Inference compatibility
- Inventory compatibility
- Lifecycle compatibility
- Authentication compatibility

OpenAI-compatible endpoints do not imply identical model-loading or unloading support.

## Proposed future directory structure

```text
deploy/
  gateway/
  management/
  compose/
  windows/
  linux/
```

This structure is proposed only and must not be interpreted as an existing deployment.
