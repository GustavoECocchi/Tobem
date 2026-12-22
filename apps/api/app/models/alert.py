import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Index, UniqueConstraint, text
from sqlmodel import Field, SQLModel

from app.core.clock import utcnow
from app.core.types import JSONType, UTCDateTime

ALERT_TYPES = (
    "not_ok",
    "no_answer",
    "late_answer",
    "permission_lost",
    "device_silent",
    "acknowledged",
    "ok",
    "device_ready",
    "wake_time_set",
    "elder_left",
)
_ALERT_TYPES_SQL = ",".join(f"'{t}'" for t in ALERT_TYPES)


class Alert(SQLModel, table=True):
    __tablename__ = "alerts"
    __table_args__ = (
        # evita alerta duplicado da mesma ocorrência para a mesma pessoa
        UniqueConstraint("occurrence_id", "type", "recipient_user_id"),
        CheckConstraint(
            f"type in ({_ALERT_TYPES_SQL})",
            name="alerts_type",
        ),
        Index(
            "alerts_unsent",
            "created_at",
            postgresql_where=text("sent_at IS NULL"),
            sqlite_where=text("sent_at IS NULL"),
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    elder_id: uuid.UUID = Field(foreign_key="elders.id", ondelete="CASCADE")
    occurrence_id: uuid.UUID | None = Field(default=None, foreign_key="occurrences.id", ondelete="CASCADE")
    type: str
    recipient_user_id: uuid.UUID = Field(foreign_key="profiles.id")
    channel: str = "push"  # push | whatsapp (v1.1)
    payload: dict = Field(default_factory=dict, sa_type=JSONType)
    sent_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    attempts: int = 0
    last_error: str | None = None
    opened_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)
