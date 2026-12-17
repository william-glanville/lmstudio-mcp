from enum import StrEnum
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlparse

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)


class ModelLifecyclePolicy(StrEnum):
    MANAGED_IDLE_EVICTION = "MANAGED_IDLE_EVICTION"
    RETAIN_LOADED = "RETAIN_LOADED"


class InstanceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instance_id: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=256)
    base_url: str
    enabled: bool = True
    authentication_mode: str
    credential_env: str | None = None
    connection_timeout_seconds: float = Field(gt=0, le=300)
    inference_timeout_seconds: float = Field(gt=0, le=3600)
    max_concurrent_tasks: int = Field(gt=0, le=256)
    allow_automatic_loading: bool = False
    allow_automatic_unloading: bool = False
    model_lifecycle_policy: ModelLifecyclePolicy = ModelLifecyclePolicy.RETAIN_LOADED
    tags: list[str] = Field(default_factory=list)
    operating_mode: str = "SHARED_UNVERIFIED"

    @field_serializer("model_lifecycle_policy")
    def serialize_model_lifecycle_policy(
        self,
        value: ModelLifecyclePolicy,
    ) -> str:
        return value.value

    @field_validator("instance_id")
    @classmethod
    def validate_instance_id(cls, value: str) -> str:
        if not value.strip() or value.strip() != value:
            raise ValueError("instance_id must be non-empty and cannot contain outer whitespace")
        if any(character.isspace() for character in value):
            raise ValueError("instance_id cannot contain whitespace")
        return value

    @field_validator("authentication_mode")
    @classmethod
    def validate_authentication_mode(cls, value: str) -> str:
        if value not in {"none", "bearer_env"}:
            raise ValueError("authentication_mode must be 'none' or 'bearer_env'")
        return value

    @field_validator("operating_mode")
    @classmethod
    def validate_operating_mode(cls, value: str) -> str:
        if value not in {"TRUSTED_EXCLUSIVE", "SHARED_UNVERIFIED"}:
            raise ValueError(
                "operating_mode must be 'TRUSTED_EXCLUSIVE' or 'SHARED_UNVERIFIED'"
            )
        return value

    @field_validator("credential_env")
    @classmethod
    def validate_credential_reference(cls, value: str | None) -> str | None:
        if value is not None and (not value or any(character.isspace() for character in value)):
            raise ValueError("credential_env must be a valid environment-variable name")
        return value

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("base_url must use http or https")
        if not parsed.hostname:
            raise ValueError("base_url must include a hostname")
        if parsed.username or parsed.password:
            raise ValueError("base_url must not contain embedded credentials")
        if parsed.query or parsed.fragment:
            raise ValueError("base_url must not contain a query or fragment")

        if parsed.scheme == "http":
            hostname = parsed.hostname.lower()
            try:
                loopback = ip_address(hostname).is_loopback
            except ValueError:
                loopback = hostname == "localhost"
            if not loopback:
                raise ValueError("plain HTTP is permitted only for loopback hosts")
        return value.rstrip("/")

    @model_validator(mode="after")
    def validate_authentication(self) -> "InstanceConfig":
        if self.authentication_mode == "none" and self.credential_env is not None:
            raise ValueError("credential_env must be null when authentication_mode is 'none'")
        if self.authentication_mode == "bearer_env" and self.credential_env is None:
            raise ValueError("bearer_env authentication requires credential_env")
        return self


class InstanceRegistry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instances: list[InstanceConfig]

    @model_validator(mode="after")
    def reject_duplicate_ids(self) -> "InstanceRegistry":
        ids = [instance.instance_id for instance in self.instances]
        duplicates = sorted({instance_id for instance_id in ids if ids.count(instance_id) > 1})
        if duplicates:
            raise ValueError(f"duplicate instance_id values: {', '.join(duplicates)}")
        return self

    def get(self, instance_id: str) -> InstanceConfig | None:
        return next(
            (instance for instance in self.instances if instance.instance_id == instance_id),
            None,
        )


def load_registry(path: str | Path | None = None) -> InstanceRegistry:
    if path is None:
        project_root = Path(__file__).resolve().parents[2]
        local_path = project_root / "config" / "instances.yaml"
        example_path = project_root / "config" / "instances.example.yaml"
        path = local_path if local_path.exists() else example_path

    registry_path = Path(path)
    if not registry_path.is_file():
        raise FileNotFoundError(f"Instance registry not found: {registry_path}")

    data = yaml.safe_load(registry_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError("Instance registry must be a YAML mapping")

    return InstanceRegistry.model_validate(data)
