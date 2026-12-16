# GATE LM-05: GitHub Copilot delegation Skill

Implement **LM-05 only** after LM-04 approval. Inspect tool schemas, actual runtime behaviour and existing `skills/lmstudio-local-delegation/SKILL.md`.

## Deliver
- Complete GitHub Copilot Skill in `skills/lmstudio-local-delegation`, with correct triggering description and explicit MCP tool use.
- GitHub Copilot selects model and instance based on task requirements, observed capabilities, context, load state, workload and data classification. MCP server validates, not ranks or silently substitutes.
- Approved automatic loading only through safeguarded tool; no auto-eviction. Returned local-model claims require independent review and validation.
- Include bounded task examples: read-only SQL review, SSRS RDL inspection, FastAPI test-case generation. Do not treat model review as actual database, Report Builder or test execution.
- Provide VS Code configuration/install documentation and test Skill invocation against MCP tools if environment permits; label user interaction NOT RUN otherwise.

## Constraints
Do not modify unrelated skills or install/publish globally without approval. No LM-06 without approval.

## Handback
Skill files, triggers, example outcomes, tests, limitations and next-gate request.
