import pytest
from sqlmodel import Session, select

from app.core import clock
from app.models import Occurrence, Schedule
from app.worker import run_once

from .helpers import FakeSender, World, at, dev, fam


def _schedules(engine) -> list[Schedule]:
    with Session(engine) as s:
        return list(s.exec(select(Schedule).order_by(Schedule.created_at, Schedule.valid_from)).all())


def test_changing_time_creates_new_version_and_keeps_history(client, engine):
    w = World(client, "09:00")
    r = client.put(
        f"/v1/family/elders/{w.elder_id}/checkin-schedule",
        json={"local_time": "10:30"},
        headers=fam(w.ana),
    )
    assert r.status_code == 200
    old, new = sorted(_schedules(engine), key=lambda s: s.local_time)
    assert old.local_time.strftime("%H:%M") == "09:00"  # a antiga NÃO foi editada
    assert old.superseded_by == new.id
    assert old.valid_until is not None
    assert new.local_time.strftime("%H:%M") == "10:30"
    # D20: a nova só vale a partir de amanhã, e a antiga ainda vale hoje
    assert str(new.valid_from) == "2026-12-05"
    assert str(old.valid_until) == "2026-12-04"


@pytest.mark.parametrize("new_time", ["10:30", "07:00"])  # agora são 08:00: um ainda não passou, o outro já passou
def test_change_always_starts_tomorrow(client, engine, new_time):
    w = World(client, "09:00")
    r = client.put(
        f"/v1/family/elders/{w.elder_id}/checkin-schedule",
        json={"local_time": new_time},
        headers=fam(w.ana),
    )
    assert r.json()["valid_from"] == "2026-12-05"
    old = next(s for s in _schedules(engine) if s.local_time.strftime("%H:%M") == "09:00")
    assert str(old.valid_until) == "2026-12-04"  # a antiga ainda vale hoje


def test_change_keeps_todays_pending_occurrence_of_old_version(client, engine):
    w = World(client, "09:00")
    w.pair()
    with Session(engine) as s:
        run_once(s, FakeSender())  # materializa hoje e amanhã às 09:00
    client.put(f"/v1/family/elders/{w.elder_id}/checkin-schedule", json={"local_time": "10:30"}, headers=fam(w.ana))

    def statuses(local_date: str) -> list[str]:
        with Session(engine) as s:
            return sorted(o.status for o in s.exec(select(Occurrence).where(Occurrence.local_date == local_date)).all())

    assert statuses("2026-12-04") == ["pending"]  # D20: o bom dia de hoje não é cancelado pela troca
    assert statuses("2026-12-05") == ["cancelled"]  # só o de amanhã, da versão antiga
    with Session(engine) as s:
        run_once(s, FakeSender())
    assert statuses("2026-12-04") == ["pending"]  # a versão nova não cobra nada hoje
    assert statuses("2026-12-05") == ["cancelled", "pending"]  # ...e cobra amanhã às 10:30


def test_days_of_week_respected(client, engine):
    # 2026-12-04 é sexta. Muda para segunda a quinta: a versão antiga vale até o fim de hoje,
    # a nova começa amanhã (sábado) e não cobra sábado nem domingo.
    w = World(client)
    w.pair()
    r = client.put(
        f"/v1/family/elders/{w.elder_id}/checkin-schedule",
        json={"local_time": "09:00", "days_of_week": [1, 2, 3, 4]},
        headers=fam(w.ana),
    )
    assert r.json()["valid_from"] == "2026-12-05"
    clock.freeze(at(11, 0, day=5))  # sábado, 08:00 em São Paulo
    with Session(engine) as s:
        run_once(s, FakeSender())
        dates = {str(o.local_date) for o in s.exec(select(Occurrence)).all()}
    assert dates == set()  # sábado e domingo ficam sem cobrança
    assert w.today()["status"] == "not_scheduled"
    clock.freeze(at(11, 0, day=7))  # segunda
    with Session(engine) as s:
        run_once(s, FakeSender())
        dates = {str(o.local_date) for o in s.exec(select(Occurrence)).all()}
    assert "2026-12-07" in dates


def test_pause_skips_occurrence_and_prevents_escalation(client, engine):
    w = World(client)
    w.pair()
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    r = client.post(
        f"/v1/family/elders/{w.elder_id}/pauses",
        json={"starts_at": "2026-12-04T00:00:00Z", "ends_at": "2026-12-05T03:00:00Z", "reason": "Viagem"},
        headers=fam(w.ana),
    )
    assert r.status_code == 201
    assert w.today()["status"] == "skipped"
    clock.freeze(at(13, 0))
    with Session(engine) as s:
        assert run_once(s, sender)["escalated"] == 0
    assert [m["data"]["type"] for m in sender.sent if m["data"]["type"] != "device_ready"] == []


def test_cancelling_pause_reopens_occurrence(client, engine):
    w = World(client)
    w.pair()
    with Session(engine) as s:
        run_once(s, FakeSender())
    pause = client.post(
        f"/v1/family/elders/{w.elder_id}/pauses",
        json={"starts_at": "2026-12-04T00:00:00Z", "ends_at": "2026-12-05T03:00:00Z"},
        headers=fam(w.ana),
    ).json()
    assert w.today()["status"] == "skipped"
    assert client.delete(f"/v1/family/elders/{w.elder_id}/pauses/{pause['id']}", headers=fam(w.ana)).status_code == 204
    assert w.today()["status"] == "pending"


def test_materialization_during_pause_creates_skipped(client, engine):
    w = World(client)
    w.pair()
    client.post(
        f"/v1/family/elders/{w.elder_id}/pauses",
        json={"starts_at": "2026-12-04T00:00:00Z", "ends_at": "2026-12-05T03:00:00Z"},
        headers=fam(w.ana),
    )
    with Session(engine) as s:
        run_once(s, FakeSender())
    assert w.today()["status"] == "skipped"


def test_device_can_start_a_day_off(client):
    w = World(client)
    w.pair()
    r = client.post("/v1/device/pauses", headers=dev(w.token))
    assert r.status_code == 201
    assert r.json()["ends_at"].startswith("2026-12-05T03:00:00")  # meia-noite local


def test_elder_created_after_the_time_shows_schedule_starting_tomorrow(client):
    w = World(client, "07:00")  # agora são 08:00: o primeiro bom dia é amanhã
    w.pair()
    detail = client.get(f"/v1/family/elders/{w.elder_id}", headers=fam(w.ana)).json()
    assert detail["checkin_time"] == "07:00"
    assert detail["today"]["status"] == "not_scheduled"
    # nenhuma versão vale hoje, mas o celular já sabe o alarme de amanhã
    data = client.get("/v1/device/schedule", headers=dev(w.token)).json()
    assert [(s["local_time"], s["valid_from"]) for s in data["schedules"]] == [("07:00", "2026-12-05")]


def test_elder_created_before_the_time_starts_today(client, engine):
    """A primeira agenda não segue a D20: vale hoje se o horário ainda não passou."""
    w = World(client, "09:00")  # são 08:00: o primeiro bom dia é hoje
    w.pair()
    data = client.get("/v1/device/schedule", headers=dev(w.token)).json()
    assert [(s["local_time"], s["valid_from"], s["valid_until"]) for s in data["schedules"]] == [("09:00", "2026-12-04", None)]
    assert w.today()["status"] == "scheduled"
    with Session(engine) as s:
        run_once(s, FakeSender())
    today = w.today()
    assert today["status"] == "pending" and today["due_at"].startswith("2026-12-04T12:00:00")
