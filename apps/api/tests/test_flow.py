"""Fluxo de ponta a ponta: pareamento, alarme, resposta, escalonamento do worker."""
import uuid

from sqlmodel import Session, select

from app.core import clock
from app.models import Alert, DeviceEvent, Occurrence
from app.worker import run_once

from .helpers import FakeSender, World, at, dev, fam


def test_happy_path_ok_answer(client, engine):
    w = World(client)
    w.pair()
    with Session(engine) as s:
        assert run_once(s, FakeSender())["materialized"] >= 1

    assert w.today()["status"] == "pending"
    r = w.answer("ok")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "answered_ok" and body["late"] is False
    assert w.today()["status"] == "answered_ok"


def test_not_ok_alerts_family_immediately(client, engine):
    w = World(client)
    w.pair()
    assert w.answer("not_ok").json()["status"] == "answered_not_ok"
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    pushes = [m for m in sender.sent if m["data"]["type"] == "not_ok"]
    assert len(pushes) == 1
    assert "Maria disse que não está bem" in pushes[0]["title"]
    assert pushes[0]["token"] == "ExponentPushToken[ana]"
    assert pushes[0]["urgent"] is True


def test_answer_is_idempotent(client, engine):
    w = World(client)
    w.pair()
    event = uuid.uuid4()
    first = w.answer("ok", event_id=event).json()
    second = w.answer("ok", event_id=event).json()
    assert first["occurrence_id"] == second["occurrence_id"]
    with Session(engine) as s:
        assert len(s.exec(select(DeviceEvent).where(DeviceEvent.client_event_id == event)).all()) == 1


def test_answer_before_worker_creates_occurrence(client, engine):
    w = World(client)
    w.pair()
    with Session(engine) as s:
        assert s.exec(select(Occurrence)).first() is None
    assert w.answer("ok").status_code == 200
    with Session(engine) as s:
        assert len(s.exec(select(Occurrence)).all()) == 1


def test_second_ok_with_new_event_changes_nothing_but_is_recorded(client, engine):
    # D17: só o 👎 muda uma ocorrência já respondida (ver tests/test_answer_rules.py).
    w = World(client)
    w.pair()
    w.answer("ok")
    second = uuid.uuid4()
    r = w.answer("ok", event_id=second)
    assert r.json()["status"] == "answered_ok"
    with Session(engine) as s:
        (event,) = s.exec(select(DeviceEvent).where(DeviceEvent.client_event_id == second)).all()
        assert event.payload["applied"] is False


def test_no_answer_escalates_once_then_late_answer(client, engine):
    w = World(client)
    w.pair()
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    clock.freeze(at(12, 34))  # antes do prazo (12:35Z)
    with Session(engine) as s:
        assert run_once(s, sender)["escalated"] == 0

    clock.freeze(at(12, 36))
    with Session(engine) as s:
        assert run_once(s, sender)["escalated"] == 1
        assert run_once(s, sender)["escalated"] == 0  # rodar de novo não duplica
        assert len(s.exec(select(Alert).where(Alert.type == "no_answer")).all()) == 1
    assert w.today()["status"] == "no_answer"
    pushes = [m for m in sender.sent if m["data"]["type"] == "no_answer"]
    assert len(pushes) == 1
    assert "não respondeu o bom dia" in pushes[0]["title"]

    clock.freeze(at(13, 0))
    r = w.answer("ok").json()
    assert r["status"] == "answered_ok" and r["late"] is True
    with Session(engine) as s:
        assert s.exec(select(Alert).where(Alert.type == "late_answer")).first() is not None


def test_answer_without_consent_is_blocked(client):
    w = World(client)
    w.pair(accept_terms=False)
    r = w.answer("ok")
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_required"


def test_schedule_endpoint_etag(client):
    w = World(client)
    w.pair()
    r = w.client.get("/v1/device/schedule", headers=dev(w.token))
    assert r.status_code == 200
    assert r.json()["schedules"][0]["local_time"] == "09:00"
    etag = r.headers["etag"]
    again = w.client.get("/v1/device/schedule", headers={**dev(w.token), "If-None-Match": etag})
    assert again.status_code == 304


def test_schedule_lists_already_answered(client):
    w = World(client)
    w.pair()
    w.answer("ok")
    data = w.client.get("/v1/device/schedule", headers=dev(w.token)).json()
    assert data["answered"][0]["status"] == "answered_ok"


def test_acknowledge_notifies_other_members(client, engine):
    from app.models import ElderMember

    w = World(client)
    w.pair()
    joao = uuid.uuid4()
    client.post("/v1/family/profile", json={"display_name": "João"}, headers=fam(joao))
    with Session(engine) as s:
        s.add(ElderMember(elder_id=uuid.UUID(w.elder_id), user_id=joao, role="member"))
        s.commit()
    occ_id = w.answer("not_ok").json()["occurrence_id"]

    r = client.post(f"/v1/family/occurrences/{occ_id}/acknowledge", headers=fam(joao))
    assert r.status_code == 200
    with Session(engine) as s:
        ack = s.exec(select(Alert).where(Alert.type == "acknowledged")).all()
        assert [a.recipient_user_id for a in ack] == [w.ana]  # avisa a Ana, não o João
    # depois do "estou cuidando disso", o alerta some da lista de abertos de quem tem o not_ok
    open_types = [a["type"] for a in client.get("/v1/family/alerts", headers=fam(w.ana)).json()]
    assert "not_ok" not in open_types
