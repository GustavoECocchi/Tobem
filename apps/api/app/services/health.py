"""Saúde do celular do idoso a partir do heartbeat (docs/08)."""
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.core.config import get_settings
from app.models import Alert, Device, Elder
from app.services import alerts
from app.services.occurrences import active_schedules, find_pause
from app.services.occurrence_time import local_date_of

CRITICAL_PERMISSIONS = ("notifications", "exact_alarm", "full_screen_intent")


def compute_health(device: Device | None, has_active_schedule: bool = True) -> dict:
    if device is None:
        return {"health": "critical", "issues": ["no_device"], "last_seen_at": None, "battery_pct": None}
    h = device.last_health or {}
    issues: list[str] = []
    critical = False
    for key, value in (h.get("permissions") or {}).items():
        if key in CRITICAL_PERMISSIONS and value != "granted":
            issues.append(f"{key}_off")
            critical = True
    if (h.get("permissions") or {}).get("battery_optimization_ignored") is False:
        issues.append("battery_optimization_on")
    if has_active_schedule and "next_alarm_at" in h and h.get("next_alarm_at") is None:
        issues.append("no_alarm_scheduled")
        critical = True
    if (h.get("pending_queue_size") or 0) > 5:
        issues.append("queue_backlog")
    if h.get("battery_pct") is not None and h["battery_pct"] < 15 and not h.get("charging"):
        issues.append("low_battery")
    status = "critical" if critical else ("warning" if issues else "ok")
    return {
        "health": status,
        "issues": issues,
        "last_seen_at": device.last_seen_at,
        "battery_pct": h.get("battery_pct"),
    }


def apply_heartbeat(session: Session, device: Device, data: dict, now: datetime) -> dict:
    """Guarda o heartbeat; permissão crítica que deixou de estar 'granted' dispara alerta."""
    previous = (device.last_health or {}).get("permissions") or {}
    current = data.get("permissions") or {}
    elder = session.get(Elder, device.elder_id)
    for key in CRITICAL_PERMISSIONS:
        if previous.get(key) == "granted" and key in current and current[key] != "granted":
            alerts.create_alerts(session, elder, "permission_lost", now, payload={"permission": key})
    device.last_health = data
    device.last_seen_at = now
    for field in ("app_version", "os_version"):
        if data.get(field):
            setattr(device, field, data[field])
    session.add(device)
    session.flush()
    has_schedule = bool(active_schedules(session, elder.id, local_date_of(now, elder.timezone)))
    return compute_health(device, has_schedule)


def detect_silent_devices(session: Session, now: datetime) -> int:
    """Worker, etapa 3: celular sem sinal há mais de N horas => alerta (no máximo 1 a cada 24 h)."""
    hours = get_settings().device_silent_hours
    cutoff = now - timedelta(hours=hours)
    devices = session.exec(select(Device).where(Device.revoked_at == None)).all()  # noqa: E711
    count = 0
    for device in devices:
        last = device.last_seen_at or device.paired_at
        if last >= cutoff:
            continue
        elder = session.get(Elder, device.elder_id)
        if find_pause(session, elder.id, now) is not None:
            continue
        recent = session.exec(
            select(Alert.id).where(
                Alert.elder_id == elder.id,
                Alert.type == "device_silent",
                Alert.created_at > now - timedelta(hours=24),
            )
        ).first()
        if recent:
            continue
        alerts.create_alerts(session, elder, "device_silent", now, payload={"hours": hours})
        count += 1
    return count

