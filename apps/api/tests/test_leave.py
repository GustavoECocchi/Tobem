"""D38: o idoso pode dizer não ao termo ou parar quando quiser. A família é avisada uma vez."""
import sqlite3
import uuid

from sqlmodel import Session, select

from app.core import clock
from app.models import Alert, Device, ElderMember, Schedule
from app.services import devices
from app.worker import run_once

from .helpers import FakeSender, World, at, dev, fam
from .test_notifications import _alembic


def _alerts(engine, alert_type: str) -> list[Alert]:
    with Session(engine) as s:
        return list(s.exec(select(Alert).where(Alert.type == alert_type)).all())


def _device(engine) -> Device:
    with Session(engine) as s:
        return s.exec(select(Device)).one()


def _run(engine) -> list[dict]:
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    return sender.sent


def _leave(client, w: World):
    return client.post("/v1/device/leave", headers=dev(w.token))


def _member(client, engine, w: World, name: str, *, receives_alerts: bool) -> uuid.UUID:
    user = uuid.uuid4()
    client.post("/v1/family/profile", json={"display_name": name}, headers=fam(user))
    client.put("/v1/family/push-token", json={"push_token": f"ExponentPushToken[{name}]"}, headers=fam(user))
    with Session(engine) as s:
        s.add(ElderMember(elder_id=uuid.UUID(w.elder_id), user_id=user, role="member", receives_alerts=receives_alerts))
        s.commit()
    return user


def test_saying_no_to_the_terms_disconnects_and_tells_the_family(client, engine):
    w = World(client)
    w.pair(accept_terms=False)
    joao = _member(client, engine, w, "João", receives_alerts=True)

    r = _leave(client, w)

    assert r.status_code == 204, r.text
    assert _device(engine).revoked_at == clock.utcnow()
    alerts = _alerts(engine, "elder_left")
    assert {a.recipient_user_id for a in alerts} == {w.ana, joao} and len(alerts) == 2
    assert {a.payload["variant"] for a in alerts} == {"declined"}
    assert _alerts(engine, "device_ready") == []
    sent = _run(engine)
    assert {m["title"] for m in sent} == {"Maria preferiu não usar o Tobem"}
    assert {m["body"] for m in sent} == {
        "O bom dia não vai começar. Se um dia mudar de ideia, é só gerar um código novo."
    }


def test_stopping_after_consent_has_its_own_text_on_the_alerts_channel(client, engine):
    w = World(client)
    w.pair()
    _run(engine)  # entrega o device_ready

    assert _leave(client, w).status_code == 204

    assert [a.payload["variant"] for a in _alerts(engine, "elder_left")] == ["stopped"]
    [push] = _run(engine)
    assert push["title"] == "Maria parou de usar o Tobem"
    assert push["body"] == (
        "O bom dia não toca mais, e o Tobem deixa de avisar a família. Para voltar, é só gerar um código novo."
    )
    assert push["urgent"] is True  # canal "alertas", prioridade alta
    assert push["data"]["type"] == "elder_left"


def test_member_without_alerts_is_not_told(client, engine):
    w = World(client)
    w.pair()
    rita = _member(client, engine, w, "Rita", receives_alerts=False)

    assert _leave(client, w).status_code == 204

    assert [a.recipient_user_id for a in _alerts(engine, "elder_left")] == [w.ana]
    assert rita != w.ana


def test_two_simultaneous_requests_alert_once(client, engine):
    w = World(client)
    w.pair()
    # Os dois passaram por `current_device` antes de qualquer revogação.
    with Session(engine) as first, Session(engine) as second:
        one = first.exec(select(Device)).one()
        two = second.exec(select(Device)).one()
        devices.leave(first, one, clock.utcnow())
        first.commit()
        devices.leave(second, two, clock.utcnow())
        second.commit()

    assert len(_alerts(engine, "elder_left")) == 1


def test_repeating_after_leaving_is_device_revoked_without_a_new_alert(client, engine):
    w = World(client)
    w.pair()
    assert _leave(client, w).status_code == 204

    again = _leave(client, w)

    assert again.status_code == 401 and again.json()["error"]["code"] == "device_revoked"
    assert len(_alerts(engine, "elder_left")) == 1


def test_after_leaving_nothing_is_charged_or_reported(client, engine):
    w = World(client, "09:00")
    w.pair()
    _run(engine)  # cria o bom dia pendente de hoje
    assert w.today()["status"] == "pending"

    assert _leave(client, w).status_code == 204

    clock.freeze(at(12, 36))  # 09:36: passou o prazo
    _run(engine)
    clock.freeze(at(14, 0, day=5))  # mais de 26 h sem sinal
    _run(engine)
    assert _alerts(engine, "no_answer") == []
    assert _alerts(engine, "device_silent") == []
    assert w.today()["status"] == "awaiting_device"


def test_a_not_ok_given_before_leaving_stays_on_the_card(client, engine):
    w = World(client, "09:00")
    w.pair()
    assert w.answer("not_ok").status_code == 200

    assert _leave(client, w).status_code == 204

    assert w.today()["status"] == "answered_not_ok"


def test_coming_back_with_a_new_code_resumes_without_charging_the_past(client, engine):
    w = World(client, "09:00")
    w.pair()
    _run(engine)
    assert _leave(client, w).status_code == 204

    clock.freeze(at(11, 0, day=6))  # dois dias depois, 08:00 em São Paulo
    w.pair()
    _run(engine)

    assert len(_alerts(engine, "device_ready")) == 2
    assert _alerts(engine, "no_answer") == []
    assert w.today()["status"] == "pending"
    with Session(engine) as s:
        assert [str(x.id) for x in s.exec(select(Schedule)).all()] == [w.schedule_id]


def test_migration_0004_goes_down_with_the_new_alerts_and_up_again(tmp_path):
    db = tmp_path / "migrado.db"
    _alembic(db, "upgrade", "head")

    def insert(alert_type: str) -> None:
        with sqlite3.connect(db) as conn:
            conn.execute(
                "INSERT INTO alerts (id, elder_id, type, recipient_user_id, channel, payload, attempts, created_at)"
                " VALUES (?, ?, ?, ?, 'push', '{}', 0, '2026-12-04 11:00:00')",
                (uuid.uuid4().hex, uuid.uuid4().hex, alert_type, uuid.uuid4().hex),
            )

    def types() -> list[str]:
        with sqlite3.connect(db) as conn:
            return sorted(row[0] for row in conn.execute("SELECT type FROM alerts"))

    insert("elder_left")
    insert("ok")
    _alembic(db, "downgrade", "0003")
    assert types() == ["ok"]
    _alembic(db, "upgrade", "head")
    insert("elder_left")
    assert types() == ["elder_left", "ok"]
