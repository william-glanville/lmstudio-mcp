# GATE LM-02: Model inventory and capabilities

Implement **LM-02 only** using LM-01 as verified baseline. Inspect current code and git status.

## Deliver
- `list_models(instance_id optional)` and `model_info(instance_id, model_id)` MCP tools.
- Per-instance capability negotiation for installed vs loaded models using actual supported LM Studio native REST and OpenAI-compatible endpoints. Preserve original model IDs; distinguish identical IDs on different instances.
- Explicit model states INSTALLED/LOADING/LOADED/UNLOADING/UNAVAILABLE/ERROR; UNKNOWN for unavailable capability facts.
- Return context capacity, quantization, model type, size and inference features only when reported or independently verified; no guessed quality ranking.
- Unit tests for two instances, duplicate model IDs, unloaded model, missing fields, incompatible API version, authentication failure, partial inventory and model-not-found.

## Constraints
Read-only; do not load/unload models or submit inference. No silent model selection. No LM-03 without approval.

## Handback
Tool schemas, API versions actually tested, evidence, test results, limits and next-gate approval request.
