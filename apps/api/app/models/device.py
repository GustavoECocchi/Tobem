import uuid
from datetime import datetime

from sqlalchemy import Index, UniqueConstraint, text
from sqlmodel import Field, SQLModel

from app.core.clock import utcnow
from app.core.types import BigIntPK, JSONType, UTCDateTime


class Device(SQLModel, table=True):
    __tablename__ = "devices"
    # no máximo 1 dispositivo ativo por idoso
    __table_args__ = (
        Index(
            "devices_one_active_per_elder",
            "elder_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
            sqlite_where=text("revoked_at IS NULL"),
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    elder_id: uuid.UUID = Field(foreign_key="elders.id", ondelete="CASCADE")
    platform: str
    model: str | None = None
    os_version: str | None = None
    app_version: str | None = None
    push_token: str | None = None
    token_hash: str = Field(unique=True)  # sha256 do token; o token em si nunca é guardado
    last_seen_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    last_health: dict = Field(default_factory=dict, sa_type=JSONType)
    paired_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)
    revoked_at: datetime | None = Field(default=None, sa_type=UTCDateTime)


class PairingCode(SQLModel, table=True):
    __tablename__ = "pairing_codes"

    code: str = Field(primary_key=True)  # 6 dígitos
    elder_id: uuid.UUID = Field(foreign_key="elders.id", ondelete="CASCADE")
    created_by: uuid.UUID = Field(foreign_key="profiles.id")
    expires_at: datetime = Field(sa_type=UTCDateTime)
    used_at: datetime | None = Field(default=None, sa_type=UTCDateTime)
    used_by_device_id: uuid.UUID | None = Field(default=None, foreign_key="devices.id")


class DeviceEvent(SQLModel, table=True):
    __tablename__ = "device_events"
    __table_args__ = (UniqueConstraint("device_id", "client_event_id"),)

    id: int | None = Field(default=None, primary_key=True, sa_type=BigIntPK)
    device_id: uuid.UUID = Field(foreign_key="devices.id", ondelete="CASCADE")
    occurrence_id: uuid.UUID | None = Field(default=None, foreign_key="occurrences.id", ondelete="SET NULL")
    client_event_id: uuid.UUID  # gerado no celular: garante idempotência
    type: str
    payload: dict = Field(default_factory=dict, sa_type=JSONType)
    device_time: datetime | None = Field(default=None, sa_type=UTCDateTime)
    received_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)


class Consent(SQLModel, table=True):
    __tablename__ = "consents"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    elder_id: uuid.UUID = Field(foreign_key="elders.id", ondelete="CASCADE")
    device_id: uuid.UUID = Field(foreign_key="devices.id")
    terms_version: str
    text_hash: str
    accepted_at: datetime = Field(sa_type=UTCDateTime)
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)
