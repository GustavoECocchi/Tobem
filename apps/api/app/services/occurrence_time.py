"""Cálculo do horário de um check-in.

ESPELHADO em packages/shared/occurrence-time.ts. Os dois lados precisam passar os
mesmos casos de packages/shared/fixtures/occurrence-time.json.

Regra para horários ambíguos ou inexistentes (mudança de horário de verão):
usa-se o deslocamento (offset) vigente ANTES da transição. Na prática:
  - horário inexistente (pulo para frente) -> vai para o primeiro instante válido depois;
  - horário repetido (volta para trás)      -> vale a primeira ocorrência.
"""
from datetime import date, datetime, timedelta, timezone
from datetime import time as dtime
from zoneinfo import ZoneInfo


def compute_due_at(local_date: date, local_time: dtime, tz: str) -> datetime:
    naive = datetime.combine(local_date, local_time.replace(tzinfo=None))
    return naive.replace(tzinfo=ZoneInfo(tz), fold=0).astimezone(timezone.utc)


def compute_deadline(due_at: datetime, grace_min: int) -> datetime:
    return due_at + timedelta(minutes=grace_min)


def local_date_of(instant: datetime, tz: str) -> date:
    return instant.astimezone(ZoneInfo(tz)).date()


def end_of_local_day(instant: datetime, tz: str) -> datetime:
    """Meia-noite do dia seguinte (hora local do idoso), em UTC."""
    d = local_date_of(instant, tz) + timedelta(days=1)
    return compute_due_at(d, dtime(0, 0), tz)
