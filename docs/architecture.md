# Architecture decisions
- Python MCP stdio gateway, separate from LM Studio HTTP APIs.
- GitHub Copilot orchestrates and chooses exact model/instance; gateway enforces policy and reports facts.
- Static allowlist registry in YAML; no network scanning or registry database.
- Native LM Studio REST for inventory/loading when supported; OpenAI-compatible API for inference where appropriate. Detect versions/capabilities per instance.
- One active task per instance by default. No automatic eviction or replacement.
- A local HTTP endpoint is acceptable for loopback only. Remote instances require approved TLS/authentication.
- Task state durability, cancellation semantics, and queued execution must be explicitly implemented and tested, not inferred from a synchronous HTTP call.
- Gates 00-06 are sequential, with human approval between them.
