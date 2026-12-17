import json
from dataclasses import dataclass
from typing import Any

import httpx

from lmstudio_mcp.auth import (
    MissingInstanceCredentialError,
    authentication_headers,
)
from lmstudio_mcp.registry import InstanceConfig

MAX_ERROR_BODY_BYTES = 16_384


class InferenceExecutionError(Exception):
    def __init__(
        self,
        code: str,
        category: str,
        reason: str,
        *,
        outcome_definitive: bool,
        retry_safe: bool,
        reconciliation_required: bool,
        http_status: int | None = None,
    ) -> None:
        super().__init__(reason)
        self.code = code
        self.category = category
        self.reason = reason
        self.outcome_definitive = outcome_definitive
        self.retry_safe = retry_safe
        self.reconciliation_required = reconciliation_required
        self.http_status = http_status


@dataclass(frozen=True)
class InferenceResult:
    content: str
    finish_reason: str
    usage: dict[str, Any] | None
    response_bytes: int


class InferenceAdapter:
    async def execute(
        self,
        instance: InstanceConfig,
        model_id: str,
        prompt: str,
        max_output_tokens: int,
        timeout_seconds: float,
        max_response_bytes: int,
        json_schema: dict[str, Any] | None = None,
    ) -> InferenceResult:
        try:
            headers = authentication_headers(instance)
        except MissingInstanceCredentialError:
            raise InferenceExecutionError(
                "INSTANCE_UNAVAILABLE",
                "connection",
                "The configured instance credential is unavailable.",
                outcome_definitive=True,
                retry_safe=False,
                reconciliation_required=False,
            ) from None

        request: dict[str, Any] = {
            "model": model_id,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_output_tokens,
            "stream": False,
        }
        if json_schema is not None:
            request["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "task_output",
                    "strict": True,
                    "schema": json_schema,
                },
            }

        timeout = httpx.Timeout(
            timeout_seconds,
            connect=min(timeout_seconds, instance.connection_timeout_seconds),
        )
        try:
            async with httpx.AsyncClient(
                timeout=timeout,
                verify=True,
                follow_redirects=False,
                trust_env=False,
            ) as client, client.stream(
                "POST",
                f"{instance.base_url}/v1/chat/completions",
                json=request,
                headers=headers,
            ) as response:
                if response.status_code < 200 or response.status_code >= 300:
                    if response.status_code == 408 or response.status_code >= 500:
                        error_body = b""
                    else:
                        try:
                            error_body = await self._read_limited(
                                response,
                                MAX_ERROR_BODY_BYTES,
                            )
                        except httpx.HTTPError:
                            error_body = b""
                    raise self._http_error(response.status_code, error_body)

                content_length = response.headers.get("content-length")
                if content_length is not None:
                    try:
                        declared_size = int(content_length)
                    except ValueError:
                        declared_size = 0
                    if declared_size > max_response_bytes:
                        raise self._response_too_large(response.status_code)

                body = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(body) + len(chunk) > max_response_bytes:
                        raise self._response_too_large(response.status_code)
                    body.extend(chunk)
                response_bytes = len(body)
        except InferenceExecutionError:
            raise
        except httpx.ConnectTimeout:
            raise InferenceExecutionError(
                "INSTANCE_UNAVAILABLE",
                "connection",
                "A connection to the configured instance could not be established in time.",
                outcome_definitive=True,
                retry_safe=True,
                reconciliation_required=False,
            ) from None
        except httpx.ConnectError:
            raise InferenceExecutionError(
                "INSTANCE_UNAVAILABLE",
                "connection",
                "A connection to the configured instance could not be established.",
                outcome_definitive=True,
                retry_safe=True,
                reconciliation_required=False,
            ) from None
        except httpx.TimeoutException:
            raise InferenceExecutionError(
                "INFERENCE_TIMEOUT",
                "timeout",
                "The inference request timed out; runtime completion is unknown.",
                outcome_definitive=False,
                retry_safe=False,
                reconciliation_required=True,
            ) from None
        except httpx.HTTPError as exc:
            raise InferenceExecutionError(
                "INFERENCE_FAILED",
                "connection",
                f"The inference connection failed with {type(exc).__name__}; runtime completion is unknown.",
                outcome_definitive=False,
                retry_safe=False,
                reconciliation_required=True,
            ) from None

        try:
            payload = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise InferenceExecutionError(
                "INVALID_OUTPUT",
                "output",
                "The inference endpoint returned malformed JSON.",
                outcome_definitive=True,
                retry_safe=False,
                reconciliation_required=False,
                http_status=response.status_code,
            ) from None
        if not isinstance(payload, dict):
            raise self._invalid_response(response.status_code)
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise self._invalid_response(response.status_code)
        message = choices[0].get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise self._invalid_response(response.status_code)
        try:
            message["content"].encode("utf-8")
        except UnicodeEncodeError:
            raise self._invalid_response(response.status_code) from None
        finish_reason = choices[0].get("finish_reason")
        if not isinstance(finish_reason, str) or not finish_reason:
            raise self._invalid_response(response.status_code)
        usage = payload.get("usage")
        return InferenceResult(
            content=message["content"],
            finish_reason=finish_reason,
            usage=usage if isinstance(usage, dict) else None,
            response_bytes=response_bytes,
        )

    async def _read_limited(
        self,
        response: httpx.Response,
        max_bytes: int,
    ) -> bytes:
        body = bytearray()
        async for chunk in response.aiter_bytes():
            remaining = max_bytes - len(body)
            body.extend(chunk[:remaining])
            if len(chunk) > remaining:
                break
        return bytes(body)

    def _http_error(self, status_code: int, body: bytes) -> InferenceExecutionError:
        if status_code == 408:
            return InferenceExecutionError(
                "INFERENCE_TIMEOUT",
                "timeout",
                "The inference endpoint timed out; runtime completion is unknown.",
                outcome_definitive=False,
                retry_safe=False,
                reconciliation_required=True,
                http_status=status_code,
            )
        if status_code == 400 and self._is_context_error(body):
            return InferenceExecutionError(
                "CONTEXT_EXCEEDED",
                "context",
                "LM Studio rejected the prompt because the selected model context was exceeded.",
                outcome_definitive=True,
                retry_safe=False,
                reconciliation_required=False,
                http_status=status_code,
            )
        if status_code >= 500:
            return InferenceExecutionError(
                "INFERENCE_FAILED",
                "upstream",
                f"The inference endpoint returned HTTP {status_code}; runtime completion is unknown.",
                outcome_definitive=False,
                retry_safe=False,
                reconciliation_required=True,
                http_status=status_code,
            )
        return InferenceExecutionError(
            "INFERENCE_FAILED",
            "rejection",
            f"The inference endpoint rejected the request with HTTP {status_code}.",
            outcome_definitive=True,
            retry_safe=True,
            reconciliation_required=False,
            http_status=status_code,
        )

    def _is_context_error(self, body: bytes) -> bool:
        try:
            payload = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return False
        if not isinstance(payload, dict):
            return False
        error = payload.get("error")
        if isinstance(error, dict):
            details = " ".join(
                str(error.get(key, ""))
                for key in ("code", "type", "message")
            )
        else:
            details = str(error or "")
        normalized = details.casefold().replace("_", " ")
        return "context" in normalized and (
            "length" in normalized or "exceed" in normalized
        )

    def _response_too_large(self, status_code: int) -> InferenceExecutionError:
        return InferenceExecutionError(
            "OUTPUT_LIMIT_EXCEEDED",
            "output",
            "The inference response exceeded the configured response-size limit; runtime completion is unknown.",
            outcome_definitive=False,
            retry_safe=False,
            reconciliation_required=True,
            http_status=status_code,
        )

    def _invalid_response(self, status_code: int) -> InferenceExecutionError:
        return InferenceExecutionError(
            "INVALID_OUTPUT",
            "output",
            "The inference endpoint returned an incompatible response structure.",
            outcome_definitive=True,
            retry_safe=False,
            reconciliation_required=False,
            http_status=status_code,
        )
