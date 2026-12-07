import uuid
from datetime import datetime

from sqlmodel import Field, SQLModel

from app.core.clock import utcnow
from app.core.types import UTCDateTime


class Profile(SQLModel, table=True):
    """Familiar. O id é o id do usuário no Supabase Auth."""

    __tablename__ = "profiles"

    id: uuid.UUID = Field(primary_key=True)
    display_name: str
    phone: str | None = None
    push_token: str | None = None
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)
