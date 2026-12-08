import uuid
from datetime import date, datetime
from datetime import time as dtime

from sqlalchemy import CheckConstraint
from sqlmodel import Field, SQLModel

from app.core.clock import utcnow
from app.core.types import JSONType, UTCDateTime


class Schedule(SQLModel, table=True):
    """Agenda versionada. NUNCA dar UPDATE em local_time/days_of_week/payload:
    encerre a atual (valid_until, superseded_by) e crie uma nova."""

    __tablename__ = "schedules"
    __table_args__ = (
        CheckConstraint("kind in ('checkin')", name="schedules_kind"),
        # D21: quem criou a versão é a família (created_by) ou o celular do idoso (created_by_device), nunca os dois
        CheckConstraint(
            "(created_by IS NOT NULL AND created_by_device IS NULL)"
            " OR (created_by IS NULL AND created_by_device IS NOT NULL)",
            name="schedules_created_by_one",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    elder_id: uuid.UUID = Field(foreign_key="elders.id", ondelete="CASCADE")
    kind: str = "checkin"  # v2: 'medication'; v3: 'appointment'
    title: str = "Bom dia"
    local_time: dtime
    days_of_week: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6], sa_type=JSONType)  # 0 = domingo
    valid_from: date
    valid_until: date | None = None  # None = sem fim
    payload: dict = Field(default_factory=dict, sa_type=JSONType)
    superseded_by: uuid.UUID | None = Field(default=None, foreign_key="schedules.id")
    created_by: uuid.UUID | None = Field(default=None, foreign_key="profiles.id")
    created_by_device: uuid.UUID | None = Field(default=None, foreign_key="devices.id")
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)
