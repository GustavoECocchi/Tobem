"""Rotas da família (autenticadas pelo JWT). Base: /v1/family."""
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from app.core.clock import utcnow
from app.core.db import get_session
from app.core.errors import DomainError
from app.core.security import current_user_id, member_of
from app.models import Alert, Device, Elder, ElderMember, Occurrence, Pause, Profile, Reaction
from app.schemas.family import (
    ElderCreate,
    ElderPatch,
    OccurrenceOut,
    PauseIn,
    ProfileIn,
    PushTokenIn,
    ReactionIn,
    ScheduleIn,
)
from app.services import alerts, health, occurrences, pairing
from app.services.occurrence_time import local_date_of

router = APIRouter(prefix="/v1/family", tags=["family"])


def _profile_or_error(session: Session, user_id: uuid.UUID) -> Profile:
    profile = session.get(Profile, user_id)
    if profile is None:
        raise DomainError("validation_error", "Crie seu perfil primeiro (POST /v1/family/profile).", 422)
    return profile


def _active_device(session: Session, elder_id: uuid.UUID) -> Device | None:
    return session.exec(
        select(Device).where(Device.elder_id == elder_id, Device.revoked_at == None)  # noqa: E711
    ).first()


def _active_pause(session: Session, elder_id: uuid.UUID, now: datetime) -> Pause | None:
    return occurrences.find_pause(session, elder_id, now)


def _summary(session: Session, elder: Elder, now: datetime) -> dict:
    device = _active_device(session, elder.id)
    today = local_date_of(now, elder.timezone)
    schedules = occurrences.active_schedules(session, elder.id, today)
    pause = _active_pause(session, elder.id, now)
    current = occurrences.current_or_next_schedule(session, elder.id, today)
    change = occurrences.scheduled_change(session, elder.id, today)
    return {
        "id": elder.id,
        "display_name": elder.display_name,
        "timezone": elder.timezone,
        "pronoun": elder.pronoun,
        "checkin_time": current.local_time.strftime("%H:%M") if current else None,
        "days_of_week": current.days_of_week if current else [],
        "scheduled_change": (
            {
                "checkin_time": change.local_time.strftime("%H:%M"),
                "days_of_week": change.days_of_week,
                "valid_from": change.valid_from,
            }
            if change
            else None
        ),
        "today": occurrences.today_state(session, elder, now),
        "pause": {"id": pause.id, "starts_at": pause.starts_at, "ends_at": pause.ends_at} if pause else None,
        "device": health.compute_health(device, bool(schedules)),
    }


@router.post("/profile", status_code=200)
def upsert_profile(body: ProfileIn, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    profile = session.get(Profile, user_id) or Profile(id=user_id, display_name=body.display_name)
    profile.display_name = body.display_name
    profile.phone = body.phone
    session.add(profile)
    session.commit()
    return {"id": profile.id, "display_name": profile.display_name, "phone": profile.phone}


@router.put("/push-token", status_code=204)
def set_push_token(body: PushTokenIn, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    profile = _profile_or_error(session, user_id)
    profile.push_token = body.push_token
    session.add(profile)
    session.commit()


@router.post("/elders", status_code=201)
def create_elder(body: ElderCreate, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    _profile_or_error(session, user_id)
    now = utcnow()
    elder = Elder(display_name=body.display_name, timezone=body.timezone, created_by=user_id, created_at=now)
    session.add(elder)
    session.flush()
    session.add(ElderMember(elder_id=elder.id, user_id=user_id, role="admin", receives_alerts=True))
    schedule = occurrences.replace_checkin_schedule(
        session, elder, local_time=body.checkin_time, days_of_week=occurrences.ALL_DAYS, user_id=user_id, now=now
    )
    session.commit()
    return {
        "id": elder.id,
        "display_name": elder.display_name,
        "checkin_schedule_id": schedule.id,
        "device": None,
    }


@router.get("/elders")
def list_elders(user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    now = utcnow()
    ids = session.exec(select(ElderMember.elder_id).where(ElderMember.user_id == user_id)).all()
    elders = session.exec(select(Elder).where(Elder.id.in_(ids))).all() if ids else []
    return [_summary(session, e, now) for e in elders]


@router.get("/elders/{elder_id}")
def get_elder(elder_id: uuid.UUID, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    elder, member = member_of(session, elder_id, user_id)
    data = _summary(session, elder, utcnow())
    data["settings"] = {
        "retry_interval_min": elder.retry_interval_min,
        "max_device_retries": elder.max_device_retries,
        "server_grace_min": elder.server_grace_min,
        "early_window_min": elder.early_window_min,
    }
    data["my_role"] = member.role
    return data


@router.patch("/elders/{elder_id}")
def patch_elder(elder_id: uuid.UUID, body: ElderPatch, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    elder, _ = member_of(session, elder_id, user_id, admin=True)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(elder, field, value)
    session.add(elder)
    session.commit()
    return {"id": elder.id, "display_name": elder.display_name}


@router.post("/elders/{elder_id}/pairing-codes", status_code=201)
def create_pairing_code(elder_id: uuid.UUID, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    elder, _ = member_of(session, elder_id, user_id, admin=True)
    row = pairing.create_code(session, elder, user_id, utcnow())
    session.commit()
    return {"code": row.code, "expires_at": row.expires_at}


@router.put("/elders/{elder_id}/checkin-schedule")
def put_checkin_schedule(elder_id: uuid.UUID, body: ScheduleIn, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    elder, _ = member_of(session, elder_id, user_id, admin=True)
    schedule = occurrences.replace_checkin_schedule(
        session, elder, local_time=body.local_time, days_of_week=body.days_of_week, user_id=user_id, now=utcnow()
    )
    session.commit()
    return {
        "id": schedule.id,
        "local_time": schedule.local_time.strftime("%H:%M"),
        "days_of_week": schedule.days_of_week,
        "valid_from": schedule.valid_from,
    }


@router.post("/elders/{elder_id}/pauses", status_code=201)
def create_pause(elder_id: uuid.UUID, body: PauseIn, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    elder, _ = member_of(session, elder_id, user_id)
    if body.ends_at <= body.starts_at:
        raise DomainError("validation_error", "O fim da folga precisa ser depois do começo.", 422)
    pause = occurrences.create_pause(
        session, elder, starts_at=body.starts_at, ends_at=body.ends_at, reason=body.reason, user_id=user_id
    )
    session.commit()
    return {"id": pause.id, "starts_at": pause.starts_at, "ends_at": pause.ends_at}


@router.delete("/elders/{elder_id}/pauses/{pause_id}", status_code=204)
def delete_pause(elder_id: uuid.UUID, pause_id: uuid.UUID, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    member_of(session, elder_id, user_id)
    pause = session.get(Pause, pause_id)
    if pause is None or pause.elder_id != elder_id:
        raise DomainError("not_found", "Folga não encontrada.", 404)
    if pause.cancelled_at is None:
        occurrences.cancel_pause(session, pause, utcnow())
    session.commit()


@router.get("/elders/{elder_id}/occurrences", response_model=list[OccurrenceOut])
def history(elder_id: uuid.UUID, from_: str | None = Query(default=None, alias="from"), to: str | None = None, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    from datetime import date

    elder, _ = member_of(session, elder_id, user_id)
    today = local_date_of(utcnow(), elder.timezone)
    try:
        start = date.fromisoformat(from_) if from_ else today - timedelta(days=29)
        end = date.fromisoformat(to) if to else today
    except ValueError as exc:
        raise DomainError("validation_error", "Datas devem ser AAAA-MM-DD.", 422) from exc
    rows = session.exec(
        select(Occurrence)
        .where(Occurrence.elder_id == elder_id, Occurrence.local_date >= start, Occurrence.local_date <= end)
        .order_by(Occurrence.local_date.desc())
    ).all()
    return rows


@router.post("/elders/{elder_id}/reactions", status_code=201)
def send_reaction(elder_id: uuid.UUID, body: ReactionIn, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    member_of(session, elder_id, user_id)
    reaction = Reaction(
        elder_id=elder_id,
        from_user_id=user_id,
        emoji=body.emoji,
        message=body.message,
        occurrence_id=body.occurrence_id,
    )
    session.add(reaction)
    session.commit()
    return {"id": reaction.id}


@router.get("/alerts")
def list_alerts(status: str = "open", user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    stmt = select(Alert).where(Alert.recipient_user_id == user_id).order_by(Alert.created_at.desc()).limit(50)
    rows = session.exec(stmt).all()
    out = []
    for a in rows:
        occ = session.get(Occurrence, a.occurrence_id) if a.occurrence_id else None
        acknowledged = (occ.acknowledged_at is not None) if occ else (a.opened_at is not None)
        if status == "open" and acknowledged:
            continue
        title, body = alerts.render_push(a)
        out.append(
            {
                "id": a.id,
                "type": a.type,
                "elder_id": a.elder_id,
                "occurrence_id": a.occurrence_id,
                "title": title,
                "body": body,
                "created_at": a.created_at,
                "acknowledged": acknowledged,
            }
        )
    return out


@router.post("/occurrences/{occurrence_id}/acknowledge")
def acknowledge(occurrence_id: uuid.UUID, user_id: uuid.UUID = Depends(current_user_id), session: Session = Depends(get_session)):
    occ = session.get(Occurrence, occurrence_id)
    if occ is None:
        raise DomainError("not_found", "Check-in não encontrado.", 404)
    elder, _ = member_of(session, occ.elder_id, user_id)
    now = utcnow()
    if occ.acknowledged_at is None:
        profile = _profile_or_error(session, user_id)
        occ.acknowledged_by = user_id
        occ.acknowledged_at = now
        session.add(occ)
        alerts.create_alerts(
            session, elder, "acknowledged", now, occurrence_id=occ.id,
            payload={"who": profile.display_name}, exclude_user=user_id,
        )
    session.commit()
    return {"occurrence_id": occ.id, "acknowledged_at": occ.acknowledged_at}
