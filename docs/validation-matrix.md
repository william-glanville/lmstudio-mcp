# Validation matrix
| Gate | Minimum evidence | Live dependency |
|---|---|---|
| 00 | environment, pinned dependencies, import and tests | none |
| 01 | registry parsing, malformed entries, online/offline mocks, local health | local instance for live health |
| 02 | inventory state, duplicates, unknown capability mocks | local inventory |
| 03 | guarded load, already loaded, resource unknown, no eviction, concurrent load | installed model |
| 03B.R3 | idle/protected model eligibility, policy defaults, mocked unload/load switching, timeout recovery, duplicate operations, MCP tool discovery | none (live loading/unloading prohibited) |
| 03B.R3.F1 | independent unload/load failures, terminal reconciliation, recovery capacity, protected-model disappearance, concurrent switching | none (live loading/unloading prohibited) |
| 03B.R3.F2 | terminal versus uncertain failure evidence, instance-scoped recovery, continuation diagnostics, subsequent authorised requests | none (live loading/unloading prohibited) |
| 03B.V Revision 3 (ACCEPTED_WITH_LIMITATIONS) | live MCP switching, idle Phi eligibility and gateway unload, Nemotron readiness, reservation release, 99 regression tests | local-primary; resources OPERATOR_PROVISIONED_UNVERIFIED; exclusivity administrator-declared |
| 04 (offline implementation) | mocked bounded inference API, explicit selection, timeout, JSON Schema, task lifecycle, ownership, failure isolation and MCP protocol | none; live inference NOT RUN |
| 05 | Skill invokes tools, model selection, independent review | VS Code Copilot |
| 06 | concurrency, recovery, observability, multi-instance mock and real smoke | local instance |

Always report tests as PASS, FAIL, BLOCKED or NOT RUN with actual evidence. Do not equate offline tests with real end-to-end validation.
