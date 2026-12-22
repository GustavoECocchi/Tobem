"""Regras do check-in diário. O servidor é a fonte da verdade (docs/03 e docs/06)."""
import uuid
from datetime import date, datetime, timedelta
from datetime import time as dtime

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError  # noqa: F401  (re-exportado para as rotas)
from sqlmodel import Session, select

from app.core.errors import DomainError
from app.i18n import spoken_time
from app.models import Device, DeviceEvent, Elder, Occurrence, Pause, Reaction, Schedule
from app.services import alerts, devices
from app.services.occurrence_time import compute_deadline, compute_due_at, local_date_of

ANSWERS = {"ok": "answered_ok", "not_ok": "answered_not_ok"}
ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]


def sun0(d: date) -> int:
    """Dia da semana com domingo = 0 (igual ao banco)."""
    return (d.weekday() + 1) % 7


def schedule_applies(s: Schedule, d: date) -> bool:
    if d < s.valid_from or (s.valid_until is not None and d > s.valid_until):
        return False
    return sun0(d) in s.days_of_week


def active_schedules(session: Session, elder_id: uuid.UUID, on_date: date) -> list[Schedule]:
    rows = session.exec(
        select(Schedule).where(
            Schedule.elder_id == elder_id,
            Schedule.kind == "checkin",
            Schedule.valid_from <= on_date,
        )
    ).all()
    return [s for s in rows if s.valid_until is None or s.valid_until >= on_date]


def latest_checkin_schedule(session: Session, elder_id: uuid.UUID) -> Schedule | None:
    """A versão mais recente da agenda de check-in: a única que nenhuma outra substituiu."""
    return session.exec(
        select(Schedule)
        .where(Schedule.elder_id == elder_id, Schedule.kind == "checkin", Schedule.superseded_by == None)  # noqa: E711
        .order_by(Schedule.valid_from.desc(), Schedule.created_at.desc())
    ).first()


def upcoming_schedule(session: Session, elder_id: uuid.UUID, on_date: date) -> Schedule | None:
    """A versão mais recente que só começa depois de `on_date` (D20: a troca vale a partir de amanhã).

    Ignora versões substituídas antes de começar (`valid_until < valid_from`): nunca valeram.
    """
    return session.exec(
        select(Schedule)
        .where(
            Schedule.elder_id == elder_id,
            Schedule.kind == "checkin",
            Schedule.valid_from > on_date,
            or_(Schedule.valid_until == None, Schedule.valid_until >= Schedule.valid_from),  # noqa: E711
        )
        .order_by(Schedule.valid_from.desc(), Schedule.created_at.desc())
    ).first()


def current_or_next_schedule(session: Session, elder_id: uuid.UUID, on_date: date) -> Schedule | None:
    """A agenda que vale hoje ou, se ainda não começou (criada depois do horário), a próxima."""
    active = active_schedules(session, elder_id, on_date)
    if active:
        return active[0]
    return upcoming_schedule(session, elder_id, on_date)


def _same_timing(a: Schedule, b: Schedule) -> bool:
    return a.local_time == b.local_time and sorted(a.days_of_week) == sorted(b.days_of_week)


def scheduled_change(session: Session, elder_id: uuid.UUID, on_date: date) -> Schedule | None:
    """A troca marcada para depois de hoje: a versão que começa depois de hoje, desde que já haja
    uma valendo hoje. Sem nenhuma valendo hoje (1ª hora que só começa amanhã) não é uma troca.
    Também não é uma troca a versão que repete o horário e os dias da que vale hoje (o idoso mudou
    e voltou atrás no mesmo dia): o painel não mostra uma "troca" para o mesmo horário."""
    active = active_schedules(session, elder_id, on_date)
    if not active:
        return None
    upcoming = upcoming_schedule(session, elder_id, on_date)
    if upcoming is None or _same_timing(active[0], upcoming):
        return None
    return upcoming


def find_pause(session: Session, elder_id: uuid.UUID, instant: datetime) -> Pause | None:
    return session.exec(
        select(Pause).where(
            Pause.elder_id == elder_id,
            Pause.cancelled_at == None,  # noqa: E711
            Pause.starts_at <= instant,
            Pause.ends_at > instant,
        )
    ).first()


def ensure_occurrence(
    session: Session, elder: Elder, schedule: Schedule, local_date: date
) -> tuple[Occurrence, bool]:
    """Devolve a ocorrência do dia, criando se preciso. Idempotente."""
    existing = session.exec(
        select(Occurrence).where(Occurrence.schedule_id == schedule.id, Occurrence.local_date == local_date)
    ).first()
    if existing:
        return existing, False
    due = compute_due_at(local_date, schedule.local_time, elder.timezone)
    occ = Occurrence(
        schedule_id=schedule.id,
        elder_id=elder.id,
        local_date=local_date,
        due_at=due,
        deadline_at=compute_deadline(due, elder.server_grace_min),
        status="skipped" if find_pause(session, elder.id, due) else "pending",
    )
    session.add(occ)
    session.flush()
    return occ, True


def materialize(session: Session, now: datetime) -> int:
    """Worker, etapa 1: cria as ocorrências de hoje e amanhã (hora local de cada idoso).

    D19: sem celular pronto ninguém é cobrado. Não nasce ocorrência para idoso sem celular pronto,
    nem com `due_at` anterior ao "pronto desde": ela nasceria já vencida e o worker avisaria "não
    respondeu" logo depois de "o bom dia começa no próximo horário".
    """
    created = 0
    elders = {e.id: e for e in session.exec(select(Elder)).all()}
    ready = devices.ready_since_by_elder(session)
    schedules = session.exec(select(Schedule).where(Schedule.kind == "checkin")).all()
    for s in schedules:
        elder = elders.get(s.elder_id)
        since = ready.get(s.elder_id)
        if elder is None or since is None:
            continue
        today = local_date_of(now, elder.timezone)
        for d in (today, today + timedelta(days=1)):
            if schedule_applies(s, d) and compute_due_at(d, s.local_time, elder.timezone) >= since:
                _, was_created = ensure_occurrence(session, elder, s, d)
                created += int(was_created)
    return created


def escalate_overdue(session: Session, now: datetime) -> int:
    """Worker, etapa 2: prazo vencido e ainda pendente => 'no_answer' + alerta.

    Rede de segurança: se a agenda da ocorrência não vale mais na `local_date` dela (versão
    encerrada, dado antigo, bug futuro), a ocorrência é cancelada sem alerta e não conta como
    escalada. Nenhum caminho pode gerar "não respondeu" para uma versão que já não valia.

    D19: o mesmo vale se, no horário da ocorrência, não havia celular pronto (celular revogado, ou
    trocado depois do horário): cancelada, sem alerta, fora da contagem.
    """
    overdue = session.exec(
        select(Occurrence)
        .where(Occurrence.status == "pending", Occurrence.deadline_at < now)
        .with_for_update(skip_locked=True)
        .limit(200)
    ).all()
    escalated = 0
    for occ in overdue:
        schedule = session.get(Schedule, occ.schedule_id)
        if schedule is None or not schedule_applies(schedule, occ.local_date):
            occ.status = "cancelled"
            session.add(occ)
            continue
        elder = session.get(Elder, occ.elder_id)
        device = devices.active_device(session, occ.elder_id)
        since = devices.ready_since(session, device) if device is not None else None
        if since is None or since > occ.due_at:
            occ.status = "cancelled"
            session.add(occ)
            continue
        occ.status = "no_answer"
        occ.escalated_at = now
        session.add(occ)
        alerts.create_alerts(
            session,
            elder,
            "no_answer",
            now,
            occurrence_id=occ.id,
            payload={
                "last_seen_local": alerts.local_hhmm(device.last_seen_at, elder.timezone),
                "battery_pct": (device.last_health or {}).get("battery_pct"),
            },
        )
        escalated += 1
    session.flush()
    return escalated


def apply_answer(
    session: Session,
    device: Device,
    *,
    client_event_id: uuid.UUID,
    schedule_id: uuid.UUID,
    local_date: date,
    answer: str,
    answered_at: datetime,
    source: str,
    attempt: int,
    now: datetime,
) -> dict:
    """Aplica 👍/👎 vindo do celular. Idempotente por client_event_id.

    D17: nenhuma resposta do idoso é recusada e nenhum 👎 se perde. Só a agenda de outro idoso dá 404.
    A agenda pode já não valer no dia (ex.: o celular com uma agenda desatualizada tocou no horário
    antigo): a ocorrência é criada se preciso e respondida na mesma transação. O pior estado vence: 👎 depois
    de 👍 vira `answered_not_ok`; depois de `answered_not_ok` nada muda (a família já foi avisada).
    """
    prior = session.exec(
        select(DeviceEvent).where(
            DeviceEvent.device_id == device.id, DeviceEvent.client_event_id == client_event_id
        )
    ).first()
    if prior is not None and prior.occurrence_id is not None:
        occ = session.get(Occurrence, prior.occurrence_id)
        return _answer_result(session, device, occ, late=bool(prior.payload.get("late")))

    schedule = session.get(Schedule, schedule_id)
    if schedule is None or schedule.elder_id != device.elder_id:
        raise DomainError("not_found", "Agenda não encontrada.", 404)
    elder = session.get(Elder, device.elder_id)

    occ, _ = ensure_occurrence(session, elder, schedule, local_date)
    previous = occ.status
    late = previous == "no_answer"
    # `answered_not_ok` é o estado final; 👍 sobre 👍 também não muda nada.
    applied = not (previous == "answered_not_ok" or (previous == "answered_ok" and answer == "ok"))

    if applied:
        _record_answer(occ, ANSWERS[answer], answered_at, now, source, attempt)
        if late:
            occ.late_answer_at = now
        _notify_answer(session, elder, occ, answer, late, now)

    session.add(occ)
    session.add(
        DeviceEvent(
            device_id=device.id,
            occurrence_id=occ.id,
            client_event_id=client_event_id,
            type=f"answer_{answer}",
            payload={"late": late, "applied": applied, "attempt": attempt, "source": source},
            device_time=answered_at,
            received_at=now,
        )
    )
    session.flush()
    return _answer_result(session, device, occ, late=late)


def _notify_answer(session: Session, elder: Elder, occ: Occurrence, answer: str, late: bool, now: datetime) -> None:
    """D18: toda resposta aplicada avisa a família, com um único alerta por resposta.

    👎 (de qualquer estado) => `not_ok`; 👍 vindo de `no_answer` => `late_answer`; 👍 dos demais
    estados => `ok`. O 👎 atrasado não gera `late_answer` junto: o `not_ok` já diz tudo.
    A hora dos avisos de 👍 é a do servidor (`now`, que vira `received_at`), nunca a do celular,
    que pode estar errada (docs/03, "Sem internet").
    """
    if answer == "not_ok":
        alerts.create_alerts(session, elder, "not_ok", now, occurrence_id=occ.id)
        return
    received = {"received_local": alerts.local_hhmm(now, elder.timezone)}
    alert_type = "late_answer" if late else "ok"
    alerts.create_alerts(session, elder, alert_type, now, occurrence_id=occ.id, payload=received)


def _record_answer(occ: Occurrence, status: str, answered_at, now, source: str, attempt: int) -> None:
    occ.status = status
    occ.answered_at = answered_at
    occ.received_at = now
    occ.answer_source = source
    occ.device_attempts = max(occ.device_attempts, attempt)


def _answer_result(session: Session, device: Device, occ: Occurrence, late: bool) -> dict:
    reaction = latest_unseen_reaction(session, device.elder_id)
    return {
        "occurrence_id": occ.id,
        "status": occ.status,
        "late": late,
        "latest_reaction": reaction,
    }


def latest_unseen_reaction(session: Session, elder_id: uuid.UUID) -> dict | None:
    from app.models import Profile

    reaction = session.exec(
        select(Reaction)
        .where(Reaction.elder_id == elder_id, Reaction.seen_at == None)  # noqa: E711
        .order_by(Reaction.created_at.desc())
    ).first()
    if reaction is None:
        return None
    sender = session.get(Profile, reaction.from_user_id)
    return {
        "id": reaction.id,
        "emoji": reaction.emoji,
        "message": reaction.message,
        "from": sender.display_name if sender else None,
    }


def replace_checkin_schedule(
    session: Session,
    elder: Elder,
    *,
    local_time: dtime,
    days_of_week: list[int],
    user_id: uuid.UUID | None = None,
    device_id: uuid.UUID | None = None,
    now: datetime,
) -> Schedule:
    """Muda horário/dias SEM editar a agenda antiga: encerra e cria uma nova versão.

    Quem criou a versão é um familiar (`user_id`) ou o celular do idoso (`device_id`): exatamente um.
    Na v1 quem escolhe a hora é o idoso (D21) e `set_wake_time` é o caminho; a família não chega aqui.

    D20: toda troca vale a partir do dia seguinte e o bom dia de hoje não muda, nem com o alarme
    tocando: o idoso nunca é surpreendido por algo que não sabia que tinha que fazer, e sem push de
    sincronização o celular pode não saber da troca a tempo. Para mudar só hoje existe a folga.
    A exceção (D21, D24) é enquanto nenhuma versão vale hoje, isto é, nenhum bom dia começou: a primeira
    hora e as correções dela seguem a regra da primeira vez, porque ainda não há nada a mudar. A hora vale
    hoje se o horário ainda não passou e hoje está em `days_of_week`; senão, amanhã. Depois que uma versão
    vale hoje, toda troca segue a D20.

    Invariante: em qualquer data vale no máximo uma agenda de check-in por idoso, e só a
    versão mais recente tem `superseded_by IS NULL`. Em agendas existentes só `valid_until`
    e `superseded_by` mudam (D12, D16).
    """
    if (user_id is None) == (device_id is None):
        raise ValueError("informe exatamente um autor da agenda: user_id ou device_id")
    today = local_date_of(now, elder.timezone)

    # A versão a substituir é a mais recente, mesmo que ainda nem tenha começado a valer.
    latest = latest_checkin_schedule(session, elder.id)

    # Nenhuma versão vale hoje só antes do primeiro bom dia: as versões nunca são apagadas e cada troca
    # encerra a anterior no dia de antes da nova (D16). `active_schedules` ignora `days_of_week`, e é o certo.
    if not active_schedules(session, elder.id, today):
        first_due_today = compute_due_at(today, local_time, elder.timezone)
        start_today = first_due_today > now and sun0(today) in days_of_week
        valid_from = today if start_today else today + timedelta(days=1)
    else:
        valid_from = today + timedelta(days=1)

    new = Schedule(
        elder_id=elder.id,
        kind="checkin",
        title=latest.title if latest else "Bom dia",
        local_time=local_time,
        days_of_week=sorted(set(days_of_week)),
        valid_from=valid_from,
        created_by=user_id,
        created_by_device=device_id,
        created_at=now,
    )
    session.add(new)
    session.flush()

    # Encerra toda versão que ainda valeria a partir de `valid_from` (inclusive as que ainda não
    # começaram: ficam com valid_until < valid_from, ou seja, nunca valeram).
    last_valid_day = valid_from - timedelta(days=1)
    for old in session.exec(
        select(Schedule).where(Schedule.elder_id == elder.id, Schedule.kind == "checkin", Schedule.id != new.id)
    ).all():
        if old.valid_until is None or old.valid_until > last_valid_day:
            old.valid_until = last_valid_day
            session.add(old)
            _cancel_open_after(session, old)
    if latest is not None:
        latest.superseded_by = new.id
        session.add(latest)
    session.flush()
    return new


def today_wake_time(session: Session, elder_id: uuid.UUID, now: datetime) -> dtime | None:
    """A hora do bom dia de hoje, no dia do idoso, ou `None` se hoje não há (D41)."""
    today = local_date_of(now, session.get(Elder, elder_id).timezone)
    applying = [s for s in active_schedules(session, elder_id, today) if schedule_applies(s, today)]
    return applying[0].local_time if applying else None


def set_wake_time(
    session: Session,
    device: Device,
    *,
    local_time: dtime,
    days_of_week: list[int] = ALL_DAYS,
    now: datetime,
) -> tuple[Schedule, bool]:
    """O idoso escolhe ou muda, pelo celular, a hora em que acorda (D21). Devolve `(agenda, mudou)`.

    Idempotente (regra 3 do CLAUDE.md): se a versão mais recente já tem o mesmo horário e os mesmos dias,
    não cria versão nem alerta e devolve `(mais_recente, False)`. Senão cria a nova versão e avisa a família
    com `wake_time_set`, cujo `payload` traz a hora já falada e a variante do texto. Enquanto nenhum bom dia
    começou (nenhuma versão vale hoje), a hora vale hoje se ainda não passou, mesmo sendo uma correção (D24),
    e o aviso é o de primeira hora (`first_today` ou `first_tomorrow`); com um bom dia valendo hoje, a troca
    vale a partir de amanhã (D20) e o aviso é `change`.
    """
    elder = session.get(Elder, device.elder_id)
    days = sorted(set(days_of_week))
    latest = latest_checkin_schedule(session, elder.id)
    if latest is not None and latest.local_time == local_time and sorted(latest.days_of_week) == days:
        return latest, False

    today = local_date_of(now, elder.timezone)
    had_good_morning_today = bool(active_schedules(session, elder.id, today))  # o estado de antes da versão nova
    schedule = replace_checkin_schedule(
        session, elder, local_time=local_time, days_of_week=days, device_id=device.id, now=now
    )
    if had_good_morning_today:
        variant = "change"
    elif schedule.valid_from == today:
        variant = "first_today"
    else:
        variant = "first_tomorrow"
    alerts.create_alerts(
        session, elder, "wake_time_set", now, payload={"wake_time": spoken_time(local_time), "variant": variant}
    )
    return schedule, True


def _cancel_open_after(session: Session, schedule: Schedule) -> None:
    """Ao encerrar uma versão, cancela as ocorrências em aberto dela que ficaram depois do fim.

    "Em aberto" é `pending` e também `skipped` (folga): o worker materializa hoje e amanhã; sem
    isto, a de amanhã da versão antiga continuaria `pending` (o celular não tocaria para ela e o
    worker geraria um `no_answer` falso) ou, em folga, voltaria a `pending` quando a família
    cancelasse a folga (`cancel_pause`).
    """
    if schedule.valid_until is None:
        return
    orphans = session.exec(
        select(Occurrence).where(
            Occurrence.schedule_id == schedule.id,
            Occurrence.status.in_(("pending", "skipped")),
            Occurrence.local_date > schedule.valid_until,
        )
    ).all()
    for occ in orphans:
        occ.status = "cancelled"
        session.add(occ)


def create_pause(
    session: Session,
    elder: Elder,
    *,
    starts_at: datetime,
    ends_at: datetime,
    reason: str | None,
    user_id: uuid.UUID | None = None,
    device_id: uuid.UUID | None = None,
) -> Pause:
    pause = Pause(
        elder_id=elder.id,
        starts_at=starts_at,
        ends_at=ends_at,
        reason=reason,
        created_by_user=user_id,
        created_by_device=device_id,
    )
    session.add(pause)
    covered = session.exec(
        select(Occurrence).where(
            Occurrence.elder_id == elder.id,
            Occurrence.status == "pending",
            Occurrence.due_at >= starts_at,
            Occurrence.due_at < ends_at,
        )
    ).all()
    for occ in covered:
        occ.status = "skipped"
        session.add(occ)
    session.flush()
    return pause


def cancel_pause(session: Session, pause: Pause, now: datetime) -> None:
    pause.cancelled_at = now
    session.add(pause)
    reopened = session.exec(
        select(Occurrence).where(
            Occurrence.elder_id == pause.elder_id,
            Occurrence.status == "skipped",
            Occurrence.due_at >= pause.starts_at,
            Occurrence.due_at < pause.ends_at,
            Occurrence.deadline_at > now,
        )
    ).all()
    for occ in reopened:
        if find_pause(session, occ.elder_id, occ.due_at) is None:
            occ.status = "pending"
            session.add(occ)
    session.flush()


def _occurrence_card(today: date, occ: Occurrence) -> dict:
    return {
        "local_date": today,
        "status": occ.status,
        "occurrence_id": occ.id,
        "due_at": occ.due_at,
        "answered_at": occ.answered_at,
        "source": occ.answer_source,
    }


def today_state(session: Session, elder: Elder, now: datetime) -> dict:
    """Card "hoje" do painel (RF-20). O que o idoso já respondeu hoje nunca fica escondido.

    1. 👎 do dia, de qualquer versão da agenda, com ou sem celular pronto: vence tudo (D17).
    2. Sem celular pronto (D19): o que já aconteceu hoje (`answered_ok`, `no_answer`) continua visível;
       senão `awaiting_device`. `pending`, `skipped` e `cancelled` não contam: nada disso será cobrado.
    3. Com celular pronto: a ocorrência da agenda de hoje, `scheduled` ou `not_scheduled`.
    """
    today = local_date_of(now, elder.timezone)
    todays = session.exec(
        select(Occurrence).where(Occurrence.elder_id == elder.id, Occurrence.local_date == today)
    ).all()

    not_ok = [o for o in todays if o.status == "answered_not_ok"]
    if not_ok:
        return _occurrence_card(today, min(not_ok, key=lambda o: o.answered_at or o.due_at))

    since = devices.elder_ready_since(session, elder.id)
    if since is None:
        happened = [o for o in todays if o.status in ("answered_ok", "no_answer")]
        if happened:
            return _occurrence_card(today, max(happened, key=lambda o: o.due_at))
        return {"local_date": today, "status": "awaiting_device"}  # D19: ainda não há celular pronto

    schedules = active_schedules(session, elder.id, today)
    applicable = [s for s in schedules if schedule_applies(s, today)]
    if not applicable:
        return {"local_date": today, "status": "not_scheduled"}
    occ = next((o for o in todays if o.schedule_id == applicable[0].id), None)
    if occ is None:
        due = compute_due_at(today, applicable[0].local_time, elder.timezone)
        if due < since:
            return {"local_date": today, "status": "not_scheduled"}  # celular ficou pronto depois do horário
        return {"local_date": today, "status": "scheduled", "due_at": due}
    return _occurrence_card(today, occ)
