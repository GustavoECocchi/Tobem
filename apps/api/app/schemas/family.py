import uuid
from datetime import date, datetime
from datetime import time as dtime

from pydantic import BaseModel, Field, field_validator


class ProfileIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    phone: str | None = Field(default=None, max_length=30)


class PushTokenIn(BaseModel):
    push_token: str = Field(min_length=1, max_length=200)


class ElderCreate(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    timezone: str = "America/Sao_Paulo"
    checkin_time: dtime = dtime(9, 0)

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("fuso horário inválido") from exc
        return v

    @field_validator("checkin_time")
    @classmethod
    def _t(cls, v: dtime) -> dtime:
        return v.replace(second=0, microsecond=0, tzinfo=None)


class ElderPatch(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    retry_interval_min: int | None = Field(default=None, ge=5, le=30)
    max_device_retries: int | None = Field(default=None, ge=0, le=5)
    server_grace_min: int | None = Field(default=None, ge=20, le=120)
    early_window_min: int | None = Field(default=None, ge=0, le=360)


class ScheduleIn(BaseModel):
    local_time: dtime
    days_of_week: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6], min_length=1)

    @field_validator("days_of_week")
    @classmethod
    def _days(cls, v: list[int]) -> list[int]:
        if any(d < 0 or d > 6 for d in v):
            raise ValueError("dias devem ir de 0 (domingo) a 6 (sábado)")
        return v

    @field_validator("local_time")
    @classmethod
    def _t(cls, v: dtime) -> dtime:
        return v.replace(second=0, microsecond=0, tzinfo=None)


class PauseIn(BaseModel):
    starts_at: datetime
    ends_at: datetime
    reason: str | None = Field(default=None, max_length=120)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def _aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("informe o fuso (ex.: ...Z)")
        return v


class ReactionIn(BaseModel):
    emoji: str = Field(min_length=1, max_length=8)
    message: str | None = Field(default=None, max_length=80)
    occurrence_id: uuid.UUID | None = None


class OccurrenceOut(BaseModel):
    id: uuid.UUID
    local_date: date
    due_at: datetime
    status: str
    answered_at: datetime | None
    answer_source: str | None
    late_answer_at: datetime | None
    acknowledged_at: datetime | None
