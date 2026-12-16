---
name: lmstudio-local-delegation
description: delegate bounded read-only analysis and generation tasks from github copilot to configured lm studio models through the multi-instance mcp gateway, selecting an instance and model explicitly and validating returned results.
---
# Local delegation

**Scaffold only:** activate this Skill after LM-05 is implemented and tested.

1. Determine whether task content may be sent to the selected instance under data-handling rules.
2. Discover instances and models via gateway tools; distinguish installed from loaded and unknown capabilities.
3. Select instance and model yourself; never rely on gateway auto-selection.
4. Confirm context limits and operational capacity; request guarded loading if needed.
5. Submit bounded inference with explicit instance/model, timeout, output constraints and task ID.
6. Review and independently validate output; do not let the local model modify files, run SQL or publish artifacts.
7. Report model, instance, task, outcome, checks actually executed and limitations.
