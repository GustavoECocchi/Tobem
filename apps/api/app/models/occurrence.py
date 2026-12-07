import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Index, UniqueConstraint, text
from sqlmodel import Field, SQLModel

from app.core.clock import utcnow
from app.core.types import UTCDateTime

STATUSES = ("pending", "answered_ok", "answered_not_ok", "no_answer", "skipped", "cancelled")


class Occurrence(SQLModel, table=True):
    """Um check-in de um dia. Chave natural: (schedule_id, local_date)."""

    __tablename__ = "occurrences"
    __table_args__ = (
        UniqueConstraint("schedule_id", "local_date"),
        CheckConstraint(
            "status in ('pending','answered_ok','answered_not_ok','no_answer','skipped','cancelled')",
            name="occurrences_status",
        ),
        Index(
            "occurrences_pending_deadline",
            "deadline_at",
            postgresql_where=text("status = 'pending'"),
            sqlite_where=text("status = 'pending'"),
        ),
        Index("occurrences_elder_date", "elder_id", "local_date"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    schedule_id: uuid.UUID = Field(foreign_key="schedules.id", ondelete="CASCADE")
    elder_id: uuid.UUID = Field(foreign_key="elders.id", ondelete="CASCADE")
    local_date: date
    due_at: datetime = Field(sa_type=UTCDateTime)
    deadline_at: datetime = Field(sa_type=UTCDateTime)
    status: str = "pending"
    answered_at: datetime | None = Field(default=None, sa_type=UTCDateTime)  # relógio do celular
    received_at: datetime | None = Field(default=None, sa_type=UTCDateTime)  # relógio do servidor
    answer_source: str | None = None  # alarm | early | app
    device_attempts: int = 0
    escalated_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    late_answer_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    acknowledged_by: uuid.UUID | None = Field(default=None, foreign_key="profiles.id")
    acknowledged_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)


class Pause(SQLModel, table=True):
    """Folga: períodos em que o check-in não é cobrado."""

    __tablename__ = "pauses"
    __table_args__ = (CheckConstraint("ends_at > starts_at", name="pauses_range"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    elder_id: uuid.UUID = Field(foreign_key="elders.id", ondelete="CASCADE")
    starts_at: datetime = Field(sa_type=UTCDateTime)
    ends_at: datetime = Field(sa_type=UTCDateTime)
    reason: str | None = None
    created_by_user: uuid.UUID | None = Field(default=None, foreign_key="profiles.id")
    created_by_device: uuid.UUID | None = Field(default=None, foreign_key="devices.id")
    cancelled_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)
