"""Regras de resposta do idoso (D17): o 👎 sempre avisa e nenhuma resposta é recusada."""
import uuid

from sqlmodel import Session, select

from app.core import clock
from app.models import Alert, DeviceEvent
from app.worker import run_once

from .helpers import FakeSender, World, at, fam
from .test_schedule_versions import _no_answer_alerts, _occurrences, _phone_with_a_stale_schedule, _status_by_schedule, _worker


def _alerts(engine, alert_type: str) -> list[Alert]:
    with Session(engine) as s:
        return list(s.exec(select(Alert).where(Alert.type == alert_type)).all())


def _events(engine, event_id: uuid.UUID) -> list[DeviceEvent]:
    with Session(engine) as s:
        return list(s.exec(select(DeviceEvent).where(DeviceEvent.client_event_id == event_id)).all())


TOMORROW = "2026-12-05"


def _old_schedule_statuses(engine, w: World, local_date: str = "2026-12-04") -> list[str]:
    return [o.status for o in _occurrences(engine, local_date) if str(o.schedule_id) == w.schedule_id]


def test_not_ok_from_a_phone_with_a_stale_schedule_still_alerts(client, engine):
    """Hoje o idoso troca para 11:00 (vale amanhã), mas o celular fica com uma agenda desatualizada. Amanhã às
    09:05 o alarme antigo toca e o idoso segura 👎 na agenda antiga, cuja ocorrência de amanhã foi cancelada."""
    w = World(client, "09:00")
    _phone_with_a_stale_schedule(client, engine, w)
    assert _old_schedule_statuses(engine, w, TOMORROW) == ["cancelled"]  # a troca cancelou a de amanhã

    r = w.answer("not_ok", local_date=TOMORROW)  # a agenda das 09:00 já não vale amanhã, mas o 👎 não pode se perder
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "answered_not_ok"
    assert _old_schedule_statuses(engine, w, TOMORROW) == ["answered_not_ok"]
    assert len(_alerts(engine, "not_ok")) == 1
    assert w.today()["status"] == "answered_not_ok"  # o card de "hoje" (já é amanhã) mostra o 🆘

    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    assert [m["title"] for m in sender.sent if m["urgent"]] == ["Maria disse que não está bem"]


def test_answer_for_a_schedule_that_no_longer_applies_creates_the_occurrence_and_answers_it(client, engine):
    """Sem ocorrência de amanhã no banco (o worker nem rodou), a resposta cria e responde na mesma transação."""
    w = World(client, "09:00")
    new = _phone_with_a_stale_schedule(client, engine, w, materialize=False)
    assert _occurrences(engine, TOMORROW) == []

    r = w.answer("not_ok", local_date=TOMORROW)
    assert r.status_code == 200, r.text
    assert _old_schedule_statuses(engine, w, TOMORROW) == ["answered_not_ok"]  # nunca fica pending
    assert len(_alerts(engine, "not_ok")) == 1

    clock.freeze(at(12, 40, day=5))  # passou o prazo das 09:00 (09:35), não o das 11:00
    _worker(engine)
    assert _no_answer_alerts(engine) == []
    assert _status_by_schedule(engine, TOMORROW) == {w.schedule_id: "answered_not_ok", new["id"]: "pending"}


def test_ok_for_a_schedule_that_no_longer_applies_is_accepted(client, engine):
    w = World(client, "09:00")
    _phone_with_a_stale_schedule(client, engine, w, materialize=False)
    r = w.answer("ok", local_date=TOMORROW)
    assert r.status_code == 200, r.text
    assert _old_schedule_statuses(engine, w, TOMORROW) == ["answered_ok"]


def test_answer_for_another_elders_schedule_is_not_found(client):
    mine = World(client)
    mine.pair()
    other = World(client)
    r = mine.answer("not_ok", schedule_id=other.schedule_id)
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_not_ok_on_a_day_off_alerts_family(client, engine):
    w = World(client)
    w.pair()
    r = client.post(
        f"/v1/family/elders/{w.elder_id}/pauses",
        json={"starts_at": at(0, 0).isoformat(), "ends_at": at(3, 0, day=5).isoformat()},
        headers=fam(w.ana),
    )
    assert r.status_code == 201, r.text
    _worker(engine)
    assert w.today()["status"] == "skipped"

    r = w.answer("not_ok")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "answered_not_ok"
    assert len(_alerts(engine, "not_ok")) == 1


def test_ok_then_not_ok_becomes_not_ok_and_alerts(client, engine):
    w = World(client)
    w.pair()
    assert w.answer("ok").json()["status"] == "answered_ok"
    assert len(_alerts(engine, "not_ok")) == 0

    r = w.answer("not_ok")  # novo client_event_id: o pior estado vence
    assert r.json()["status"] == "answered_not_ok"
    assert w.today()["status"] == "answered_not_ok"
    assert len(_alerts(engine, "not_ok")) == 1


def test_not_ok_then_ok_stays_not_ok_without_a_new_alert(client, engine):
    w = World(client)
    w.pair()
    w.answer("not_ok")
    second = uuid.uuid4()
    r = w.answer("ok", event_id=second)
    assert r.json()["status"] == "answered_not_ok"
    assert w.today()["status"] == "answered_not_ok"
    assert len(_alerts(engine, "not_ok")) == 1
    assert _alerts(engine, "ok") == []  # a família já foi avisada do 👎; o 👍 não "desfaz" nem avisa
    (event,) = _events(engine, second)  # o evento é registrado mesmo sem mudar nada
    assert event.payload["applied"] is False


def test_replayed_not_ok_upgrade_does_not_alert_twice(client, engine):
    w = World(client)
    w.pair()
    w.answer("ok")
    event = uuid.uuid4()
    first = w.answer("not_ok", event_id=event).json()
    again = w.answer("not_ok", event_id=event).json()
    assert first["status"] == again["status"] == "answered_not_ok"
    assert len(_alerts(engine, "not_ok")) == 1
    assert len(_events(engine, event)) == 1
