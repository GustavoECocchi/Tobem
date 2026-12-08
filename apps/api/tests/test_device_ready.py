"""Sem celular pronto, ninguém é cobrado (D19). "Pronto desde" = created_at do 1º consentimento."""
import uuid

from sqlmodel import Session, select

from app.core import clock
from app.models import Alert, Device, ElderMember
from app.worker import run_once

from .helpers import FakeSender, World, at, fam
from .test_schedule_versions import _no_answer_alerts, _occurrences, _worker


def _device_ready_alerts(engine) -> list[Alert]:
    with Session(engine) as s:
        return list(s.exec(select(Alert).where(Alert.type == "device_ready")).all())


def _statuses(engine, local_date: str) -> list[str]:
    return [o.status for o in _occurrences(engine, local_date)]


def test_elder_without_a_phone_is_never_charged(client, engine):
    w = World(client, "09:00")  # a família cadastrou o idoso, mas ninguém conectou o celular
    assert _worker(engine)["materialized"] == 0
    assert _occurrences(engine, "2026-12-04") == [] and _occurrences(engine, "2026-12-05") == []

    clock.freeze(at(12, 36))  # 09:36: passou o prazo
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    assert _no_answer_alerts(engine) == []
    assert sender.sent == []
    assert w.today()["status"] == "awaiting_device"


def test_paired_phone_without_consent_is_not_ready(client, engine):
    w = World(client, "09:00")
    w.pair(accept_terms=False)
    assert _worker(engine)["materialized"] == 0
    assert w.today()["status"] == "awaiting_device"
    assert _device_ready_alerts(engine) == []


def test_consent_makes_the_phone_ready_and_tells_the_family(client, engine):
    w = World(client, "09:00")
    w.pair(accept_terms=False)
    assert _worker(engine)["materialized"] == 0

    w.consent()
    assert len(_device_ready_alerts(engine)) == 1
    sender = FakeSender()
    with Session(engine) as s:
        result = run_once(s, sender)
    assert result["materialized"] >= 1
    assert w.today()["status"] == "pending"
    assert len(sender.sent) == 1
    assert sender.sent[0]["title"] == "O celular de Maria está pronto ✅"
    assert sender.sent[0]["body"] == "O bom dia começa no próximo horário."
    assert sender.sent[0]["urgent"] is False


def test_phone_ready_after_todays_time_is_not_charged_today_but_is_tomorrow(client, engine):
    w = World(client, "09:00")
    clock.freeze(at(18, 0))  # 15:00 em São Paulo: o bom dia de hoje (09:00) já passou
    w.pair()
    _worker(engine)
    assert _occurrences(engine, "2026-12-04") == []  # nasceria já vencida: não nasce
    assert _statuses(engine, "2026-12-05") == ["pending"]
    assert w.today()["status"] == "not_scheduled"  # nada será cobrado hoje

    clock.freeze(at(19, 0))
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    assert _no_answer_alerts(engine) == []
    assert [m["title"] for m in sender.sent if m["urgent"]] == []  # nenhum "não respondeu"


def test_phone_ready_before_todays_time_is_charged_today(client, engine):
    w = World(client, "09:00")
    w.pair()  # 08:00
    _worker(engine)
    assert _statuses(engine, "2026-12-04") == ["pending"]
    assert _statuses(engine, "2026-12-05") == ["pending"]


def test_revoked_phone_cancels_the_pending_occurrence_without_alert(client, engine):
    w = World(client, "09:00")
    w.pair()
    _worker(engine)
    with Session(engine) as s:
        device = s.exec(select(Device)).one()
        device.revoked_at = clock.utcnow()
        s.add(device)
        s.commit()

    clock.freeze(at(12, 36))
    assert _worker(engine)["escalated"] == 0
    assert _statuses(engine, "2026-12-04") == ["cancelled"]
    assert _no_answer_alerts(engine) == []
    assert _worker(engine)["escalated"] == 0  # rodar de novo não muda nada


def test_phone_replaced_after_the_time_does_not_charge_that_day(client, engine):
    w = World(client, "09:00")
    w.pair()
    _worker(engine)  # ocorrência das 09:00 (12:00Z) pendente
    clock.freeze(at(12, 20))
    w.pair()  # o celular novo só fica pronto às 09:20, depois do horário

    clock.freeze(at(12, 36))
    assert _worker(engine)["escalated"] == 0
    assert _statuses(engine, "2026-12-04") == ["cancelled"]
    assert _no_answer_alerts(engine) == []


def test_phone_replaced_before_the_time_still_charges(client, engine):
    w = World(client, "09:00")
    w.pair()
    _worker(engine)
    clock.freeze(at(11, 30))
    w.pair()  # o celular novo fica pronto às 08:30, antes do horário das 09:00

    clock.freeze(at(12, 36))
    assert _worker(engine)["escalated"] == 1
    assert _statuses(engine, "2026-12-04") == ["no_answer"]
    assert len(_no_answer_alerts(engine)) == 1


def test_consent_sent_twice_creates_a_single_device_ready_per_family_member(client, engine):
    w = World(client)
    joao = uuid.uuid4()
    client.post("/v1/family/profile", json={"display_name": "João"}, headers=fam(joao))
    with Session(engine) as s:
        s.add(ElderMember(elder_id=uuid.UUID(w.elder_id), user_id=joao, role="member"))
        s.commit()

    w.pair(accept_terms=False)
    w.consent()
    w.consent()  # reenvio (ex.: o celular não recebeu a resposta e tentou de novo)
    recipients = sorted(str(a.recipient_user_id) for a in _device_ready_alerts(engine))
    assert recipients == sorted([str(w.ana), str(joao)])


def test_every_new_phone_tells_the_family_when_it_becomes_ready(client, engine):
    """Também ajuda a família a perceber uma conexão de celular que ela não fez."""
    w = World(client)
    w.pair()
    w.pair()  # outro celular conectado ao mesmo idoso
    assert len(_device_ready_alerts(engine)) == 2


def test_consent_is_recorded_with_the_server_clock(client, engine):
    from app.models import Consent

    w = World(client)
    w.pair(accept_terms=False)
    clock.freeze(at(11, 7))
    r = client.post(
        "/v1/device/consent",
        json={"terms_version": "2026-12-01", "text_hash": "abcdef1234567890", "accepted_at": "2020-01-01T00:00:00Z"},
        headers={"Authorization": f"Device {w.token}"},
    )
    assert r.status_code == 204
    with Session(engine) as s:
        consent = s.exec(select(Consent)).one()
        assert consent.created_at == at(11, 7)  # relógio do servidor, não o `accepted_at` do celular
