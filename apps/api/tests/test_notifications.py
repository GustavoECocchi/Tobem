"""Toda resposta do idoso notifica a família (D18): tipo de alerta de cada transição e canais do Android."""
import os
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from sqlmodel import Session, select

from app.core import clock
from app.i18n import PUSH
from app.models import Alert
from app.models.alert import ALERT_TYPES
from app.services import alerts
from app.worker import run_once

from .helpers import FakeSender, World, at, fam
from .test_schedule_versions import _phone_with_a_stale_schedule, _status_by_schedule, _worker

API_DIR = Path(__file__).resolve().parents[1]


def _types(engine) -> list[str]:
    """Tipos dos alertas das respostas; o `device_ready` do pareamento e o `wake_time_set` da hora escolhida
    pelo idoso ficam de fora."""
    with Session(engine) as s:
        return sorted(a.type for a in s.exec(select(Alert)).all() if a.type not in ("device_ready", "wake_time_set"))


def _escalate(client, engine, w: World) -> None:
    """Materializa e deixa o prazo passar (09:35 em São Paulo): a ocorrência vira no_answer."""
    _worker(engine)
    clock.freeze(at(12, 36))
    _worker(engine)
    assert w.today()["status"] == "no_answer"


def test_ok_answer_notifies_family_with_the_server_local_time(client, engine):
    w = World(client)
    w.pair()
    _worker(engine)
    clock.freeze(at(12, 2))  # 09:02 em São Paulo
    assert w.answer("ok").json()["status"] == "answered_ok"
    assert _types(engine) == ["ok"]
    with Session(engine) as s:
        assert s.exec(select(Alert).where(Alert.type == "ok")).one().payload["received_local"] == "09:02"

    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    pushes = [m for m in sender.sent if m["data"]["type"] == "ok"]
    assert len(pushes) == 1
    assert pushes[0]["title"] == "Maria deu bom dia 👍"
    assert pushes[0]["body"] == "Às 09:02."
    assert pushes[0]["token"] == "ExponentPushToken[ana]"
    assert pushes[0]["urgent"] is False


def test_ok_push_uses_the_server_clock_not_the_phone_clock(client, engine):
    """O celular diz 08:15 (relógio errado); o servidor recebe às 09:02: o push diz 09:02 (docs/03, "Sem internet")."""
    w = World(client)
    w.pair()
    _worker(engine)
    clock.freeze(at(12, 2))  # 09:02 em São Paulo
    r = w.answer("ok", answered_at=at(11, 15).isoformat())  # 08:15 no relógio do celular
    assert r.json()["status"] == "answered_ok"
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    pushes = [m for m in sender.sent if m["data"]["type"] == "ok"]
    assert [m["body"] for m in pushes] == ["Às 09:02."]


def test_late_answer_push_shows_the_server_time(client, engine):
    w = World(client)
    w.pair()
    _escalate(client, engine, w)
    clock.freeze(at(13, 0))  # 10:00 em São Paulo
    r = w.answer("ok", answered_at=at(11, 0).isoformat())  # 08:00 no relógio do celular
    assert r.json()["late"] is True
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    pushes = [m for m in sender.sent if m["data"]["type"] == "late_answer"]
    assert len(pushes) == 1
    assert pushes[0]["title"] == "Maria respondeu 👍"
    assert pushes[0]["body"] == "Recebido às 10:00. O bom dia chegou com atraso."
    assert pushes[0]["urgent"] is False


def test_ok_from_no_answer_is_only_late_answer(client, engine):
    w = World(client)
    w.pair()
    _escalate(client, engine, w)
    clock.freeze(at(13, 0))
    r = w.answer("ok").json()
    assert r["status"] == "answered_ok" and r["late"] is True
    assert _types(engine) == ["late_answer", "no_answer"]  # sem "ok" junto


def test_not_ok_from_no_answer_is_only_not_ok(client, engine):
    w = World(client)
    w.pair()
    _escalate(client, engine, w)
    clock.freeze(at(13, 0))
    r = w.answer("not_ok").json()
    assert r["status"] == "answered_not_ok" and r["late"] is True
    assert _types(engine) == ["no_answer", "not_ok"]  # sem "late_answer" junto


def test_not_ok_from_pending_is_only_not_ok(client, engine):
    w = World(client)
    w.pair()
    _worker(engine)
    w.answer("not_ok")
    assert _types(engine) == ["not_ok"]


def test_ok_from_skipped_is_only_ok(client, engine):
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
    assert w.answer("ok").json()["status"] == "answered_ok"
    assert _types(engine) == ["ok"]


def test_ok_from_cancelled_is_only_ok(client, engine):
    w = World(client, "09:00")
    _phone_with_a_stale_schedule(client, engine, w, answer_today=False)  # a troca cancelou a ocorrência de amanhã
    assert _status_by_schedule(engine, "2026-12-05") == {w.schedule_id: "cancelled"}
    assert w.answer("ok", local_date="2026-12-05").json()["status"] == "answered_ok"  # agenda antiga, ocorrência cancelled
    assert _types(engine) == ["ok"]


def test_ok_alert_is_not_duplicated_by_replay_or_a_second_ok(client, engine):
    w = World(client)
    w.pair()
    event = uuid.uuid4()
    w.answer("ok", event_id=event)
    w.answer("ok", event_id=event)  # reenvio da fila
    w.answer("ok")  # outro evento, mesma ocorrência
    assert _types(engine) == ["ok"]


@pytest.mark.parametrize("alert_type", sorted(alerts.HIGH_PRIORITY))
def test_urgent_types_use_the_alertas_channel_with_high_priority(alert_type):
    msg = alerts.build_expo_message("ExponentPushToken[x]", "t", "b", {"type": alert_type}, urgent=True)
    assert msg["channelId"] == "alertas"
    assert msg["priority"] == "high"


@pytest.mark.parametrize("alert_type", sorted(set(ALERT_TYPES) - alerts.HIGH_PRIORITY))
def test_other_types_use_the_avisos_channel_with_normal_priority(client, engine, alert_type):
    """Pelo dispatch de verdade: o tipo decide `urgent`, e `urgent` decide o canal."""
    w = World(client)
    w.pair()
    with Session(engine) as s:
        s.add(Alert(elder_id=uuid.UUID(w.elder_id), type=alert_type, recipient_user_id=w.ana, payload={"received_local": "09:02"}))
        s.commit()
    sender = FakeSender()
    with Session(engine) as s:
        alerts.dispatch_pending(s, sender, clock.utcnow())
    urgent_flags = [m["urgent"] for m in sender.sent if m["data"]["type"] == alert_type]
    assert urgent_flags and not any(urgent_flags)
    msg = alerts.build_expo_message("ExponentPushToken[x]", "t", "b", {"type": alert_type}, urgent=False)
    assert msg["channelId"] == "avisos"
    assert msg["priority"] == "default"


def test_high_priority_types_are_alert_types():
    assert alerts.HIGH_PRIORITY <= set(ALERT_TYPES)


def _push_cases():
    return [(t, variant, pronoun) for t, variants in PUSH.items() for variant in variants for pronoun in ("she", "he", None)]


def test_every_alert_type_has_push_text():
    assert set(PUSH) == set(ALERT_TYPES)


@pytest.mark.parametrize("alert_type, variant, pronoun", _push_cases())
def test_every_alert_type_variant_and_pronoun_renders(alert_type, variant, pronoun):
    """Todas as variantes de todos os tipos, com os três valores de pronome."""
    alert = Alert(
        elder_id=uuid.uuid4(),
        type=alert_type,
        recipient_user_id=uuid.uuid4(),
        payload={
            "elder_name": "Maria", "pronoun": pronoun, "received_local": "09:02", "who": "Ana",
            "wake_time": "7h30", "variant": variant,
        },
    )
    title, body = alerts.render_push(alert)
    assert title and body and "{" not in title + body


def test_push_has_the_expected_variants():
    assert set(PUSH["wake_time_set"]) == {"first_today", "first_tomorrow", "change"}
    assert set(PUSH["device_ready"]) == {"has_schedule", "no_schedule"}


# ---------------------------------------------------------------- migração do tipo de alerta


def _alembic(db: Path, *args: str) -> None:
    env = {**os.environ, "TOBEM_DATABASE_URL": f"sqlite:///{db}"}
    r = subprocess.run([sys.executable, "-m", "alembic", *args], cwd=API_DIR, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_migrations_apply_and_accept_the_new_alert_types(tmp_path):
    db = tmp_path / "migrado.db"
    _alembic(db, "upgrade", "head")
    _alembic(db, "check")  # o esquema migrado não diverge dos modelos

    def insert(alert_type: str) -> None:
        with sqlite3.connect(db) as conn:
            conn.execute(
                "INSERT INTO alerts (id, elder_id, type, recipient_user_id, channel, payload, attempts, created_at)"
                " VALUES (?, ?, ?, ?, 'push', '{}', 0, '2026-12-04 11:00:00')",
                (uuid.uuid4().hex, uuid.uuid4().hex, alert_type, uuid.uuid4().hex),
            )

    for alert_type in ALERT_TYPES:  # o CHECK `alerts_type` do banco aceita todos os tipos do modelo
        insert(alert_type)
    assert "wake_time_set" in ALERT_TYPES
    with pytest.raises(sqlite3.IntegrityError):
        insert("tipo_inexistente")

    def insert_schedule(created_by: str | None, created_by_device: str | None) -> None:
        with sqlite3.connect(db) as conn:
            conn.execute(
                "INSERT INTO schedules (id, elder_id, kind, title, local_time, days_of_week, valid_from, payload,"
                " created_by, created_by_device, created_at)"
                " VALUES (?, ?, 'checkin', 'Bom dia', '09:00:00', '[0,1,2,3,4,5,6]', '2026-12-04', '{}', ?, ?,"
                " '2026-12-04 11:00:00')",
                (uuid.uuid4().hex, uuid.uuid4().hex, created_by, created_by_device),
            )

    insert_schedule(uuid.uuid4().hex, None)  # criada pela família
    insert_schedule(None, uuid.uuid4().hex)  # criada pelo celular do idoso (D21)
    with pytest.raises(sqlite3.IntegrityError):  # `schedules_created_by_one`: sem nenhum criador
        insert_schedule(None, None)
    with pytest.raises(sqlite3.IntegrityError):  # ...e com os dois
        insert_schedule(uuid.uuid4().hex, uuid.uuid4().hex)

    def insert_elder(pronoun: str | None) -> None:
        with sqlite3.connect(db) as conn:
            conn.execute(
                "INSERT INTO elders (id, display_name, timezone, retry_interval_min, max_device_retries,"
                " server_grace_min, early_window_min, created_by, created_at, pronoun)"
                " VALUES (?, 'Maria', 'America/Sao_Paulo', 10, 2, 35, 180, ?, '2026-12-04 11:00:00', ?)",
                (uuid.uuid4().hex, uuid.uuid4().hex, pronoun),
            )

    for pronoun in ("she", "he", None):  # `elders_pronoun`: nulo = só o nome (D23)
        insert_elder(pronoun)
    with pytest.raises(sqlite3.IntegrityError):
        insert_elder("they")
