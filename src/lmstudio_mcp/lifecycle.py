from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class ModelLifecycleState(StrEnum):
    INSTALLED = "INSTALLED"
    LOADED_IDLE = "LOADED_IDLE"
    LOADED_RESERVED = "LOADED_RESERVED"
    LOADED_ACTIVE = "LOADED_ACTIVE"
    LOADING = "LOADING"
    UNLOADING = "UNLOADING"
    UNAVAILABLE = "UNAVAILABLE"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"


class LifecycleOperationStatus(StrEnum):
    UNLOADING = "UNLOADING"
    UNLOADED = "UNLOADED"
    ALREADY_UNLOADED = "ALREADY_UNLOADED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    READINESS_UNKNOWN = "READINESS_UNKNOWN"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"


@dataclass
class UnloadOperation:
    instance_id: str
    model_id: str
    reservation_id: str
    status: LifecycleOperationStatus
    started_at: datetime
    completed_at: datetime | None
    unloading_attempted: bool
    unloading_completed: bool
    endpoint: str
    reason_code: str
    diagnostic: str
    loaded_models_before: list[str] | None = None
    loaded_models_after: list[str] | None = None
