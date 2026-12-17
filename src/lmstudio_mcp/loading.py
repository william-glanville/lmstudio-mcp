import asyncio
import time
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

import httpx

from lmstudio_mcp.registry import InstanceConfig


class LoadingOperationStatus(StrEnum):
    VALIDATING = "VALIDATING"
    LOADING = "LOADING"
    READY = "READY"
    ALREADY_LOADED = "ALREADY_LOADED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    READINESS_UNKNOWN = "READINESS_UNKNOWN"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"


@dataclass
class LoadingOperation:
    instance_id: str
    model_id: str
    reservation_id: str
    status: LoadingOperationStatus
    started_at: datetime
    completed_at: datetime | None
    loading_attempted: bool
    loading_succeeded: bool
    readiness_confirmed: bool
    endpoint: str
    reason_code: str
    diagnostic: str
    http_status: int | None = None
    api_response: dict[str, Any] | None = None
    resource_assessment: str = "OPERATOR_PROVISIONED_UNVERIFIED"
    loaded_models_before: list[str] | None = None
    loaded_models_after: list[str] | None = None
    unexpected_model_disappearance: bool = False
    gateway_unloaded_models: list[str] | None = None
    runtime_evicted_models: list[str] | None = None
    protected_models_before: list[str] | None = None
    idle_models_before: list[str] | None = None
    protected_model_disappearance: bool = False
    protected_models_disappeared: list[str] | None = None
    unexpected_models_disappeared: list[str] | None = None


class LoadingAdapter:
    async def v1_loaded_ids(
        self,
        instance: InstanceConfig,
        timeout_seconds: float,
        headers: dict[str, str],
    ) -> tuple[list[str] | None, str]:
        timeout = httpx.Timeout(timeout_seconds)
        async with httpx.AsyncClient(
            timeout=timeout,
            verify=True,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            try:
                response = await client.get(
                    f"{instance.base_url}/api/v1/models",
                    headers=headers,
                )
            except httpx.HTTPError:
                return None, "READINESS_UNKNOWN"
        if response.status_code != 200:
            return None, "READINESS_UNKNOWN"
        try:
            payload = response.json()
        except ValueError:
            return None, "READINESS_UNKNOWN"
        if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
            return None, "READINESS_UNKNOWN"

        loaded_ids: list[str] = []
        for model in payload["models"]:
            if not isinstance(model, dict):
                continue
            loaded_instances = model.get("loaded_instances")
            if not isinstance(loaded_instances, list):
                continue
            for loaded_instance in loaded_instances:
                if isinstance(loaded_instance, dict):
                    loaded_id = loaded_instance.get("id")
                    if isinstance(loaded_id, str):
                        loaded_ids.append(loaded_id)
        return loaded_ids, "READY"

    async def post_load(
        self,
        instance: InstanceConfig,
        model_id: str,
        timeout_seconds: float,
        headers: dict[str, str],
    ) -> httpx.Response:
        timeout = httpx.Timeout(
            timeout_seconds,
            connect=min(timeout_seconds, instance.connection_timeout_seconds),
        )
        async with httpx.AsyncClient(
            timeout=timeout,
            verify=True,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            return await client.post(
                f"{instance.base_url}/api/v1/models/load",
                headers=headers,
                json={
                    "model": model_id,
                    "echo_load_config": True,
                },
            )

    async def post_unload(
        self,
        instance: InstanceConfig,
        model_id: str,
        timeout_seconds: float,
        headers: dict[str, str],
    ) -> httpx.Response:
        timeout = httpx.Timeout(
            timeout_seconds,
            connect=min(timeout_seconds, instance.connection_timeout_seconds),
        )
        async with httpx.AsyncClient(
            timeout=timeout,
            verify=True,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            return await client.post(
                f"{instance.base_url}/api/v1/models/unload",
                headers=headers,
                json={"instance_id": model_id},
            )

    async def confirm_v1_loaded(
        self,
        instance: InstanceConfig,
        model_id: str,
        timeout_seconds: float,
        headers: dict[str, str],
    ) -> tuple[bool, str]:
        return await self._confirm_v1_state(
            instance,
            model_id,
            expected_loaded=True,
            timeout_seconds=timeout_seconds,
            headers=headers,
        )

    async def confirm_v1_unloaded(
        self,
        instance: InstanceConfig,
        model_id: str,
        timeout_seconds: float,
        headers: dict[str, str],
    ) -> tuple[bool, str]:
        return await self._confirm_v1_state(
            instance,
            model_id,
            expected_loaded=False,
            timeout_seconds=timeout_seconds,
            headers=headers,
        )

    async def _confirm_v1_state(
        self,
        instance: InstanceConfig,
        model_id: str,
        *,
        expected_loaded: bool,
        timeout_seconds: float,
        headers: dict[str, str],
    ) -> tuple[bool, str]:
        deadline = time.monotonic() + timeout_seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False, "READINESS_UNKNOWN"
            loaded_ids, reason = await self.v1_loaded_ids(
                instance,
                min(remaining, instance.connection_timeout_seconds),
                headers,
            )
            if loaded_ids is not None:
                is_loaded = model_id in loaded_ids
                if is_loaded == expected_loaded:
                    return True, "READY"
            elif reason != "READINESS_UNKNOWN":
                return False, reason

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False, "READINESS_UNKNOWN"
            await asyncio.sleep(min(0.25, remaining))
