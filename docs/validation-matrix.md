# Validation matrix
| Gate | Minimum evidence | Live dependency |
|---|---|---|
| 00 | environment, pinned dependencies, import and tests | none |
| 01 | registry parsing, malformed entries, online/offline mocks, local health | local instance for live health |
| 02 | inventory state, duplicates, unknown capability mocks | local inventory |
| 03 | guarded load, already loaded, resource unknown, no eviction, concurrent load | installed model |
| 04 | explicit selection, timeout, JSON schema, task lifecycle, error contracts | local inference |
| 05 | Skill invokes tools, model selection, independent review | VS Code Copilot |
| 06 | concurrency, recovery, observability, multi-instance mock and real smoke | local instance |

Always report tests as PASS, FAIL, BLOCKED or NOT RUN with actual evidence. Do not equate offline tests with real end-to-end validation.
