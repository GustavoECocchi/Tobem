"""Trocas de horário: versões da agenda (D12) e ocorrências já materializadas pelo worker."""
from sqlmodel import Session, select

from app.core import clock
from app.models import Alert, Occurrence, Schedule
from app.worker import run_once

from .helpers import FakeSender, World, at, fam


def _worker(engine) -> dict:
    with Session(engine) as s:
        return run_once(s, FakeSender())


def _change_time(client, w: World, local_time: str) -> dict:
    r = client.put(
        f"/v1/family/elders/{w.elder_id}/checkin-schedule",
        json={"local_time": local_time},
        headers=fam(w.ana),
    )
    assert r.status_code == 200, r.text
    return r.json()


def _occurrences(engine, local_date: str) -> list[Occurrence]:
    with Session(engine) as s:
        return list(s.exec(select(Occurrence).where(Occurrence.local_date == local_date)).all())


def _no_answer_alerts(engine) -> list[Alert]:
    with Session(engine) as s:
        return list(s.exec(select(Alert).where(Alert.type == "no_answer")).all())


# ---------------------------------------------------------------- item 1: ocorrência órfã


def test_change_valid_today_cancels_tomorrows_orphan_occurrence(client, engine):
    """Worker cria hoje e amanhã; a troca vale já hoje; a de amanhã da versão antiga não pode virar no_answer."""
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    _worker(engine)  # materializa 04/12 e 05/12 da versão 09:00

    new = _change_time(client, w, "10:30")  # 10:30 ainda não passou: vale já hoje
    assert new["valid_from"] == "2026-12-04"

    orphan = [o for o in _occurrences(engine, "2026-12-05") if str(o.schedule_id) == old_id]
    assert [o.status for o in orphan] == ["cancelled"]

    # Amanhã o idoso responde a versão nova, a única que o celular conhece.
    clock.freeze(at(13, 31, day=5))  # 10:31 em São Paulo
    _worker(engine)  # materializa 05/12 da versão nova
    r = w.answer("ok", schedule_id=new["id"], local_date="2026-12-05")
    assert r.status_code == 200, r.text

    clock.freeze(at(15, 0, day=5))  # bem depois do prazo da versão antiga (09:35)
    _worker(engine)
    assert _no_answer_alerts(engine) == []
    assert {str(o.schedule_id): o.status for o in _occurrences(engine, "2026-12-05")} == {
        old_id: "cancelled",
        new["id"]: "answered_ok",
    }


def test_change_valid_tomorrow_cancels_tomorrows_orphan_occurrence(client, engine):
    """Mesmo cenário, mas a nova versão só vale a partir de amanhã (07:00 já passou hoje)."""
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    _worker(engine)  # materializa 04/12 e 05/12 da versão 09:00

    new = _change_time(client, w, "07:00")
    assert new["valid_from"] == "2026-12-05"

    # A antiga ainda vale hoje (a de hoje continua pendente); a de amanhã é órfã.
    assert [o.status for o in _occurrences(engine, "2026-12-04") if str(o.schedule_id) == old_id] == ["pending"]
    assert [o.status for o in _occurrences(engine, "2026-12-05") if str(o.schedule_id) == old_id] == ["cancelled"]
    assert w.answer("ok").status_code == 200  # o idoso responde o de hoje (versão antiga)

    clock.freeze(at(10, 1, day=5))  # 07:01 em São Paulo
    _worker(engine)  # materializa 05/12 da versão nova (07:00)
    r = w.answer("ok", schedule_id=new["id"], local_date="2026-12-05")
    assert r.status_code == 200, r.text

    clock.freeze(at(13, 0, day=5))  # 10:00: passou o prazo da versão antiga (09:35)
    _worker(engine)
    assert _no_answer_alerts(engine) == []
    assert {str(o.schedule_id): o.status for o in _occurrences(engine, "2026-12-05")} == {
        old_id: "cancelled",
        new["id"]: "answered_ok",
    }
