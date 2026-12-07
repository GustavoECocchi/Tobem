import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint
from sqlmodel import Field, SQLModel

from app.core.clock import utcnow
from app.core.types import UTCDateTime


class Reaction(SQLModel, table=True):
    __tablename__ = "reactions"
    __table_args__ = (CheckConstraint("message is null or length(message) <= 80", name="reactions_msg_len"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    occurrence_id: uuid.UUID | None = Field(default=None, foreign_key="occurrences.id", ondelete="CASCADE")
    elder_id: uuid.UUID = Field(foreign_key="elders.id", ondelete="CASCADE")
    from_user_id: uuid.UUID = Field(foreign_key="profiles.id")
    emoji: str
    message: str | None = None
    seen_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)
