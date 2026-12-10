import re
from datetime import datetime, timezone
from typing import Annotated, Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator, model_validator

from backend import cron
from backend.engine.executor import STEP_TYPES


def _utc_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


UTCDatetime = Annotated[datetime, PlainSerializer(_utc_iso, return_type=str, when_used="json")]

TriggerType = Literal["manual", "webhook", "schedule"]


class Step(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(default="Unnamed Step", max_length=255)
    type: str
    config: Dict[str, Any] = {}
    retries: int = Field(default=0, ge=0, le=5)
    retry_delay_ms: int = Field(default=1000, ge=0, le=30_000)
    continue_on_error: bool = False
    enabled: bool = True

    @field_validator("type")
    @classmethod
    def _known_type(cls, v: str) -> str:
        if v not in STEP_TYPES:
            raise ValueError(f"unknown step type '{v}' (expected one of {', '.join(STEP_TYPES)})")
        return v


def _validate_steps(steps: List[Step]) -> List[Step]:
    ids = [s.id for s in steps]
    if len(ids) != len(set(ids)):
        raise ValueError("step ids must be unique")
    return steps


def _validate_trigger(trigger_type: Optional[str], config: Optional[Dict[str, Any]]) -> None:
    if trigger_type == "schedule" and config is not None:
        expr = str(config.get("cron", "")).strip()
        if not expr:
            raise ValueError("schedule trigger requires trigger_config.cron")
        try:
            cron.validate(expr)
        except Exception as exc:
            raise ValueError(f"invalid cron expression: {exc}") from exc
        tz = config.get("timezone")
        if tz:
            from zoneinfo import ZoneInfo

            try:
                ZoneInfo(str(tz))
            except Exception as exc:
                raise ValueError(f"unknown timezone '{tz}'") from exc


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    is_active: bool = True
    trigger_type: TriggerType = "manual"
    trigger_config: Dict[str, Any] = {}
    steps: List[Step] = []

    _steps = field_validator("steps")(_validate_steps)

    @model_validator(mode="after")
    def _trigger(self):
        _validate_trigger(self.trigger_type, self.trigger_config)
        return self


class WorkflowUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    is_active: Optional[bool] = None
    trigger_type: Optional[TriggerType] = None
    trigger_config: Optional[Dict[str, Any]] = None
    steps: Optional[List[Step]] = None

    @field_validator("steps")
    @classmethod
    def _steps(cls, v):
        return _validate_steps(v) if v is not None else v


class WorkflowResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    is_active: bool
    trigger_type: str
    trigger_config: Dict[str, Any]
    steps: List[Dict[str, Any]]
    webhook_path: Optional[str] = None
    created_at: UTCDatetime
    updated_at: UTCDatetime
    execution_count: int = 0
    last_execution_status: Optional[str] = None


class ExecutionResponse(BaseModel):
    id: str
    workflow_id: str
    workflow_name: Optional[str] = None
    status: str
    trigger: str
    input_data: Dict[str, Any]
    step_results: List[Dict[str, Any]]
    error: Optional[str]
    started_at: Optional[UTCDatetime]
    completed_at: Optional[UTCDatetime]
    duration_ms: Optional[int]
    created_at: UTCDatetime


class RunWorkflowRequest(BaseModel):
    input_data: Dict[str, Any] = {}


# ── Auth ─────────────────────────────────────────────────────────────────────

class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.@-]+$")
    password: str = Field(min_length=8, max_length=256)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


class UserResponse(BaseModel):
    id: str
    username: str
    created_at: UTCDatetime


# ── Variables ────────────────────────────────────────────────────────────────

KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")


class VariableUpsert(BaseModel):
    value: Optional[str] = Field(default=None, max_length=10_000)  # None = keep stored value
    is_secret: bool = False


class VariableResponse(BaseModel):
    key: str
    value: str
    is_secret: bool
    updated_at: UTCDatetime
