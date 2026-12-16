import os
from enum import StrEnum

import httpx

from lmstudio_mcp.registry import InstanceConfig


class HealthState(StrEnum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    DEGRADED = "DEGRADED"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    INCOMPATIBLE = "INCOMPATIBLE"
    UNKNOWN = "UNKNOWN"


class HealthResult:
    def __init__(
        self,
        instance_id: str,
        state: HealthState,
        http_status: int | None = None,
        error_code: str | None = None,
        message: str | None = None,
    ) -> None:
        self.instance_id = instance_id
        self.state = state
        self.http_status = http_status
        self.error_code = error_code
        self.message = message

    def to_dict(self) -> dict:
        result = {
            "instance_id": self.instance_id,
            "state": self.state.value,
        }
        if self.http_status is not None:
            result["http_status"] = self.http_status
        if self.error_code is not None:
            result["error"] = {
                "code": self.error_code,
                "message": self.message,
            }
        return result


class HealthAdapter:
    async def check(self, instance: InstanceConfig) -> HealthResult:
        headers: dict[str, str] = {}
        if instance.authentication_mode == "bearer_env":
            token = os.environ.get(instance.credential_env or "")
            if not token:
                return HealthResult(
                    instance.instance_id,
                    HealthState.AUTHENTICATION_FAILED,
                    error_code="CREDENTIAL_MISSING",
                    message="Configured credential environment variable is missing.",
                )
            headers["Authorization"] = f"Bearer {token}"

        timeout = httpx.Timeout(instance.connection_timeout_seconds)
        try:
            async with httpx.AsyncClient(
                timeout=timeout,
                verify=True,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                response = await client.get(
                    f"{instance.base_url}/api/v0/models",
                    headers=headers,
                )
        except httpx.TimeoutException:
            return HealthResult(
                instance.instance_id,
                HealthState.OFFLINE,
                error_code="CONNECTION_TIMEOUT",
                message="The configured endpoint did not respond before its timeout.",
            )
        except httpx.ConnectError as exc:
            if any(marker in str(exc).lower() for marker in ("ssl", "tls", "certificate")):
                return HealthResult(
                    instance.instance_id,
                    HealthState.DEGRADED,
                    error_code="TLS_VERIFICATION_FAILED",
                    message="TLS verification failed.",
                )
            return HealthResult(
                instance.instance_id,
                HealthState.OFFLINE,
                error_code="CONNECTION_FAILED",
                message="A connection could not be established with the configured endpoint.",
            )
        except httpx.ConnectTimeout:
            return HealthResult(
                instance.instance_id,
                HealthState.OFFLINE,
                error_code="CONNECTION_TIMEOUT",
                message="The configured endpoint did not respond before its timeout.",
            )
        except httpx.HTTPError:
            return HealthResult(
                instance.instance_id,
                HealthState.UNKNOWN,
                error_code="HTTP_CLIENT_ERROR",
                message="The HTTP health request failed.",
            )

        if response.status_code in {401, 403}:
            return HealthResult(
                instance.instance_id,
                HealthState.AUTHENTICATION_FAILED,
                http_status=response.status_code,
                error_code="AUTHENTICATION_FAILED",
                message="The configured endpoint rejected authentication.",
            )
        if response.status_code >= 500:
            return HealthResult(
                instance.instance_id,
                HealthState.DEGRADED,
                http_status=response.status_code,
                error_code="UPSTREAM_ERROR",
                message="The configured endpoint returned a server error.",
            )
        if response.status_code not in {200}:
            return HealthResult(
                instance.instance_id,
                HealthState.UNKNOWN,
                http_status=response.status_code,
                error_code="UNEXPECTED_HTTP_STATUS",
                message="The configured endpoint returned an unexpected status.",
            )

        try:
            payload = response.json()
        except ValueError:
            return HealthResult(
                instance.instance_id,
                HealthState.INCOMPATIBLE,
                http_status=response.status_code,
                error_code="INVALID_RESPONSE",
                message="The configured endpoint did not return valid JSON.",
            )

        if not isinstance(payload, dict):
            return HealthResult(
                instance.instance_id,
                HealthState.INCOMPATIBLE,
                http_status=response.status_code,
                error_code="INVALID_RESPONSE",
                message="The configured endpoint returned an incompatible response.",
            )
        if "data" not in payload and "models" not in payload:
            return HealthResult(
                instance.instance_id,
                HealthState.INCOMPATIBLE,
                http_status=response.status_code,
                error_code="INCOMPATIBLE_RESPONSE",
                message="The configured endpoint did not expose a supported model inventory response.",
            )

        return HealthResult(
            instance.instance_id,
            HealthState.ONLINE,
            http_status=response.status_code,
        )
