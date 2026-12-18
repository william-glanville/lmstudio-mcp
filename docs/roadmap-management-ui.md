# Management interface roadmap

This document is a proposal only. No management backend or frontend is implemented.

## Proposed architecture

```text
Authenticated operator UI
        |
        v
Read-only/controlled management API
        |
        v
Existing MCP gateway shared service layer
        |
        v
LM Studio provider instances
```

Use a shared gateway service layer rather than a second reservation or lifecycle manager.

## Proposed backend

- Python/FastAPI.
- One shared gateway service module.
- Read-only endpoints before write operations.
- Existing reservation and lifecycle state, not a competing database.

## Proposed frontend

- React
- TypeScript
- Vite
- Material UI

## Proposed capabilities

Read-only first:

- Instance discovery
- Model inventory
- Health and readiness
- Reservation visibility
- Task status
- Failure diagnostics
- Audit history

Later, separately authorised:

- Instance configuration
- Lifecycle-policy configuration
- Administrative endpoint withdrawal and re-enablement
- Operator notifications

## Security architecture

Before write operations establish:

1. Authentication
2. Role-based authorisation
3. Privileged-operation boundaries
4. Audit logging
5. Secret handling
6. CSRF protection
7. Session security
8. API access controls
9. Network restrictions
10. Recovery and rollback

Windows authentication and future Entra ID support require separate deployment decisions.

## Delivery stages

1. Read-only management API
2. Read-only dashboard
3. Authentication and authorisation
4. Auditing
5. Controlled configuration changes
6. Endpoint withdrawal and re-enablement
7. Notifications and advanced operations

These stages are deferred and must not bypass the MCP gateway's resource controls.
