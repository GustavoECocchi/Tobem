"""Trocas de horário: versões da agenda (D12) e ocorrências já materializadas pelo worker."""
import uuid
from datetime import date, timedelta

from sqlmodel import Session, select

from app.core import clock
from app.models import Alert, Occurrence, Schedule
from app.worker import run_once

from .helpers import FakeSender, World, at, dev, fam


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


def _schedules(engine, w: World) -> list[Schedule]:
    with Session(engine) as s:
        return list(s.exec(select(Schedule).where(Schedule.elder_id == uuid.UUID(w.elder_id))).all())


def _assert_one_schedule_per_date(engine, w: World, first_day: date = date(2026, 12, 4), days: int = 10) -> None:
    """Invariante: em qualquer data, no máximo uma agenda de check-in vale; só a última não foi substituída."""
    rows = _schedules(engine, w)
    assert sum(1 for r in rows if r.superseded_by is None) == 1, "só a versão mais recente fica com superseded_by NULL"
    for i in range(days):
        d = first_day + timedelta(days=i)
        applying = [r.local_time.strftime("%H:%M") for r in rows if r.valid_from <= d and (r.valid_until is None or r.valid_until >= d)]
        assert len(applying) <= 1, f"{d}: mais de uma agenda vale ao mesmo tempo: {applying}"


def _device_times(client, w: World) -> list[str]:
    r = client.get("/v1/device/schedule", headers=dev(w.token))
    assert r.status_code == 200, r.text
    return [x["local_time"] for x in r.json()["schedules"]]


def _family_checkin_time(client, w: World) -> str | None:
    r = client.get(f"/v1/family/elders/{w.elder_id}", headers=fam(w.ana))
    assert r.status_code == 200, r.text
    return r.json()["checkin_time"]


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


def test_change_cancels_tomorrows_skipped_orphan_of_the_old_version(client, engine):
    """A folga de amanhã deixou a ocorrência antiga 'skipped': a troca também a cancela."""
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    r = client.post(
        f"/v1/family/elders/{w.elder_id}/pauses",
        json={"starts_at": at(3, 0, day=5).isoformat(), "ends_at": at(3, 0, day=6).isoformat()},
        headers=fam(w.ana),
    )
    assert r.status_code == 201, r.text
    _worker(engine)  # 04/12 pending; 05/12 skipped (folga)
    assert [o.status for o in _occurrences(engine, "2026-12-05") if str(o.schedule_id) == old_id] == ["skipped"]

    w.answer("ok")  # hoje respondido: a troca vale a partir de amanhã
    _change_time(client, w, "10:30")

    assert [o.status for o in _occurrences(engine, "2026-12-05") if str(o.schedule_id) == old_id] == ["cancelled"]


def test_cancelled_pause_does_not_reopen_orphan_of_old_version(client, engine):
    w = World(client, "09:00")
    w.pair()
    r = client.post(
        f"/v1/family/elders/{w.elder_id}/pauses",
        json={"starts_at": at(3, 0, day=5).isoformat(), "ends_at": at(3, 0, day=6).isoformat()},
        headers=fam(w.ana),
    )  # folga em 05/12 inteiro
    pause_id = r.json()["id"]
    _worker(engine)  # 04/12 pending; 05/12 skipped (versão 09:00)
    w.answer("ok")  # hoje respondido: a troca vale a partir de amanhã
    new = _change_time(client, w, "10:30")
    assert client.delete(f"/v1/family/elders/{w.elder_id}/pauses/{pause_id}", headers=fam(w.ana)).status_code == 204

    clock.freeze(at(13, 31, day=5))
    _worker(engine)  # materializa 05/12 da versão nova
    r = w.answer("ok", schedule_id=new["id"], local_date="2026-12-05")
    assert r.status_code == 200, r.text

    clock.freeze(at(15, 0, day=5))
    _worker(engine)
    assert _no_answer_alerts(engine) == []


def test_worker_cancels_overdue_pending_of_an_ended_version_without_alert(client, engine):
    """Rede de segurança: dado órfão (ocorrência pendente de versão já encerrada naquela data) não vira no_answer."""
    w = World(client, "09:00")
    w.pair()
    with Session(engine) as s:
        sched = s.get(Schedule, uuid.UUID(w.schedule_id))
        sched.valid_until = date(2026, 12, 3)  # a versão acabou antes de 04/12
        s.add(sched)
        s.add(
            Occurrence(
                schedule_id=sched.id,
                elder_id=sched.elder_id,
                local_date=date(2026, 12, 4),
                due_at=at(12, 0),
                deadline_at=at(12, 35),
                status="pending",
            )
        )
        s.commit()

    clock.freeze(at(15, 0))
    result = _worker(engine)

    assert result["escalated"] == 0
    assert [o.status for o in _occurrences(engine, "2026-12-04")] == ["cancelled"]
    assert _no_answer_alerts(engine) == []
    assert _worker(engine)["escalated"] == 0  # rodar de novo não muda nada


# ---------------------------------------------------------------- item 2: duas trocas no mesmo dia


def test_two_changes_same_day_leave_a_single_active_schedule(client, engine):
    """Hoje respondido -> troca para 10:00 (vale amanhã) -> troca para 11:00: amanhã só vale 11:00."""
    w = World(client, "09:00")
    w.pair()
    assert w.answer("ok").status_code == 200  # hoje respondido => as trocas valem a partir de amanhã
    _change_time(client, w, "10:00")
    third = _change_time(client, w, "11:00")
    assert third["valid_from"] == "2026-12-05"

    _assert_one_schedule_per_date(engine, w)
    # D12: nenhuma versão antiga teve horário editado; só valid_until/superseded_by mudaram.
    assert sorted(r.local_time.strftime("%H:%M") for r in _schedules(engine, w)) == ["09:00", "10:00", "11:00"]

    assert _device_times(client, w) == ["09:00"]  # hoje ainda vale a antiga
    clock.freeze(at(11, 0, day=5))
    assert _device_times(client, w) == ["11:00"]
    assert _family_checkin_time(client, w) == "11:00"


def test_two_changes_before_the_time_both_valid_today_keep_one_pending_occurrence(client, engine):
    w = World(client, "09:00")
    w.pair()
    _worker(engine)  # materializa 04/12 e 05/12 às 09:00
    _change_time(client, w, "10:00")  # vale já hoje
    _worker(engine)  # materializa a versão de 10:00 (hoje e amanhã)
    third = _change_time(client, w, "11:00")  # ainda vale hoje
    assert third["valid_from"] == "2026-12-04"
    _worker(engine)

    _assert_one_schedule_per_date(engine, w)
    pending_today = [o for o in _occurrences(engine, "2026-12-04") if o.status == "pending"]
    assert [str(o.schedule_id) for o in pending_today] == [third["id"]]
    assert pending_today[0].due_at == at(14, 0)  # 11:00 em São Paulo
    pending_tomorrow = [o for o in _occurrences(engine, "2026-12-05") if o.status == "pending"]
    assert [str(o.schedule_id) for o in pending_tomorrow] == [third["id"]]
    assert _device_times(client, w) == ["11:00"]


def test_answered_today_then_two_changes_never_creates_a_second_checkin_today(client, engine):
    """Hoje respondido; a 1ª troca vale amanhã; a 2ª, para mais tarde hoje, também não pode cobrar hoje."""
    w = World(client, "09:00")
    w.pair()
    _worker(engine)
    assert w.answer("ok").status_code == 200
    first = _change_time(client, w, "10:00")
    assert first["valid_from"] == "2026-12-05"
    second = _change_time(client, w, "11:00")  # 11:00 ainda não passou hoje, mas hoje já foi respondido
    assert second["valid_from"] == "2026-12-05"

    _worker(engine)
    _assert_one_schedule_per_date(engine, w)
    today = _occurrences(engine, "2026-12-04")
    assert [(str(o.schedule_id), o.status) for o in today] == [(w.schedule_id, "answered_ok")]
    assert [o.status for o in _occurrences(engine, "2026-12-05") if o.status == "pending"] == ["pending"]
    assert [str(o.schedule_id) for o in _occurrences(engine, "2026-12-05") if o.status == "pending"] == [second["id"]]


def test_change_valid_today_after_a_change_valid_tomorrow_ends_both_older_versions(client, engine):
    """1ª troca vale amanhã (07:00 já passou); 2ª vale hoje (10:00): a versão de amanhã nunca chega a valer."""
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    _worker(engine)
    first = _change_time(client, w, "07:00")
    assert first["valid_from"] == "2026-12-05"
    _worker(engine)  # materializa 05/12 às 07:00
    second = _change_time(client, w, "10:00")
    assert second["valid_from"] == "2026-12-04"
    _worker(engine)

    _assert_one_schedule_per_date(engine, w)
    for day in ("2026-12-04", "2026-12-05"):
        pending = [o for o in _occurrences(engine, day) if o.status == "pending"]
        assert [str(o.schedule_id) for o in pending] == [second["id"]], day
    assert {str(o.schedule_id) for o in _occurrences(engine, "2026-12-04") if o.status == "cancelled"} == {old_id}
    assert {str(o.schedule_id) for o in _occurrences(engine, "2026-12-05") if o.status == "cancelled"} == {old_id, first["id"]}
    assert _device_times(client, w) == ["10:00"]
    assert _family_checkin_time(client, w) == "10:00"


def test_change_before_the_first_version_starts_replaces_it(client, engine):
    """Idoso criado depois do horário (1ª versão só vale amanhã): trocar hoje não deixa as duas ativas."""
    w = World(client, "07:00")  # 08:00 agora: a 1ª versão começa amanhã
    w.pair()
    second = _change_time(client, w, "10:00")  # 10:00 ainda não passou: vale já hoje
    assert second["valid_from"] == "2026-12-04"
    _worker(engine)

    _assert_one_schedule_per_date(engine, w)
    assert [str(o.schedule_id) for o in _occurrences(engine, "2026-12-04") if o.status == "pending"] == [second["id"]]
    assert [str(o.schedule_id) for o in _occurrences(engine, "2026-12-05") if o.status == "pending"] == [second["id"]]
    assert _device_times(client, w) == ["10:00"]
    clock.freeze(at(11, 0, day=5))
    assert _device_times(client, w) == ["10:00"]


def test_family_sees_latest_version_when_older_ones_never_started(client, engine):
    """Várias trocas antes de a primeira versão começar: o painel mostra a última, não uma que nunca valeu."""
    w = World(client, "07:00")  # 1ª versão vale a partir de amanhã
    _change_time(client, w, "06:00")  # também já passou: vale amanhã
    _change_time(client, w, "05:00")  # idem

    _assert_one_schedule_per_date(engine, w)
    assert _family_checkin_time(client, w) == "05:00"
