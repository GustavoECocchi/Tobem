import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint
from sqlmodel import Field, SQLModel

from app.core.clock import utcnow
from app.core.types import UTCDateTime


class Elder(SQLModel, table=True):
    __tablename__ = "elders"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    display_name: str
    timezone: str = "America/Sao_Paulo"
    retry_interval_min: int = 10
    max_device_retries: int = 2
    server_grace_min: int = 35
    early_window_min: int = 180
    created_by: uuid.UUID = Field(foreign_key="profiles.id")
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)


class ElderMember(SQLModel, table=True):
    __tablename__ = "elder_members"
    __table_args__ = (CheckConstraint("role in ('admin','member')", name="elder_members_role"),)

    elder_id: uuid.UUID = Field(foreign_key="elders.id", primary_key=True, ondelete="CASCADE")
    user_id: uuid.UUID = Field(foreign_key="profiles.id", primary_key=True, ondelete="CASCADE")
    role: str
    receives_alerts: bool = True
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)
