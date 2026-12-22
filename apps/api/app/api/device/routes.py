"""Rotas do celular do idoso (autenticadas pelo token de dispositivo). Base: /v1/device."""
import hashlib
import json
import uuid

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.db import get_session
from app.core.errors import DomainError
from app.core.security import current_device
from app.models import Device, DeviceEvent, Elder, Pause, Reaction
from app.schemas.device import (
    AnswerIn,
    CheckinScheduleIn,
    ConsentIn,
    ElderPronounIn,
    EventsIn,
    HeartbeatIn,
    PairIn,
)
from app.services import devices, elders, health, occurrences, pairing
from app.services.occurrence_time import end_of_local_day, local_date_of

router = APIRouter(prefix="/v1/device", tags=["device"])


def _require_consent(session: Session, device: Device) -> None:
    if devices.ready_since(session, device) is None:
        raise DomainError("consent_required", "O idoso precisa aceitar o termo antes de começar.", 403)


@router.post("/pair")
def pair(body: PairIn, session: Session = Depends(get_session)):
    now = utcnow()
    device, token, elder = pairing.pair_device(
        session,
        body.code,
        platform=body.platform,
        model=body.model,
        os_version=body.os_version,
        app_version=body.app_version,
        push_token=body.push_token,
        now=now,
    )
    family = elders.family_names(session, elder.id)
    session.commit()
    return {
        "device_id": device.id,
        "device_token": token,  # mostrado uma única vez
        "elder": {"id": elder.id, "display_name": elder.display_name},
        "family_names": family,
        "consent_required": True,
        "terms_version": get_settings().terms_version,
    }


@router.post("/consent", status_code=204)
def consent(body: ConsentIn, device: Device = Depends(current_device), session: Session = Depends(get_session)):
    devices.register_consent(
        session,
        device,
        terms_version=body.terms_version,
        text_hash=body.text_hash,
        accepted_at=body.accepted_at,
        now=utcnow(),
    )
    session.commit()


@router.post("/leave", status_code=204)
def leave(device: Device = Depends(current_device), session: Session = Depends(get_session)):
    """D38: o idoso não quer (mais) usar. Sem exigir consentimento: dizer não ao termo é um dos usos."""
    devices.leave(session, device, utcnow())
    session.commit()


@router.get("/schedule")
def get_schedule(
    response: Response,
    if_none_match: str | None = Header(default=None),
    device: Device = Depends(current_device),
    session: Session = Depends(get_session),
):
    _require_consent(session, device)
    now = utcnow()
    elder = session.get(Elder, device.elder_id)
    today = local_date_of(now, elder.timezone)
    schedules = occurrences.active_schedules(session, elder.id, today)
    upcoming = occurrences.upcoming_schedule(session, elder.id, today)  # D20: o alarme de amanhã
    pauses = session.exec(
        select(Pause).where(Pause.elder_id == elder.id, Pause.cancelled_at == None, Pause.ends_at > now)  # noqa: E711
    ).all()
    answered = []
    for s in schedules:
        occ = session.exec(
            select(occurrences.Occurrence).where(
                occurrences.Occurrence.schedule_id == s.id, occurrences.Occurrence.local_date == today
            )
        ).first()
        if occ and occ.status in ("answered_ok", "answered_not_ok"):
            answered.append({"schedule_id": str(s.id), "local_date": today.isoformat(), "status": occ.status})
    payload = {
        "elder": {"display_name": elder.display_name, "timezone": elder.timezone},
        "params": {
            "retry_interval_min": elder.retry_interval_min,
            "max_device_retries": elder.max_device_retries,
            "early_window_min": elder.early_window_min,
        },
        "schedules": [
            {
                "id": str(s.id),
                "kind": s.kind,
                "title": s.title,
                "local_time": s.local_time.strftime("%H:%M"),
                "days_of_week": s.days_of_week,
                "valid_from": s.valid_from.isoformat(),
                "valid_until": s.valid_until.isoformat() if s.valid_until else None,
            }
            for s in [*schedules, *([upcoming] if upcoming else [])]
        ],
        "pauses": [{"id": str(p.id), "starts_at": p.starts_at.isoformat(), "ends_at": p.ends_at.isoformat()} for p in pauses],
        "answered": answered,
        "family": elders.family_contacts(session, elder.id),
    }
    etag = '"' + hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16] + '"'
    if if_none_match == etag:
        return Response(status_code=304, headers={"ETag": etag})
    response.headers["ETag"] = etag
    return payload


@router.patch("/elder")
def patch_elder(body: ElderPronounIn, device: Device = Depends(current_device), session: Session = Depends(get_session)):
    """O idoso escolhe como a família se refere a ele nos avisos (D23). É a primeira pergunta do
    questionário, antes da hora, para o aviso `wake_time_set` já sair com o artigo certo."""
    _require_consent(session, device)
    elders.set_pronoun(session, session.get(Elder, device.elder_id), body.pronoun)
    session.commit()
    return {"pronoun": body.pronoun}


@router.put("/checkin-schedule")
def put_checkin_schedule(
    body: CheckinScheduleIn, device: Device = Depends(current_device), session: Session = Depends(get_session)
):
    """O idoso escolhe ou muda a hora em que acorda (D21). Repetir a mesma hora não muda nada (`changed: false`)."""
    _require_consent(session, device)
    now = utcnow()
    schedule, changed = occurrences.set_wake_time(
        session, device, local_time=body.local_time, days_of_week=body.days_of_week, now=now
    )
    today = occurrences.today_wake_time(session, device.elder_id, now)
    session.commit()
    return {
        "id": schedule.id,
        "local_time": schedule.local_time.strftime("%H:%M"),
        "days_of_week": schedule.days_of_week,
        "valid_from": schedule.valid_from,
        "changed": changed,
        "today_time": today.strftime("%H:%M") if today else None,
    }


@router.post("/answers")
def post_answer(body: AnswerIn, device: Device = Depends(current_device), session: Session = Depends(get_session)):
    _require_consent(session, device)
    for attempt in range(2):
        try:
            result = occurrences.apply_answer(
                session,
                device,
                client_event_id=body.client_event_id,
                schedule_id=body.schedule_id,
                local_date=body.local_date,
                answer=body.answer,
                answered_at=body.answered_at,
                source=body.source,
                attempt=body.attempt,
                now=utcnow(),
            )
            session.commit()
            return result
        except IntegrityError:
            # duas escritas ao mesmo tempo (ex.: worker criou a ocorrência junto). Tenta de novo uma vez.
            session.rollback()
            if attempt == 1:
                raise


@router.post("/pauses", status_code=201)
def post_pause(device: Device = Depends(current_device), session: Session = Depends(get_session)):
    """Idoso ativa a folga do dia (até a meia-noite local)."""
    _require_consent(session, device)
    now = utcnow()
    elder = session.get(Elder, device.elder_id)
    pause = occurrences.create_pause(
        session,
        elder,
        starts_at=now,
        ends_at=end_of_local_day(now, elder.timezone),
        reason="Folga pedida no celular",
        device_id=device.id,
    )
    session.commit()
    return {"id": pause.id, "starts_at": pause.starts_at, "ends_at": pause.ends_at}


@router.post("/events")
def post_events(body: EventsIn, device: Device = Depends(current_device), session: Session = Depends(get_session)):
    accepted = 0
    for ev in body.events:
        exists = session.exec(
            select(DeviceEvent.id).where(DeviceEvent.device_id == device.id, DeviceEvent.client_event_id == ev.client_event_id)
        ).first()
        if exists:
            continue
        session.add(
            DeviceEvent(
                device_id=device.id,
                occurrence_id=ev.occurrence_id,
                client_event_id=ev.client_event_id,
                type=ev.type,
                payload=ev.payload,
                device_time=ev.device_time,
                received_at=utcnow(),
            )
        )
        accepted += 1
    session.commit()
    return {"accepted": accepted, "duplicates": len(body.events) - accepted}


@router.post("/heartbeat")
def post_heartbeat(body: HeartbeatIn, device: Device = Depends(current_device), session: Session = Depends(get_session)):
    result = health.apply_heartbeat(session, device, body.model_dump(mode="json"), utcnow())
    session.commit()
    return {"health": result["health"], "issues": result["issues"]}


@router.get("/reactions/latest")
def latest_reaction(device: Device = Depends(current_device), session: Session = Depends(get_session)):
    return {"reaction": occurrences.latest_unseen_reaction(session, device.elder_id)}


@router.post("/reactions/{reaction_id}/seen", status_code=204)
def reaction_seen(reaction_id: uuid.UUID, device: Device = Depends(current_device), session: Session = Depends(get_session)):
    reaction = session.get(Reaction, reaction_id)
    if reaction is None or reaction.elder_id != device.elder_id:
        raise DomainError("not_found", "Reação não encontrada.", 404)
    if reaction.seen_at is None:
        reaction.seen_at = utcnow()
        session.add(reaction)
        session.commit()

