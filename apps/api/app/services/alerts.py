"""Criação e envio de alertas para a família."""
import logging
import uuid
from datetime import datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

import httpx
from sqlmodel import Session, select

from app.core.config import get_settings
from app.i18n import PUSH, name_ref, subject_ref
from app.models import Alert, Elder, ElderMember, Profile

log = logging.getLogger("tobem.alerts")
MAX_ATTEMPTS = 5
# Alertas: o familiar precisa agir (canal "alertas" do Android, prioridade alta). Todos os outros
# tipos são avisos (canal "avisos", prioridade normal): dá para silenciá-los sem perder os alertas.
HIGH_PRIORITY = {"not_ok", "no_answer", "device_silent", "permission_lost", "elder_left"}
CHANNEL_ALERTS = "alertas"
CHANNEL_NOTICES = "avisos"


class PushSender(Protocol):
    def send(self, token: str, title: str, body: str, data: dict, urgent: bool) -> None: ...


class LogPushSender:
    """Usado quando TOBEM_PUSH_ENABLED=false: só registra no log."""

    def send(self, token, title, body, data, urgent):
        log.info("PUSH (simulado) -> %s | %s | %s | %s", token, title, body, data)


def build_expo_message(token: str, title: str, body: str, data: dict, urgent: bool) -> dict:
    """Monta a mensagem do Expo Push. `urgent` (tipo em HIGH_PRIORITY) decide canal e prioridade."""
    return {
        "to": token,
        "title": title,
        "body": body,
        "data": data,
        "sound": "default",
        "priority": "high" if urgent else "default",
        "channelId": CHANNEL_ALERTS if urgent else CHANNEL_NOTICES,
    }


class ExpoPushSender:
    def __init__(self, url: str | None = None):
        self.url = url or get_settings().expo_push_url

    def send(self, token, title, body, data, urgent):
        message = build_expo_message(token, title, body, data, urgent)
        resp = httpx.post(self.url, json=message, timeout=10)
        resp.raise_for_status()
        result = resp.json().get("data", {})
        if isinstance(result, dict) and result.get("status") == "error":
            raise RuntimeError(result.get("message", "erro do Expo Push"))


def default_sender() -> PushSender:
    return ExpoPushSender() if get_settings().push_enabled else LogPushSender()


def recipients(session: Session, elder_id: uuid.UUID, exclude: uuid.UUID | None = None) -> list[ElderMember]:
    rows = session.exec(
        select(ElderMember).where(ElderMember.elder_id == elder_id, ElderMember.receives_alerts == True)  # noqa: E712
    ).all()
    return [m for m in rows if m.user_id != exclude]


def create_alerts(
    session: Session,
    elder: Elder,
    alert_type: str,
    now: datetime,
    occurrence_id: uuid.UUID | None = None,
    payload: dict | None = None,
    exclude_user: uuid.UUID | None = None,
) -> int:
    """Cria um alerta por familiar. Seguro para repetir: não duplica (ocorrência, tipo, pessoa)."""
    created = 0
    for member in recipients(session, elder.id, exclude_user):
        if occurrence_id is not None:
            exists = session.exec(
                select(Alert.id).where(
                    Alert.occurrence_id == occurrence_id,
                    Alert.type == alert_type,
                    Alert.recipient_user_id == member.user_id,
                )
            ).first()
            if exists:
                continue
        session.add(
            Alert(
                elder_id=elder.id,
                occurrence_id=occurrence_id,
                type=alert_type,
                recipient_user_id=member.user_id,
                payload={**(payload or {}), "elder_name": elder.display_name, "pronoun": elder.pronoun},
                created_at=now,
            )
        )
        created += 1
    session.flush()
    return created


def render_push(alert: Alert) -> tuple[str, str]:
    """Título e corpo do push. A variante e o pronome vêm do `payload`, gravados quando o alerta nasceu.

    Alerta antigo, sem variante: usa a primeira do tipo. Variante desconhecida também cai nela: um texto
    errado é melhor que uma exceção, que travaria o envio de todos os alertas da fila.
    """
    variants = PUSH[alert.type]
    p = alert.payload
    title_tpl, body_tpl = variants.get(p.get("variant", ""), next(iter(variants.values())))
    name = p.get("elder_name", "Seu familiar")
    pronoun = p.get("pronoun")
    values = {
        "name": name,
        "ref": name_ref(name, pronoun),
        "subject": subject_ref(name, pronoun),
        "time": p.get("wake_time", ""),
        "last_seen": p.get("last_seen_local") or "sem registro",
        "battery": f"{p['battery_pct']}%" if p.get("battery_pct") is not None else "desconhecida",
        "hours": p.get("hours", get_settings().device_silent_hours),
        "who": p.get("who", "Alguém da família"),
        "received": p.get("received_local") or "horário não informado",
    }
    return title_tpl.format(**values), body_tpl.format(**values)


def _due_for_retry(alert: Alert, now: datetime) -> bool:
    if alert.attempts == 0:
        return True
    return now >= alert.created_at + timedelta(seconds=30 * 2**alert.attempts)


def dispatch_pending(session: Session, sender: PushSender, now: datetime, limit: int = 100) -> int:
    """Envia alertas ainda não enviados. Falha de envio não derruba nada: tenta de novo com espera."""
    pending = session.exec(
        select(Alert)
        .where(Alert.sent_at == None, Alert.attempts < MAX_ATTEMPTS)  # noqa: E711
        .order_by(Alert.created_at)
        .limit(limit)
    ).all()
    sent = 0
    for alert in pending:
        if not _due_for_retry(alert, now):
            continue
        profile = session.get(Profile, alert.recipient_user_id)
        alert.attempts += 1
        if profile is None or not profile.push_token:
            alert.last_error = "sem_push_token"
            session.add(alert)
            continue
        title, body = render_push(alert)
        data = {"alert_id": str(alert.id), "type": alert.type, "elder_id": str(alert.elder_id)}
        try:
            sender.send(profile.push_token, title, body, data, alert.type in HIGH_PRIORITY)
            alert.sent_at = now
            alert.last_error = None
            sent += 1
        except Exception as exc:  # noqa: BLE001 - qualquer falha de rede entra na fila de nova tentativa
            alert.last_error = str(exc)[:200]
            log.warning("falha ao enviar alerta %s: %s", alert.id, exc)
        session.add(alert)
    session.flush()
    return sent


def local_hhmm(instant: datetime | None, tz: str) -> str | None:
    return instant.astimezone(ZoneInfo(tz)).strftime("%H:%M") if instant else None
