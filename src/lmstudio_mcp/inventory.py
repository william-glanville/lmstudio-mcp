import os
from enum import StrEnum
from typing import Any

import httpx

from lmstudio_mcp.registry import InstanceConfig


class ModelState(StrEnum):
    INSTALLED = "INSTALLED"
    LOADING = "LOADING"
    LOADED = "LOADED"
    UNLOADING = "UNLOADING"
    UNAVAILABLE = "UNAVAILABLE"
    ERROR = "ERROR"
    UNKNOWN = "UNKNOWN"


class InventoryAdapter:
    def _headers(self, instance: InstanceConfig) -> dict[str, str]:
        if instance.authentication_mode != "bearer_env":
            return {}
        token = os.environ.get(instance.credential_env or "")
        if not token:
            raise InventoryAuthError("CREDENTIAL_MISSING")
        return {"Authorization": f"Bearer {token}"}

    async def list_models(
        self,
        instance: InstanceConfig,
    ) -> dict[str, Any]:
        try:
            headers = self._headers(instance)
        except InventoryAuthError as exc:
            return {
                "instance_id": instance.instance_id,
                "models": [],
                "error": {
                    "code": str(exc),
                    "message": "Configured credential environment variable is missing.",
                },
            }

        timeout = httpx.Timeout(instance.connection_timeout_seconds)
        native_response: httpx.Response | None = None
        openai_response: httpx.Response | None = None

        try:
            async with httpx.AsyncClient(
                timeout=timeout,
                verify=True,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                native_response = await client.get(
                    f"{instance.base_url}/api/v0/models",
                    headers=headers,
                )
        except httpx.TimeoutException:
            return self._inventory_error(
                instance,
                "CONNECTION_TIMEOUT",
                "The configured endpoint did not respond before its timeout.",
            )
        except httpx.ConnectError as exc:
            if any(marker in str(exc).lower() for marker in ("ssl", "tls", "certificate")):
                return self._inventory_error(
                    instance,
                    "TLS_VERIFICATION_FAILED",
                    "TLS verification failed.",
                )
            return self._inventory_error(
                instance,
                "CONNECTION_FAILED",
                "A connection could not be established with the configured endpoint.",
            )
        except httpx.HTTPError:
            return self._inventory_error(
                instance,
                "HTTP_CLIENT_ERROR",
                "The HTTP inventory request failed.",
            )

        if native_response.status_code in {401, 403}:
            return self._inventory_error(
                instance,
                "AUTHENTICATION_FAILED",
                "The configured endpoint rejected authentication.",
                native_response.status_code,
            )
        if native_response.status_code >= 500:
            return self._inventory_error(
                instance,
                "UPSTREAM_ERROR",
                "The configured endpoint returned a server error.",
                native_response.status_code,
            )
        if native_response.status_code != 200:
            return self._inventory_error(
                instance,
                "UNSUPPORTED_NATIVE_API",
                "The configured native model inventory endpoint is unavailable or incompatible.",
                native_response.status_code,
            )

        try:
            native_payload = native_response.json()
        except ValueError:
            return self._inventory_error(
                instance,
                "INVALID_RESPONSE",
                "The native model inventory endpoint did not return valid JSON.",
                native_response.status_code,
            )
        if not isinstance(native_payload, dict) or not isinstance(native_payload.get("data"), list):
            return self._inventory_error(
                instance,
                "INCOMPATIBLE_API",
                "The native model inventory response did not match the expected LM Studio structure.",
                native_response.status_code,
            )

        try:
            async with httpx.AsyncClient(
                timeout=timeout,
                verify=True,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                openai_response = await client.get(
                    f"{instance.base_url}/v1/models",
                    headers=headers,
                )
        except httpx.HTTPError:
            openai_response = None

        openai_ids: set[str] = set()
        openai_api_status: int | None = None
        openai_compatible = False
        if openai_response is not None:
            openai_api_status = openai_response.status_code
            if openai_response.status_code == 200:
                try:
                    openai_payload = openai_response.json()
                except ValueError:
                    openai_payload = None
                if isinstance(openai_payload, dict) and isinstance(openai_payload.get("data"), list):
                    openai_compatible = True
                    openai_ids = {
                        item["id"]
                        for item in openai_payload["data"]
                        if isinstance(item, dict) and isinstance(item.get("id"), str)
                    }

        models = [
            self._normalize_model(instance, item, item.get("id") in openai_ids)
            for item in native_payload["data"]
            if isinstance(item, dict)
        ]
        partial = openai_response is not None and not openai_compatible
        result: dict[str, Any] = {
            "instance_id": instance.instance_id,
            "models": models,
            "api_versions": {
                "native": "GET /api/v0/models",
                "openai_compatible": (
                    "GET /v1/models"
                    if openai_api_status == 200
                    else (
                        f"GET /v1/models (HTTP {openai_api_status})"
                        if openai_api_status is not None
                        else "GET /v1/models (not reached)"
                    )
                ),
            },
        }
        if partial:
            result["partial"] = True
            result["warning"] = {
                "code": "OPENAI_INVENTORY_UNAVAILABLE",
                "message": "Native inventory succeeded; OpenAI-compatible inventory is partial or unavailable.",
            }
        return result

    def _normalize_model(
        self,
        instance: InstanceConfig,
        item: dict[str, Any],
        openai_compatible: bool,
    ) -> dict[str, Any]:
        model_id = item.get("id")
        model: dict[str, Any] = {
            "instance_id": instance.instance_id,
            "model_id": model_id,
            "state": self._map_state(item.get("state")),
        }

        for source_key, output_key in (
            ("max_context_length", "context_capacity"),
            ("loaded_context_length", "loaded_context_capacity"),
            ("quantization", "quantization"),
            ("type", "model_type"),
            ("size", "size"),
            ("size_bytes", "size_bytes"),
        ):
            if source_key in item:
                model[output_key] = item[source_key]

        if "capabilities" in item:
            capabilities = item["capabilities"]
            model["inference_features"] = (
                capabilities if isinstance(capabilities, list) else []
            )
        else:
            model["inference_features"] = "UNKNOWN"

        model["openai_compatible"] = openai_compatible
        if not openai_compatible:
            model["openai_compatible"] = False
        return model

    def _map_state(self, reported_state: Any) -> str:
        if reported_state == "loaded":
            return ModelState.LOADED
        if reported_state == "not-loaded":
            return ModelState.INSTALLED
        if reported_state == "loading":
            return ModelState.LOADING
        if reported_state == "unloading":
            return ModelState.UNLOADING
        if reported_state == "unavailable":
            return ModelState.UNAVAILABLE
        if reported_state == "error":
            return ModelState.ERROR
        return ModelState.UNKNOWN

    def _inventory_error(
        self,
        instance: InstanceConfig,
        code: str,
        message: str,
        http_status: int | None = None,
    ) -> dict[str, Any]:
        result: dict[str, Any] = {
            "instance_id": instance.instance_id,
            "models": [],
            "error": {
                "code": code,
                "message": message,
            },
        }
        if http_status is not None:
            result["http_status"] = http_status
        return result


class InventoryAuthError(Exception):
    pass
