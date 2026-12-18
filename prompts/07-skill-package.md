# LM-07 Revision 3: GitHub Copilot Skill Packaging, Integrity and Release Readiness

**Project:** LM Studio Multi-Instance MCP Gateway  
**Gate:** LM-07  
**Revision:** 3  
**Type:** Final Skill packaging, integrity verification and release-readiness assessment  
**Repository:** `D:\GitHub\lmstudio-mcp`  
**Skill source:** `skills/lmstudio-local-delegation/`  
**Distribution directory:** `dist/`  
**Environment:** Windows / VS Code / GitHub Copilot Agent  
**MCP transport:** stdio  

**Prerequisites:**
- LM-05 offline Skill implementation accepted.
- LM-06 offline operational acceptance completed.
- LM-05.V and LM-06.V dispositions established.
- Accepted Skill source identifiable.

**Live inference:** NOT AUTHORISED  
**Live model loading/unloading:** NOT AUTHORISED  
**Live Skill invocation:** NOT AUTHORISED  
**Skill installation:** NOT AUTHORISED  
**Publication:** NOT AUTHORISED  
**Production gateway changes:** NOT AUTHORISED  

**Next action:** Separate package acceptance, release approval and installation authorisation.

---

# 0. Objective

Prepare the accepted GitHub Copilot local-model delegation Skill for reproducible distribution.

LM-07 must:

1. Establish the accepted Skill source.
2. Verify the source-file inventory.
3. Confirm Skill-format compatibility.
4. Verify referenced MCP tool contracts.
5. Preserve delegation and security boundaries.
6. Establish an explicit packaging allowlist.
7. Create a portable distribution archive.
8. Produce an external package manifest.
9. Calculate file-level SHA-256 hashes.
10. Calculate the final archive SHA-256.
11. Verify archive extraction and contents.
12. Verify deterministic package reproducibility.
13. Document installation and rollback.
14. Assess operational release readiness separately from package integrity.
15. Produce an evidence-based final handback.

**LM-07 is a packaging gate, not an implementation gate.**

Do not redesign the Skill, MCP gateway or deployment architecture.

---

# 1. Authoritative Operating Principles

Preserve the accepted architecture.

## GitHub Copilot

Responsible for:

- Delegation suitability.
- Data authorisation.
- Model and instance selection.
- Task preparation.
- Result review.
- Independent verification.
- Final communication.

## MCP gateway

Responsible for:

- Instance and model discovery.
- Health and readiness.
- Reservations.
- Capacity.
- Model residency.
- Managed model loading.
- Managed idle eviction.
- Protected workload enforcement.
- Task execution.
- Structured-output validation.
- Failure reporting.

## Operator

Responsible for:

- Model provisioning.
- Instance configuration.
- Runtime maintenance.
- Administrative intervention.

The Skill must not transfer these responsibilities between components.

## Non-showstopper principle

A packaging limitation must not unnecessarily prevent independent safe packaging work.

However:

- Unaccepted source cannot receive final package acceptance.
- Mandatory security failures cannot be waived.
- Missing operational verification cannot be represented as completed.
- Package validation does not authorise installation.

---

# 2. Prerequisite and Gate Assessment

Before packaging, establish the status of:

1. LM-05 offline implementation.
2. LM-05.V actual GitHub Copilot invocation.
3. LM-06 offline operational acceptance.
4. LM-06.V operational verification.
5. Accepted Skill source.
6. Outstanding mandatory safety defects.

## 2.1 LM-05 acceptance

LM-05 offline implementation acceptance is mandatory.

If acceptance cannot be established:

- Continue read-only source inspection where useful.
- Do not package unaccepted source as an approved artifact.
- Return BLOCKED for final package acceptance.

A missing handback file is not automatically a blocker if equivalent authoritative acceptance evidence exists.

## 2.2 LM-05.V

LM-05.V verifies actual GitHub Copilot Skill discovery and invocation.

If completed:

- Record its accepted result.
- Identify the tested Skill version.
- Compare that version with the packaging source.

If not completed:

- Record actual Skill invocation as NOT VERIFIED.
- Permit package creation and integrity validation.
- Do not claim end-to-end Skill delegation readiness.

Do not execute LM-05.V during LM-07.

## 2.3 LM-06 acceptance

LM-06 offline operational acceptance is mandatory for final package acceptance.

If LM-06 is incomplete:

- Do not declare final operational acceptance.
- Continue independent read-only packaging preparation where safe.
- Report the missing prerequisite.

## 2.4 LM-06.V

If LM-06.V was explicitly deferred:

- Record the approved deferral.
- Continue packaging and release-readiness assessment.

If LM-06.V was required but remains pending:

- Package creation may proceed.
- Package integrity may be validated.
- Operational release readiness remains NOT READY.

If LM-06.V was required and accepted:

- Record the evidence.
- Continue release-readiness assessment.

Do not execute LM-06.V during LM-07.

## 2.5 Mandatory safety defects

If an unresolved defect affects:

- Credential confidentiality.
- Unauthorised tool access.
- Reservation ownership.
- Protected workload safety.
- Package integrity.
- Skill source authenticity.

Do not declare the package accepted or release-ready.

Continue only independent safe investigation.

---

# 3. Mandatory Repository Preflight

Before modifying files:

1. Read `AGENTS.md`.
2. Read `README.md`.
3. Read `docs/architecture.md`.
4. Read `docs/validation-matrix.md`.
5. Read `prompts/05-copilot-skill.md`.
6. Read `prompts/06-operational-validation.md`.
7. Read `prompts/07-skill-package.md`.
8. Read the LM-04 acceptance record.
9. Read the LM-05 implementation handback.
10. Read the LM-06 acceptance handback.
11. Read relevant LM-05.V and LM-06.V handbacks, where available.
12. Record Git status.
13. Identify pre-existing modified and untracked files.
14. Inspect the Skill source directory.
15. Inspect existing packaging scripts.
16. Inspect existing distribution artifacts.
17. Inspect current package documentation.
18. Inspect installed Python and MCP SDK versions.
19. Inspect the available VS Code and GitHub Copilot environment.
20. Verify supported Skill conventions.
21. Inspect offline network-isolation infrastructure.

Preserve unrelated worktree changes.

Do not revert, commit or push.

Do not assume the current working tree is identical to the accepted Skill.

---

# 4. Accepted Skill Source Identification

**This is a mandatory source-integrity gate.**

The repository may contain uncommitted or untracked files.

Do not assume Git history identifies the accepted Skill version.

## Required procedure

1. Identify the LM-05 acceptance evidence.
2. Identify the accepted Skill directory.
3. Identify the accepted Skill files.
4. Record the current source-file inventory.
5. Calculate SHA-256 for each candidate file.
6. Compare against available acceptance evidence.
7. Identify modifications made after acceptance.
8. Identify unexpected or untracked files.
9. Classify unexplained differences.
10. Establish the exact source snapshot to package.

## Source evidence classifications

Use:

- ACCEPTED_SOURCE
- MATCHES_ACCEPTED_EVIDENCE
- UNVERIFIED_SOURCE
- UNACCEPTED_CHANGE

## Required source record

For each file:

- Relative path.
- File size.
- SHA-256.
- Source status.
- Acceptance evidence.
- Inclusion decision.

## Missing historical hashes

If LM-05 acceptance did not record file-level hashes:

- Do not invent historical hashes.
- Use the available acceptance inventory, handback and current source evidence.
- Record the limitation.
- Establish a current candidate snapshot.
- Distinguish the new snapshot from historically verified source.

If the accepted source cannot be established sufficiently, continue read-only inspection but do not declare final package acceptance.

## Source freeze

Once the package source snapshot is established:

- Do not modify accepted Skill behaviour.
- Do not silently add or remove Skill files.
- Do not package later worktree changes without revalidation.

Record the source snapshot identifier in the package manifest.

---

# 5. Packaging Allowlist

Create an explicit allowlist derived from the accepted Skill inventory.

## Permitted content

Include only accepted files necessary for Skill operation, such as:

- `SKILL.md`
- Required supporting references.
- Required examples.
- Required static resources.
- Accepted supporting documentation.

Do not automatically include every file in the Skill directory.

## Excluded content

Exclude by default:

- `.env` files.
- `__pycache__`.
- `.pytest_cache`.
- `.git`.
- `.venv`.
- Logs.
- Runtime traces.
- Cached model responses.
- Prompt histories.
- Test output.
- Temporary files.
- Editor backup files.
- Local configuration.
- Credentials.
- Unrelated development notes.
- Unreferenced executable scripts.

## Executable content

Do not package executable scripts unless:

1. They are part of the accepted Skill.
2. Their purpose is documented.
3. They are necessary for supported Skill operation.
4. Their security implications have been reviewed.
5. Their inclusion is explicitly recorded.

Do not introduce new executable functionality during packaging.

## Allowlist validation

Every packaged file must appear on the allowlist.

Every required accepted file must be included.

Unexpected files must cause packaging validation to fail.

---

# 6. Skill Structure and Frontmatter

Inspect:

`skills/lmstudio-local-delegation/SKILL.md`

Verify:

1. File exists.
2. Frontmatter syntax is valid.
3. Required fields are present.
4. Skill name is supported.
5. Description is supported.
6. Unsupported metadata is absent.
7. File encoding is supported.
8. Referenced files exist.
9. Relative paths resolve.
10. No unsupported installation assumptions are embedded.

## Triggering description

The description must accurately identify:

- Suitable bounded delegation tasks.
- Local-model delegation through MCP.
- Conditions where delegation is inappropriate.
- GitHub Copilot's responsibility for result review.

Do not claim that the Skill automatically triggers in every relevant conversation.

Actual Skill discovery and invocation require LM-05.V evidence.

---

# 7. Reference and Path Security

Inspect every file reference within the Skill.

## Required checks

1. Relative references resolve within the accepted Skill directory.
2. No reference escapes through `..` traversal.
3. No absolute private filesystem paths are embedded.
4. No reference points to secret-bearing configuration.
5. No symlink escapes the accepted source directory.
6. No normal Skill operation silently requires an external resource.
7. No referenced file is omitted from the package.

## External references

Public documentation links may remain where appropriate.

However:

- Do not download referenced resources during packaging.
- Do not make external access a hidden prerequisite.
- Do not embed private repository URLs or credentials.
- Document any genuinely required external dependency.

Do not rewrite accepted Skill references merely to make packaging succeed.

If a reference defect requires changing accepted Skill behaviour, report it for separate approval.

---

# 8. MCP Contract Compatibility Snapshot

Verify the accepted Skill against the current MCP gateway contract.

Use the existing isolated MCP test harness.

## Required infrastructure

- `tests/conftest.py`
- `tests/offline_network_guard.py`
- `tests/offline_mcp_server.py`

Do not start a production-configured gateway.

## Schema inspection

Use the installed MCP SDK's supported representation.

For client-side inspection:

`tool.input_schema`

or alias-aware serialization.

Do not assume the Python attribute is `inputSchema`.

## Contract inventory

For every MCP tool referenced by the Skill, record:

1. Exact tool name.
2. Required arguments.
3. Optional arguments.
4. Argument types.
5. Default values.
6. Relevant response fields.
7. Error handling.
8. Compatibility result.

At minimum, inspect:

- `submit_task`
- `task_status`
- `cancel_task`

Also inspect the actual discovery, inventory, health and readiness tools referenced by the Skill.

## Lifecycle restriction

Verify the Skill accurately represents:

`allow_model_lifecycle_changes`

- Omitted or true: configured lifecycle behaviour permitted.
- False: task-initiated loading and unloading prohibited.

## Contract snapshot

Record:

- MCP SDK version.
- Gateway source identifier.
- Schema-verification date.
- Referenced tool inventory.
- Relevant schema fingerprints or hashes.
- Compatibility findings.

Do not silently modify the accepted Skill or MCP gateway to resolve a contract mismatch.

If a mandatory referenced tool is incompatible, return CORRECTION_REQUIRED.

---

# 9. Delegation and Security Baseline

Verify that the package preserves accepted LM-05 behaviour.

## Required delegation guidance

The Skill must preserve:

1. Delegation suitability.
2. Data classification.
3. Explicit data authorisation.
4. Data minimisation.
5. Evidence-based model selection.
6. Gateway-authoritative admission.
7. Managed idle eviction.
8. Protected workload preservation.
9. Task-level lifecycle restrictions.
10. Gateway-managed reservation preference.
11. Structured-output validation.
12. Independent semantic review.
13. Definitive failure handling.
14. Uncertain-operation protection.
15. No automatic retry of uncertain work.
16. No silent model substitution.
17. Unsupported cancellation reporting.
18. Result provenance.
19. Unsupported-claim review.
20. Security and resource-access restrictions.

Use the accepted LM-05 scenario evidence.

Do not claim static review establishes actual Copilot invocation.

---

# 10. Security and Confidentiality Inspection

Inspect every allowlisted file before packaging.

## Prohibited content

Do not include:

- Authentication tokens.
- API keys.
- Reservation ownership credentials.
- Private keys.
- Passwords.
- Secret-bearing connection strings.
- Unnecessary personal information.
- Private production configuration.
- Runtime logs.
- Cached model responses.
- Prompt histories.
- Temporary test artifacts.
- Repository credentials.

## Delegated-model restrictions

The Skill must not grant local models:

- Arbitrary shell access.
- Unrestricted filesystem access.
- Repository-write tools.
- Database execution.
- Network scanning.
- Unrestricted internal-resource access.

## Data authorisation

Preserve:

- Access to source material does not automatically authorise delegation.
- Local execution does not establish data-processing permission.
- Restricted material requires applicable authorisation.
- Inputs must be minimised.
- Model-generated claims require independent review.

## Security validation

Use existing safe scanning or inspection methods.

Do not introduce a new external scanning service.

Do not transmit package contents to third-party services.

Record findings without reproducing secrets.

An unresolved mandatory security defect prevents package acceptance.

---

# 11. Distribution Artifact Structure

Prepare a portable archive.

## Output directory

`dist/`

## Recommended archive name

`lmstudio-local-delegation.zip`

## Required archive structure

The archive must contain one top-level directory:

`lmstudio-local-delegation/`

Within that directory include:

- `SKILL.md`
- Required accepted supporting files.

Do not include the entire repository.

## Archive safety

Require:

1. Relative paths only.
2. No absolute paths.
3. No parent-directory traversal.
4. No escaping symbolic links.
5. No duplicate archive entries.
6. No unrelated files.
7. No temporary artifacts.
8. No credentials.
9. No generated runtime state.
10. No unexpected executable content.

Do not package files outside the accepted allowlist.

---

# 12. External Manifest and Checksum Ownership

**The package manifest must remain outside the ZIP archive.**

This prevents circular checksum dependencies.

## Inside the ZIP

Include only the accepted Skill directory and its allowlisted files.

## Outside the ZIP

Create:

- Package manifest.
- ZIP SHA-256 checksum record.
- Packaging validation report.

## Recommended output files

Within `dist/`:

- `lmstudio-local-delegation.zip`
- `lmstudio-local-delegation.manifest.json`
- `lmstudio-local-delegation.sha256`
- `lmstudio-local-delegation-validation.md`

## Manifest contents

Record:

1. Package name.
2. Package revision.
3. Source directory.
4. Source snapshot identifier.
5. LM-05 acceptance reference.
6. LM-06 acceptance reference.
7. Packaged file inventory.
8. Relative paths.
9. File sizes.
10. File-level SHA-256 hashes.
11. MCP contract snapshot reference.
12. Packaging environment.
13. Packaging timestamp.
14. Package validation status.

Do not invent a semantic version.

Use an established project version or clearly labelled package revision.

## ZIP checksum

Calculate the final ZIP SHA-256 after archive creation is complete.

Record it in the external checksum file and validation report.

Do not modify the ZIP after calculating its checksum.

---

# 13. Deterministic ZIP Creation

Create the archive deterministically.

## Required rules

1. Sort archive entries by normalized relative path.
2. Use `/` as the archive path separator.
3. Use a fixed ZIP-entry timestamp.
4. Use a consistent compression method.
5. Use a consistent compression level.
6. Normalize unnecessary platform-specific metadata.
7. Exclude temporary and generated files.
8. Preserve accepted source-file bytes.
9. Do not inject machine-specific absolute paths.
10. Do not include nondeterministic generated content.

## Timestamp requirement

Use a fixed ZIP-compatible timestamp consistently across all entries.

Do not use current file modification times.

## File contents

Do not normalize line endings or rewrite accepted Skill files during packaging.

Deterministic packaging must not change source content.

## Reproducibility verification

Build the archive twice from the same frozen source snapshot.

Use independent temporary output locations.

Compare:

- Archive file inventory.
- Extracted file hashes.
- Archive SHA-256.

## Acceptance

If both archive hashes match:

`REPRODUCIBILITY_VERIFIED`

If they differ:

- Investigate metadata and archive ordering.
- Correct packaging-only defects.
- Rebuild.
- Do not claim reproducibility until verified.

Do not classify a single successful build as reproducible.

---

# 14. Package Integrity Verification

After building:

1. Calculate SHA-256 for every source file.
2. Calculate SHA-256 for every packaged file.
3. Confirm hashes match.
4. Extract the archive into an isolated temporary directory.
5. Validate extracted directory structure.
6. Verify all expected files exist.
7. Verify no unexpected files exist.
8. Verify extracted file hashes.
9. Verify all relative references.
10. Verify no path traversal.
11. Verify no escaping symlinks.
12. Verify no package corruption.
13. Calculate final archive SHA-256.
14. Confirm the external manifest matches the archive.

## Required outcomes

- Source inventory matches allowlist.
- Package inventory matches allowlist.
- Extracted inventory matches manifest.
- File hashes match.
- Archive integrity passes.
- Reproducibility passes.

Do not claim integrity from ZIP creation alone.

---

# 15. Offline Network Isolation

All validation must remain offline.

Use the accepted LM-04.F2.V1 isolation infrastructure.

## Parent process

Verify:

- Fail-closed guard installed.
- Unmocked HTTPX requests blocked.
- Unmocked socket connections blocked.
- DNS lookups blocked where required.
- Mocked HTTP requests remain functional.

## MCP subprocess

Verify:

- Guard installed before production gateway-module imports.
- Empty or explicitly injected test registry.
- Mocked runtime dependencies.
- No production-configured gateway.
- No real LM Studio requests.
- No unexpected outbound network attempts.

## Isolation scope

Do not claim operating-system-wide network isolation.

The accepted guarantee covers the supported Python test execution paths.

Do not weaken the guard to make tests pass.

If isolation cannot be established, stop before executing potentially unsafe tests.

---

# 16. Installation Documentation

Document installation for the verified GitHub Copilot environment.

Separate:

1. Repository source location.
2. Workspace Skill installation.
3. User-scope installation, where supported.
4. Package extraction.
5. Skill discovery.
6. MCP connection prerequisites.
7. Verification after installation.
8. Removal.
9. Rollback.

## Evidence classifications

Use:

### DOCUMENTED

Procedure written.

### STATICALLY_VERIFIED

Paths, syntax and supported conventions checked.

### TESTED

Actual installation executed under separate authorisation.

### NOT_VERIFIED

Required client behaviour has not been observed.

## LM-07 installation outcome

Expected:

`DOCUMENTED_AND_STATICALLY_VERIFIED`

Do not claim installation was tested.

Do not modify user-level settings.

Do not automatically activate the Skill.

Do not install globally.

---

# 17. Removal and Rollback Documentation

Document how an authorised operator can:

1. Identify the installed Skill.
2. Determine its package revision.
3. Disable or remove it using supported procedures.
4. Restore a previously accepted package.
5. Verify the expected Skill version.
6. Confirm MCP gateway configuration remains unchanged.

Do not execute removal or rollback during LM-07.

Do not claim Skill removal changes model residency or releases reservations.

---

# 18. Compatibility and Environment Evidence

Record:

- Actual Python version.
- MCP SDK version.
- VS Code version, if available.
- GitHub Copilot extension version, if available.
- Supported Skill format.
- Verified installation conventions.
- Archive tooling.
- Package validation results.

Python 3.12 remains the initial compatibility baseline.

Do not claim Python 3.12 compatibility solely from tests under Python 3.15.2.

Do not install or upgrade dependencies.

Do not download external packaging tools.

If required tooling is unavailable, report the limitation.

---

# 19. Offline Regression Validation

Run:

1. Skill structural validation.
2. Frontmatter validation.
3. MCP contract validation.
4. Skill-reference validation.
5. Security-content inspection.
6. Package allowlist validation.
7. Source-file hash validation.
8. Deterministic archive build.
9. Independent archive rebuild.
10. Archive hash comparison.
11. Extraction validation.
12. Extracted-file hash validation.
13. Existing LM-05 Skill tests.
14. Existing LM-04 task tests.
15. Existing MCP protocol tests.
16. Complete pytest suite.
17. Ruff.
18. Python compilation.
19. `git diff --check`.

Use the accepted offline network guard for tests.

Record:

- Exact commands.
- Exit codes.
- Test counts.
- Failed tests.
- Tests not run.

Do not claim live Skill verification from offline tests.

---

# 20. Packaging Corrections

LM-07 permits packaging-only corrections.

Permitted examples:

- Correct ZIP structure.
- Correct deterministic metadata.
- Correct manifest generation.
- Correct relative-path handling.
- Correct package validation.
- Correct checksum generation.
- Remove unintended temporary files.
- Correct installation documentation.
- Add narrowly scoped packaging tests.

## Correction discipline

Before changing a file:

1. Identify the demonstrated packaging defect.
2. Identify the affected file.
3. Confirm accepted Skill behaviour remains unchanged.
4. Make the smallest correction.
5. Revalidate.
6. Record the change.

## Stop conditions

If correction requires changing:

- Accepted Skill delegation logic.
- Model-selection guidance.
- Security policy.
- MCP contracts.
- Gateway implementation.
- Task execution.
- Lifecycle management.
- Reservation behaviour.

Stop that correction and report it for separate approval.

Do not silently alter the accepted Skill.

---

# 21. Package and Release States

Maintain separate package and operational-release states.

These are packaging classifications, not gateway runtime states.

## SOURCE_IDENTIFIED

Accepted source snapshot established.

## PACKAGE_BUILT

Archive created.

## PACKAGE_VALIDATED

Archive structure, security, hashes and reproducibility verified.

## RELEASE_READY

All mandatory operational acceptance and release prerequisites satisfied.

## INSTALLATION_PENDING

Package validated but installation not yet authorised or performed.

## INSTALLED

Actual installation completed under separate approval.

**LM-07 must not report INSTALLED.**

Temporary extraction for validation is not installation.

## Release-readiness decision

A package may be:

`PACKAGE_VALIDATED`

while operational release remains:

`NOT_READY`

For example, when LM-06.V is required but pending.

Do not treat package validation as automatic release approval.

---

# 22. Release-Readiness Assessment

Evaluate separately:

1. LM-05 offline acceptance.
2. LM-05.V actual invocation status.
3. LM-06 offline acceptance.
4. LM-06.V disposition.
5. Mandatory security findings.
6. Accepted Skill source integrity.
7. MCP contract compatibility.
8. Package integrity.
9. Installation compatibility.
10. Outstanding limitations.

## RELEASE_READY

Use only when all mandatory release prerequisites are satisfied.

If LM-05.V is required by the approved deployment acceptance policy, it must be completed before RELEASE_READY.

Do not invent such a requirement if it was not established.

## NOT_READY

Use when mandatory operational verification remains outstanding.

## PACKAGE_VALIDATED_WITH_LIMITATIONS

Use when packaging and security checks pass but non-blocking operational limitations remain.

This does not imply installation approval.

---

# 23. Authoritative Packaging Evidence Matrix

Maintain one packaging requirement-to-evidence matrix.

## Required fields

For each requirement:

1. Requirement ID.
2. Description.
3. Evidence source.
4. Validation method.
5. Actual result.
6. Evidence classification.
7. Status.
8. Limitation.
9. Corrective action, if required.

## Evidence classifications

Use:

- STATIC
- MOCK
- PACKAGE
- SECURITY
- HISTORICAL_LIVE

## Status classifications

Use:

- PASS
- FAIL
- NOT VERIFIED
- NOT RUN
- ACCEPTED LIMITATION

## Evidence rules

- Historical live results are not newly executed results.
- Static review does not establish actual Skill invocation.
- Package extraction does not establish installation.
- A successful ZIP build does not establish integrity.
- One successful ZIP build does not establish reproducibility.
- Missing mandatory security evidence prevents package acceptance.

Do not duplicate detailed evidence unnecessarily.

---

# 24. Required Handback

## A. Gate verdict

PASS / PASS_WITH_LIMITATIONS / BLOCKED / FAIL

## B. Prerequisites

Report:

- LM-05 acceptance.
- LM-05.V status.
- LM-06 acceptance.
- LM-06.V disposition.
- Outstanding mandatory prerequisites.

## C. Accepted source

Report:

- Source directory.
- Source snapshot identifier.
- Source inventory.
- Source hashes.
- Acceptance evidence.
- Any unresolved source differences.

## D. Package contents

Report:

- ZIP path.
- Manifest path.
- Checksum path.
- Validation-report path.
- Allowlisted file inventory.
- Excluded files.

## E. Integrity

Report:

- File hashes.
- ZIP SHA-256.
- Extraction result.
- Archive safety.
- Reproducibility result.

## F. MCP compatibility

Report:

- MCP SDK version.
- Tool inventory.
- Contract snapshot.
- Compatibility findings.

## G. Security

Report:

- Credential inspection.
- Sensitive-content inspection.
- Reference/path safety.
- Delegated-model restrictions.
- Outstanding security findings.

## H. Installation documentation

Report:

- Documented installation methods.
- Static validation.
- Actual installation: NOT RUN.
- Removal and rollback instructions.
- Compatibility limitations.

## I. Offline validation

Report:

- Exact commands.
- Exit codes.
- Test counts.
- Failed tests.
- Tests not run.
- Network-isolation evidence.

## J. Package status

State:

- Source identification status.
- Package build status.
- Package validation status.
- Installation status.

## K. Operational release readiness

State:

- RELEASE_READY
- NOT_READY

Explain the evidence.

## L. Files changed

List exact new and modified files.

Confirm accepted Skill source remains unchanged.

Confirm unrelated worktree changes were preserved.

## M. Remaining limitations

Identify:

- Unverified Skill invocation.
- Unverified installation.
- Untested Python compatibility.
- Untested physical multi-instance operation.
- Any packaging or contract limitations.

## N. Next action

State exactly one:

- READY_FOR_INSTALLATION_APPROVAL
- PACKAGE_VALIDATED_RELEASE_PENDING
- CORRECTION_REQUIRED
- ADDITIONAL_EVIDENCE_REQUIRED

Do not install or publish.

---

# 25. Acceptance Criteria

LM-07 Revision 3 achieves package validation when:

1. LM-05 offline acceptance is established.
2. Accepted Skill source is identifiable.
3. Source-file inventory is complete.
4. Source hashes are recorded.
5. Unaccepted source changes are excluded.
6. Packaging allowlist is established.
7. Skill structure is valid.
8. Frontmatter follows verified conventions.
9. All relative references are safe.
10. No private absolute paths are embedded.
11. No escaping symlinks are present.
12. No hidden external runtime dependency is introduced.
13. MCP tool references match actual schemas.
14. Task-level lifecycle restrictions are preserved.
15. Model-selection ownership remains unchanged.
16. Gateway admission authority remains unchanged.
17. Security boundaries remain intact.
18. No credentials or sensitive runtime data are packaged.
19. All required files are included.
20. No unrelated files are included.
21. Archive paths are safe.
22. External manifest is complete.
23. File-level hashes are verified.
24. ZIP checksum is recorded.
25. Archive extraction succeeds.
26. Extracted files match the manifest.
27. Deterministic rebuild produces the same archive hash.
28. Installation instructions are documented.
29. Installation conventions are statically verified.
30. Removal and rollback instructions are documented.
31. Offline tests pass.
32. MCP protocol tests pass.
33. Regression tests pass.
34. No live model operations occur.
35. No unauthorised installation occurs.
36. No unauthorised changes occur.

## Operational release criteria

RELEASE_READY additionally requires:

1. LM-06 operational acceptance.
2. Required LM-06.V verification completed or explicitly deferred.
3. Required LM-05.V verification completed or explicitly deferred under the approved release policy.
4. No unresolved mandatory safety defect.
5. Accepted Skill source matches the validated package.
6. Package integrity remains valid.
7. Installation compatibility is sufficiently established for the target environment.

## Verdict rules

### PASS

All mandatory packaging, integrity and security requirements verified.

### PASS_WITH_LIMITATIONS

Mandatory packaging and security requirements verified, with documented non-blocking limitations.

### BLOCKED

Accepted source or mandatory safe packaging prerequisites cannot be established.

### FAIL

A mandatory packaging, integrity or security requirement fails.

### NOT VERIFIED

Use for individual requirements lacking sufficient evidence.

An unverified mandatory security requirement cannot receive PASS_WITH_LIMITATIONS.

An outstanding optional live-verification gate does not automatically invalidate an otherwise valid package.

---

# 26. Expected Outcome

Report actual verified results.

The intended outcome is:

- Accepted Skill source: IDENTIFIED.
- Source inventory: VERIFIED.
- Packaging allowlist: VERIFIED.
- Skill structure: VALIDATED.
- Frontmatter: VALIDATED.
- MCP contracts: VERIFIED OFFLINE.
- Security inspection: PASS.
- Distribution archive: CREATED.
- External manifest: CREATED.
- File-level SHA-256: VERIFIED.
- Archive SHA-256: RECORDED.
- Deterministic reproducibility: VERIFIED.
- Extraction validation: PASS.
- Installation documentation: COMPLETE.
- Installation testing: NOT RUN.
- Live inference: NOT RUN.
- Live Skill invocation: NOT RUN.
- Publication: NOT RUN.
- Package state: PACKAGE_VALIDATED.
- Release readiness: DETERMINED FROM ACCEPTANCE EVIDENCE.
- Installation: PENDING SEPARATE APPROVAL.

**Do not install, activate or publish the Skill without separate approval.**

END OF LM-07 REVISION 3.