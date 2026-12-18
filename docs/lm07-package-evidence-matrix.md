# LM-07 Package Evidence Matrix

This matrix covers the mandatory packaging categories. It does not replace the package manifest or acceptance records.

| Requirement ID | Evidence | Method | Result | Classification | Limitation |
|---|---|---|---|---|---|
| S01-S11 | `docs/LM-05-Acceptance.md`, `docs/LM-06-Acceptance.md`, source/workspace SHA-256 comparison | Static and source inspection | PASS | HISTORICAL_LIVE | LM-05.V historical HTTP count remains an accepted limitation. |
| B01-B21 | `packaging/skill-source-baseline.json`, `packaging/skill-package-allowlist.json`, `scripts/build-skill-package.py` | Baseline, allowlist and CLI validation under Python 3.15.2 | PASS | STATIC / PACKAGE | Python 3.15 baseline; other Python versions not verified. |
| MCP01-MCP08 | `tests/test_mcp_protocol.py`, `tests/test_skill.py`, isolated MCP subprocess | Offline MCP protocol discovery | PASS | MOCK | Existing live skill invocation remains previously verified only. |
| SEC01-SEC09 | Allowlist, path normalization, symlink checks, credential-pattern checks | Scripted and review-based inspection | PASS | SECURITY | Automated secret scanning cannot detect every possible secret. |
| ARC01-ARC13 | Independent Build A/B, extraction, manifest, checksum and clean rebuild | Deterministic package validation | PASS | PACKAGE | External metadata is not byte-for-byte part of the archive reproducibility claim. |
| NEG01-NEG15 | `tests/test_skill_package.py`, duplicate-release test | Negative and failure-preservation tests | PASS | MOCK / SECURITY | Tests cover representative packaging failure classes. |
| DOC01-DOC09 | `docs/skill-packaging.md`, `docs/setup-windows.md` | Documentation review | PASS | STATIC | User-scope and Copilot CLI installation are unverified. |
| PY315-01 | Python 3.15.2 full pytest: 182 passed; Ruff: PASS; compileall: PASS | Current Python 3.15.2 execution | PASS | MOCK | Python 3.12 and other Python versions are not required or tested. |
| REG01-REG08 | Full pytest: 182 passed; Ruff: PASS; compileall: PASS; scoped LM-07 diff: PASS | Offline repository validation | PASS | MOCK | Repository-wide diff may retain unrelated pre-existing whitespace. |

## State

- Source provenance: HISTORICALLY_VERIFIED.
- Source baseline: ESTABLISHED.
- Package: BUILT AND VALIDATED.
- Release: CANDIDATE (`lmstudio-local-delegation-r3`).
- Historical releases: r1 and r2 preserved unchanged.
- Installation: PENDING APPROVAL.
- External publication: NOT RUN.
