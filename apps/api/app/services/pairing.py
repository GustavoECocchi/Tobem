import secrets
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.errors import DomainError
from app.core.security import hash_token, new_device_token
from app.models import Device, Elder, PairingCode


def create_code(session: Session, elder: Elder, user_id, now: datetime) -> PairingCode:
    for _ in range(20):
        code = f"{secrets.randbelow(1_000_000):06d}"
        if session.get(PairingCode, code) is None:
            break
    else:  # pragma: no cover - praticamente impossível
        raise DomainError("internal_error", "Não foi possível gerar um código.", 500)
    row = PairingCode(
        code=code,
        elder_id=elder.id,
        created_by=user_id,
        expires_at=now + timedelta(minutes=get_settings().pairing_code_ttl_min),
    )
    session.add(row)
    session.flush()
    return row


def pair_device(
    session: Session,
    code: str,
    *,
    platform: str,
    model: str | None,
    os_version: str | None,
    app_version: str | None,
    push_token: str | None,
    now: datetime,
) -> tuple[Device, str, Elder]:
    row = session.get(PairingCode, code)
    if row is None:
        raise DomainError("pairing_code_invalid", "Código inválido. Confira os números.", 400)
    if row.used_at is not None:
        raise DomainError("pairing_code_used", "Este código já foi usado. Peça um novo ao familiar.", 400)
    if row.expires_at <= now:
        raise DomainError("pairing_code_expired", "Código expirado. Peça um novo ao familiar.", 400)

    # Parear um novo celular revoga o anterior (no máximo 1 ativo por idoso).
    previous = session.exec(
        select(Device).where(Device.elder_id == row.elder_id, Device.revoked_at == None)  # noqa: E711
    ).all()
    for old in previous:
        old.revoked_at = now
        session.add(old)
    session.flush()

    token = new_device_token()
    device = Device(
        elder_id=row.elder_id,
        platform=platform,
        model=model,
        os_version=os_version,
        app_version=app_version,
        push_token=push_token,
        token_hash=hash_token(token),
        last_seen_at=now,
        paired_at=now,
    )
    session.add(device)
    session.flush()
    row.used_at = now
    row.used_by_device_id = device.id
    session.add(row)
    session.flush()
    return device, token, session.get(Elder, row.elder_id)
