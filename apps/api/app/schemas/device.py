import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class PairIn(BaseModel):
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    platform: Literal["android", "ios"] = "android"
    model: str | None = Field(default=None, max_length=80)
    os_version: str | None = Field(default=None, max_length=30)
    app_version: str | None = Field(default=None, max_length=30)
    push_token: str | None = Field(default=None, max_length=200)


class ConsentIn(BaseModel):
    terms_version: str
    text_hash: str = Field(min_length=8, max_length=128)
    accepted_at: datetime


class AnswerIn(BaseModel):
    client_event_id: uuid.UUID
    schedule_id: uuid.UUID
    local_date: date
    answer: Literal["ok", "not_ok"]
    answered_at: datetime
    source: Literal["alarm", "early", "app"] = "alarm"
    attempt: int = Field(default=1, ge=1, le=10)


class EventIn(BaseModel):
    client_event_id: uuid.UUID
    type: str = Field(min_length=1, max_length=60)
    occurrence_id: uuid.UUID | None = None
    payload: dict = Field(default_factory=dict)
    device_time: datetime | None = None


class EventsIn(BaseModel):
    events: list[EventIn] = Field(max_length=200)


class HeartbeatIn(BaseModel):
    app_version: str | None = None
    os_version: str | None = None
    battery_pct: int | None = Field(default=None, ge=0, le=100)
    charging: bool | None = None
    permissions: dict[str, str | bool] = Field(default_factory=dict)
    next_alarm_at: datetime | None = None
    pending_queue_size: int = Field(default=0, ge=0)


class ElderPronounIn(BaseModel):
    """D23: como a família se refere ao idoso nos avisos. `null` = só o nome. Obrigatório: `{}` é 422."""

    pronoun: Literal["she", "he"] | None
