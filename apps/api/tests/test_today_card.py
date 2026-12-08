"""Card "hoje" do painel (RF-20): o que o idoso já respondeu hoje nunca some do card (D17, D19)."""
from sqlmodel import Session, select

from app.core import clock
from app.models import Device

from .helpers import World, at
from .test_schedule_versions import _occurrences, _phone_with_a_stale_schedule, _status_by_schedule, _worker


def _revoke_devices(engine) -> None:
    with Session(engine) as s:
        for device in s.exec(select(Device)).all():
            device.revoked_at = clock.utcnow()
            s.add(device)
        s.commit()


def test_not_ok_stays_on_the_card_when_the_phone_is_paired_again_without_consent(client, engine):
    w = World(client, "09:00")
    w.pair()
    _worker(engine)
    clock.freeze(at(12, 2))  # 09:02
    assert w.answer("not_ok").json()["status"] == "answered_not_ok"

    clock.freeze(at(14, 0))  # 11:00: a família pareia de novo e o termo ainda não foi aceito
    w.pair(accept_terms=False)
    today = w.today()
    assert today["status"] == "answered_not_ok"
    assert today["answered_at"] is not None and today["occurrence_id"] is not None


def test_not_ok_on_the_old_schedule_version_stays_on_the_card(client, engine):
    """Cenário E (D17, D20): o idoso troca para 11:00 (vale amanhã), o celular fica com uma agenda desatualizada
    e, amanhã às 09:05, o idoso segura 👎 na agenda antiga. O card mostra o 🆘, não o 'pending' das 11:00."""
    w = World(client, "09:00")
    _phone_with_a_stale_schedule(client, engine, w)
    assert w.answer("not_ok", local_date="2026-12-05").json()["status"] == "answered_not_ok"  # w.schedule_id é a agenda das 09:00
    assert w.today()["status"] == "answered_not_ok"


def test_not_ok_on_the_old_schedule_version_stays_after_the_worker_materializes_the_new_one(client, engine):
    w = World(client, "09:00")
    new = _phone_with_a_stale_schedule(client, engine, w)
    w.answer("not_ok", local_date="2026-12-05")

    clock.freeze(at(12, 10, day=5))
    _worker(engine)
    assert _status_by_schedule(engine, "2026-12-05") == {w.schedule_id: "answered_not_ok", new["id"]: "pending"}  # a das 11:00 já existe
    today = w.today()
    assert today["status"] == "answered_not_ok"
    assert today["due_at"].startswith("2026-12-05T12:00:00")  # 09:00 em São Paulo: a ocorrência respondida


def test_not_ok_wins_over_a_later_ok_on_the_card(client, engine):
    w = World(client, "09:00")
    w.pair()
    _worker(engine)
    w.answer("not_ok")
    w.answer("ok")
    assert w.today()["status"] == "answered_not_ok"


def test_ok_stays_on_the_card_when_the_phone_is_paired_again_without_consent(client, engine):
    w = World(client, "09:00")
    w.pair()
    _worker(engine)
    clock.freeze(at(12, 2))
    assert w.answer("ok").json()["status"] == "answered_ok"

    clock.freeze(at(14, 0))
    w.pair(accept_terms=False)
    assert w.today()["status"] == "answered_ok"


def test_no_answer_stays_on_the_card_without_a_ready_phone(client, engine):
    w = World(client, "09:00")
    w.pair()
    _worker(engine)
    clock.freeze(at(12, 36))
    _worker(engine)
    assert w.today()["status"] == "no_answer"

    w.pair(accept_terms=False)  # celular novo, sem termo: ninguém mais é cobrado, mas o que passou fica
    assert w.today()["status"] == "no_answer"


def test_pending_with_a_revoked_phone_is_awaiting_device(client, engine):
    w = World(client, "09:00")
    w.pair()
    _worker(engine)
    assert w.today()["status"] == "pending"

    _revoke_devices(engine)  # sem novo pareamento: nada será cobrado
    assert w.today()["status"] == "awaiting_device"


def test_pending_with_a_phone_paired_again_without_consent_is_awaiting_device(client, engine):
    w = World(client, "09:00")
    w.pair()
    _worker(engine)
    w.pair(accept_terms=False)
    assert w.today()["status"] == "awaiting_device"


def test_skipped_and_cancelled_do_not_count_without_a_ready_phone(client, engine):
    w = World(client, "09:00")
    w.pair()
    _phone_with_a_stale_schedule(client, engine, w)  # a troca cancelou a ocorrência das 09:00 de amanhã (já é "hoje")
    assert [o.status for o in _occurrences(engine, "2026-12-05")] == ["cancelled"]
    w.pair(accept_terms=False)
    assert w.today()["status"] == "awaiting_device"
