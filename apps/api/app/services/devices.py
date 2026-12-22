"""Celular pronto (D19): dispositivo ativo com consentimento registrado.

"Pronto desde" é o `created_at` do primeiro consentimento do dispositivo: relógio do servidor.
Nunca use o `accepted_at`, que vem do celular e pode estar errado.
"""
import uuid
from datetime import datetime

from sqlalchemy import func, update
from sqlmodel import Session, select

from app.models import Consent, Device, Elder, Schedule
from app.services import alerts


def active_device(session: Session, elder_id: uuid.UUID) -> Device | None:
    return session.exec(
        select(Device).where(Device.elder_id == elder_id, Device.revoked_at == None)  # noqa: E711
    ).first()


def ready_since(session: Session, device: Device) -> datetime | None:
    """Quando o dispositivo ficou pronto (1º consentimento, hora do servidor); None se nunca consentiu."""
    return session.exec(
        select(Consent.created_at).where(Consent.device_id == device.id).order_by(Consent.created_at).limit(1)
    ).first()


def elder_ready_since(session: Session, elder_id: uuid.UUID) -> datetime | None:
    """Desde quando o idoso tem celular pronto; None se não tem (sem celular, revogado ou sem consentimento)."""
    device = active_device(session, elder_id)
    return ready_since(session, device) if device is not None else None


def ready_since_by_elder(session: Session) -> dict[uuid.UUID, datetime]:
    """O mesmo de `elder_ready_since` para todos os idosos de uma vez (usado pelo worker)."""
    rows = session.exec(
        select(Device.elder_id, func.min(Consent.created_at))
        .join(Consent, Consent.device_id == Device.id)
        .where(Device.revoked_at == None)  # noqa: E711
        .group_by(Device.elder_id)
    ).all()
    return {elder_id: since for elder_id, since in rows}


def register_consent(
    session: Session, device: Device, *, terms_version: str, text_hash: str, accepted_at: datetime, now: datetime
) -> bool:
    """Registra o aceite do idoso. No primeiro aceite do dispositivo, avisa a família com `device_ready`.

    Devolve True se foi o primeiro. Reenviar o consentimento guarda o registro, mas não avisa de novo:
    `create_alerts` só evita duplicata com `occurrence_id`, e o `device_ready` não tem.

    O corpo do aviso depende de o idoso já ter agenda (D21): sem agenda ("no_schedule", o caso comum) ainda
    falta ele escolher a hora; com agenda ("has_schedule", celular trocado) o bom dia segue no próximo horário.
    A variante é decidida agora e fica no `payload`.
    """
    first = ready_since(session, device) is None
    session.add(
        Consent(
            elder_id=device.elder_id,
            device_id=device.id,
            terms_version=terms_version,
            text_hash=text_hash,
            accepted_at=accepted_at,
            created_at=now,
        )
    )
    session.flush()
    if first:
        has_schedule = session.exec(
            select(Schedule.id).where(Schedule.elder_id == device.elder_id, Schedule.kind == "checkin").limit(1)
        ).first()
        alerts.create_alerts(
            session,
            session.get(Elder, device.elder_id),
            "device_ready",
            now,
            payload={"variant": "has_schedule" if has_schedule else "no_schedule"},
        )
    return first


def leave(session: Session, device: Device, now: datetime) -> None:
    """D38: o idoso diz não ao termo ou para de usar. Revoga o celular e avisa a família uma vez.

    O `UPDATE` condicional decide quem avisa quando dois pedidos passam juntos por `current_device`:
    só o que de fato revogou cria o alerta. Histórico, agenda e consentimentos ficam (D12).
    """
    revoked = session.exec(
        update(Device).where(Device.id == device.id, Device.revoked_at == None).values(revoked_at=now)  # noqa: E711
    )
    if revoked.rowcount == 0:
        return
    variant = "declined" if ready_since(session, device) is None else "stopped"
    alerts.create_alerts(
        session, session.get(Elder, device.elder_id), "elder_left", now, payload={"variant": variant}
    )
