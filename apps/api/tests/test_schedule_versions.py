"""Trocas de horário: versões da agenda (D12), a troca valendo a partir de amanhã (D20) e as ocorrências
já materializadas pelo worker."""
import uuid
from datetime import date, timedelta

import pytest
from sqlmodel import Session, select

from app.core import clock
from app.models import Alert, Occurrence, Schedule
from app.worker import run_once

from .helpers import FakeSender, World, at, dev, fam


def _worker(engine) -> dict:
    with Session(engine) as s:
        return run_once(s, FakeSender())


def _change_time(client, w: World, local_time: str) -> dict:
    """O idoso muda a hora pelo celular (D21): o celular precisa estar pareado e com o termo aceito."""
    r = w.set_wake_time(local_time)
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


def _status_by_schedule(engine, local_date: str) -> dict[str, str]:
    """`{schedule_id: status}` das ocorrências de um dia."""
    return {str(o.schedule_id): o.status for o in _occurrences(engine, local_date)}


def _snapshot(engine) -> list[tuple[str, str, str]]:
    """Todas as ocorrências como `(local_date, schedule_id, status)`, para comparar antes e depois."""
    with Session(engine) as s:
        return sorted((str(o.local_date), str(o.schedule_id), o.status) for o in s.exec(select(Occurrence)).all())


def _device_schedule(client, w: World) -> dict:
    r = client.get("/v1/device/schedule", headers=dev(w.token))
    assert r.status_code == 200, r.text
    return r.json()


def _device_times(client, w: World) -> list[str]:
    return [x["local_time"] for x in _device_schedule(client, w)["schedules"]]


def _phone_with_a_stale_schedule(client, engine, w: World, *, new_time: str = "11:00", materialize: bool = True, answer_today: bool = True) -> dict:
    """Cenário E (D17, D20): hoje às 08:00 o idoso muda o horário (vale a partir de amanhã), mas o celular fica
    com uma agenda desatualizada (ex.: uma troca que ele não sincronizou). Amanhã às 09:05 o alarme antigo toca.
    Devolve a nova versão; o relógio já está em amanhã, 09:05. `materialize=False` não deixa nenhuma ocorrência
    no banco; `answer_today=False` deixa o bom dia de hoje sem resposta (o chamador não pode rodar o worker
    depois, ou ele vira `no_answer`)."""
    w.pair()
    if materialize:
        _worker(engine)  # materializa hoje e amanhã da agenda antiga
    if answer_today:
        assert w.answer("ok").status_code == 200
    new = _change_time(client, w, new_time)
    assert new["valid_from"] == "2026-12-05"
    clock.freeze(at(12, 5, day=5))  # amanhã, 09:05 em São Paulo
    return new


def _family_checkin_time(client, w: World) -> str | None:
    r = client.get(f"/v1/family/elders/{w.elder_id}", headers=fam(w.ana))
    assert r.status_code == 200, r.text
    return r.json()["checkin_time"]


# ---------------------------------------------------------------- D20: a troca vale a partir de amanhã


def test_change_before_the_time_keeps_todays_occurrence_and_starts_tomorrow(client, engine):
    """08:00, 09:00 -> 08:30 (o novo horário ainda não passou): hoje continua às 09:00, amanhã às 08:30."""
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    _worker(engine)  # materializa hoje e amanhã às 09:00

    new = _change_time(client, w, "08:30")
    assert new["valid_from"] == "2026-12-05"

    data = _device_schedule(client, w)  # o celular recebe a de hoje e a de amanhã
    assert [(s["local_time"], s["valid_from"], s["valid_until"]) for s in data["schedules"]] == [
        ("09:00", "2026-12-04", "2026-12-04"),
        ("08:30", "2026-12-05", None),
    ]

    _worker(engine)
    assert _status_by_schedule(engine, "2026-12-04") == {old_id: "pending"}  # nada às 08:30 hoje
    tomorrow = {str(o.schedule_id): o for o in _occurrences(engine, "2026-12-05")}
    assert tomorrow[old_id].status == "cancelled"
    assert tomorrow[new["id"]].status == "pending"
    assert tomorrow[new["id"]].due_at == at(11, 30, day=5)  # 08:30 em São Paulo
    today = w.today()
    assert today["status"] == "pending" and today["due_at"].startswith("2026-12-04T12:00:00")  # 09:00 de hoje


@pytest.mark.parametrize("answer", ["ok", "not_ok"])
def test_change_while_the_alarm_rings_keeps_the_morning_check_in(client, engine, answer):
    """09:05, o alarme das 09:00 tocando, o idoso troca para 11:00: 👍 e 👎 respondem a de hoje normalmente."""
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    _worker(engine)
    clock.freeze(at(12, 5))
    new = _change_time(client, w, "11:00")
    assert new["valid_from"] == "2026-12-05"
    assert _status_by_schedule(engine, "2026-12-04") == {old_id: "pending"}  # a ocorrência que toca não é cancelada

    _worker(engine)
    assert _status_by_schedule(engine, "2026-12-04") == {old_id: "pending"}  # e nada nasce às 11:00 hoje

    r = w.answer(answer)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == f"answered_{answer}"
    assert _status_by_schedule(engine, "2026-12-04") == {old_id: f"answered_{answer}"}
    assert w.today()["status"] == f"answered_{answer}"


def test_change_while_the_alarm_rings_still_charges_the_morning_check_in_without_answer(client, engine):
    """Sem resposta, o prazo das 09:00 gera `no_answer`: o bom dia de hoje continua valendo."""
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    _worker(engine)
    clock.freeze(at(12, 5))
    _change_time(client, w, "11:00")

    clock.freeze(at(12, 36))  # 09:36: passou o prazo das 09:00 (09:35)
    assert _worker(engine)["escalated"] == 1
    assert len(_no_answer_alerts(engine)) == 1
    assert _status_by_schedule(engine, "2026-12-04") == {old_id: "no_answer"}
    assert _worker(engine)["escalated"] == 0  # e não escala duas vezes


@pytest.mark.parametrize(
    "new_time, tomorrow_after_due",
    [("10:30", at(13, 31, day=5)), ("07:00", at(10, 1, day=5))],  # um ainda não passou hoje; o outro já passou
)
def test_change_cancels_tomorrows_orphan_occurrence(client, engine, new_time, tomorrow_after_due):
    """O worker criou amanhã da versão antiga; a troca a cancela e ela não pode virar no_answer."""
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    _worker(engine)  # materializa 04/12 e 05/12 da versão 09:00

    new = _change_time(client, w, new_time)
    assert new["valid_from"] == "2026-12-05"
    assert _status_by_schedule(engine, "2026-12-04") == {old_id: "pending"}
    assert _status_by_schedule(engine, "2026-12-05") == {old_id: "cancelled"}
    assert w.answer("ok").status_code == 200  # o idoso responde o de hoje (versão antiga)

    clock.freeze(tomorrow_after_due)
    _worker(engine)  # materializa 05/12 da versão nova
    r = w.answer("ok", schedule_id=new["id"], local_date="2026-12-05")
    assert r.status_code == 200, r.text

    clock.freeze(at(15, 0, day=5))  # bem depois do prazo da versão antiga (09:35)
    _worker(engine)
    assert _no_answer_alerts(engine) == []
    assert _status_by_schedule(engine, "2026-12-05") == {old_id: "cancelled", new["id"]: "answered_ok"}


def test_change_after_todays_thumbs_up_changes_nothing_today(client, engine):
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    _worker(engine)
    assert w.answer("ok").status_code == 200

    new = _change_time(client, w, "10:00")  # 10:00 ainda não passou, mas hoje já foi respondido
    assert new["valid_from"] == "2026-12-05"
    data = _device_schedule(client, w)
    assert [s["local_time"] for s in data["schedules"]] == ["09:00", "10:00"]
    assert data["answered"] == [{"schedule_id": old_id, "local_date": "2026-12-04", "status": "answered_ok"}]

    _worker(engine)
    assert _status_by_schedule(engine, "2026-12-04") == {old_id: "answered_ok"}
    assert w.today()["status"] == "answered_ok"  # o card de hoje continua mostrando o 👍
    assert _status_by_schedule(engine, "2026-12-05") == {old_id: "cancelled", new["id"]: "pending"}


def test_worker_twice_after_a_change_does_not_duplicate_nor_cancel_todays_occurrence(client, engine):
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    _worker(engine)
    _change_time(client, w, "08:30")

    assert _worker(engine)["materialized"] == 1  # só a de amanhã da versão nova
    after_first = _snapshot(engine)
    second = _worker(engine)
    assert second["materialized"] == 0 and second["escalated"] == 0
    assert _snapshot(engine) == after_first
    assert ("2026-12-04", old_id, "pending") in after_first


def test_device_schedule_etag_changes_after_a_change(client):
    w = World(client, "09:00")
    w.pair()
    before = client.get("/v1/device/schedule", headers=dev(w.token)).headers["etag"]
    assert client.get("/v1/device/schedule", headers={**dev(w.token), "If-None-Match": before}).status_code == 304

    _change_time(client, w, "10:00")
    after = client.get("/v1/device/schedule", headers={**dev(w.token), "If-None-Match": before})
    assert after.status_code == 200  # o celular com o ETag antigo recebe a agenda nova
    assert after.headers["etag"] != before
    assert client.get("/v1/device/schedule", headers={**dev(w.token), "If-None-Match": after.headers["etag"]}).status_code == 304


# ---------------------------------------------------------------- ocorrência órfã (D16)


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

    new = _change_time(client, w, "10:30")
    assert new["valid_from"] == "2026-12-05"  # D20: a troca sempre vale a partir de amanhã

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
    w.answer("ok")  # o bom dia de hoje fica respondido: o worker de amanhã só olha as ocorrências de amanhã
    new = _change_time(client, w, "10:30")
    assert new["valid_from"] == "2026-12-05"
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


# ---------------------------------------------------------------- versões da agenda (D16)


def test_two_changes_same_day_leave_a_single_active_schedule(client, engine):
    """Duas trocas no mesmo dia (10:00 e depois 11:00): hoje vale a antiga, amanhã só a última."""
    w = World(client, "09:00")
    w.pair()
    _change_time(client, w, "10:00")
    third = _change_time(client, w, "11:00")
    assert third["valid_from"] == "2026-12-05"

    _assert_one_schedule_per_date(engine, w)
    # D12: nenhuma versão antiga teve horário editado; só valid_until/superseded_by mudaram.
    assert sorted(r.local_time.strftime("%H:%M") for r in _schedules(engine, w)) == ["09:00", "10:00", "11:00"]

    assert _device_times(client, w) == ["09:00", "11:00"]  # a de hoje e a de amanhã; a do meio nunca valeu
    assert _family_checkin_time(client, w) == "09:00"  # o painel mostra a de hoje
    clock.freeze(at(11, 0, day=5))
    assert _device_times(client, w) == ["11:00"]
    assert _family_checkin_time(client, w) == "11:00"


def test_two_changes_same_day_keep_todays_occurrence_and_only_the_last_applies_tomorrow(client, engine):
    w = World(client, "09:00")
    w.pair()
    old_id = w.schedule_id
    _worker(engine)
    middle = _change_time(client, w, "10:00")
    _worker(engine)  # materializa amanhã da versão do meio
    last = _change_time(client, w, "11:00")
    assert middle["valid_from"] == last["valid_from"] == "2026-12-05"
    _worker(engine)

    _assert_one_schedule_per_date(engine, w)
    rows = {str(r.id): r for r in _schedules(engine, w)}
    assert rows[middle["id"]].valid_until < rows[middle["id"]].valid_from  # D16: a do meio nunca valeu
    assert rows[last["id"]].valid_until is None
    assert _status_by_schedule(engine, "2026-12-04") == {old_id: "pending"}  # o bom dia de hoje não mudou
    assert _status_by_schedule(engine, "2026-12-05") == {old_id: "cancelled", middle["id"]: "cancelled", last["id"]: "pending"}


def test_answered_today_then_two_changes_never_creates_a_second_checkin_today(client, engine):
    """Hoje respondido; as duas trocas (D20) valem amanhã; nenhuma pode cobrar um segundo bom dia hoje."""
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


@pytest.mark.parametrize(
    "new_time, valid_from, due_today",
    [
        ("10:00", "2026-12-04", at(13, 0)),  # D24: nenhum bom dia começou e 10:00 ainda não passou: vale hoje
        ("06:30", "2026-12-05", None),  # já passou: vale amanhã, como uma primeira hora
    ],
)
def test_change_before_the_first_version_starts_replaces_it(client, engine, new_time, valid_from, due_today):
    """Idoso criado depois do horário (1ª versão só vale amanhã): corrigir hoje não deixa as duas ativas e segue
    a regra da primeira vez (D24), porque nenhum bom dia começou."""
    w = World(client, "07:00")  # 08:00 agora: a 1ª versão começa amanhã
    w.pair()
    first_id = w.schedule_id
    _worker(engine)  # cria a ocorrência de amanhã da 1ª versão
    assert _status_by_schedule(engine, "2026-12-05") == {first_id: "pending"}

    second = _change_time(client, w, new_time)
    assert second["valid_from"] == valid_from
    _worker(engine)

    _assert_one_schedule_per_date(engine, w)
    first = next(r for r in _schedules(engine, w) if str(r.id) == first_id)
    assert first.valid_until < first.valid_from  # D16: a 1ª versão nunca valeu
    assert _status_by_schedule(engine, "2026-12-05") == {first_id: "cancelled", second["id"]: "pending"}
    if due_today is None:
        assert _occurrences(engine, "2026-12-04") == []  # hoje não há nada a cobrar
        assert w.today()["status"] == "not_scheduled"
        assert _device_times(client, w) == [new_time]  # nenhuma vale hoje: o celular recebe a de amanhã
    else:
        (today,) = _occurrences(engine, "2026-12-04")
        assert today.due_at == due_today and today.status == "pending" and str(today.schedule_id) == second["id"]
        assert w.today()["status"] == "pending"
        assert _device_times(client, w) == [new_time]  # hoje só vale a nova
    clock.freeze(at(11, 0, day=5))
    assert _device_times(client, w) == [new_time]


def test_family_sees_latest_version_when_older_ones_never_started(client, engine):
    """Várias trocas antes de a primeira versão começar: o painel mostra a última, não uma que nunca valeu."""
    w = World(client, "07:00")  # 1ª versão vale a partir de amanhã
    w.pair()
    _change_time(client, w, "06:00")  # também já passou: vale amanhã
    _change_time(client, w, "05:00")  # idem

    _assert_one_schedule_per_date(engine, w)
    assert _family_checkin_time(client, w) == "05:00"
    assert _device_times(client, w) == ["05:00"]  # nenhuma vale hoje: o celular recebe só a que começa amanhã
