import uuid

import jwt
from sqlmodel import Session, select

from app.core import clock
from app.core.config import Settings
from app.models import Alert
from app.worker import run_once

from .helpers import FakeSender, World, at, dev, fam

GOOD = {
    "battery_pct": 64,
    "charging": False,
    "permissions": {
        "notifications": "granted",
        "exact_alarm": "granted",
        "full_screen_intent": "granted",
        "battery_optimization_ignored": False,
    },
    "next_alarm_at": "2026-12-05T12:00:00Z",
    "pending_queue_size": 0,
}


def test_heartbeat_ok_then_permission_lost_alerts_family(client, engine):
    w = World(client)
    w.pair()
    r = client.post("/v1/device/heartbeat", json=GOOD, headers=dev(w.token))
    assert r.json()["health"] == "warning"  # só a otimização de bateria ligada
    assert r.json()["issues"] == ["battery_optimization_on"]

    bad = {**GOOD, "permissions": {**GOOD["permissions"], "full_screen_intent": "denied"}}
    r = client.post("/v1/device/heartbeat", json=bad, headers=dev(w.token))
    assert r.json()["health"] == "critical" and "full_screen_intent_off" in r.json()["issues"]

    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
        assert len(s.exec(select(Alert).where(Alert.type == "permission_lost")).all()) == 1
    assert any("perdeu uma permissão" in m["title"] for m in sender.sent)

    # mandar o mesmo estado de novo não cria outro alerta (só a transição alerta)
    client.post("/v1/device/heartbeat", json=bad, headers=dev(w.token))
    with Session(engine) as s:
        assert len(s.exec(select(Alert).where(Alert.type == "permission_lost")).all()) == 1


def test_no_alarm_scheduled_is_critical(client):
    w = World(client)
    w.pair()
    r = client.post("/v1/device/heartbeat", json={**GOOD, "next_alarm_at": None}, headers=dev(w.token))
    assert "no_alarm_scheduled" in r.json()["issues"] and r.json()["health"] == "critical"


def test_family_sees_device_health(client):
    w = World(client)
    w.pair()
    client.post("/v1/device/heartbeat", json=GOOD, headers=dev(w.token))
    detail = client.get(f"/v1/family/elders/{w.elder_id}", headers=fam(w.ana)).json()
    assert detail["device"]["battery_pct"] == 64


def test_silent_device_alert_once_per_day(client, engine):
    w = World(client)
    w.pair()
    sender = FakeSender()
    clock.freeze(at(11, 0) + __import__("datetime").timedelta(hours=25))  # menos de 26 h
    with Session(engine) as s:
        assert run_once(s, sender)["silent_devices"] == 0
    clock.freeze(at(11, 0) + __import__("datetime").timedelta(hours=27))
    with Session(engine) as s:
        assert run_once(s, sender)["silent_devices"] == 1
        assert run_once(s, sender)["silent_devices"] == 0
        assert len(s.exec(select(Alert).where(Alert.type == "device_silent")).all()) == 1


def test_alert_without_push_token_is_kept_for_retry(client, engine):
    w = World(client)
    w.pair()
    with Session(engine) as s:
        from app.models import Profile

        p = s.get(Profile, w.ana)
        p.push_token = None
        s.add(p)
        s.commit()
    w.answer("not_ok")
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
        alert = s.exec(select(Alert).where(Alert.type == "not_ok")).one()
        assert alert.sent_at is None and alert.last_error == "sem_push_token"


def test_push_failure_retries_with_backoff(client, engine):
    w = World(client)
    w.pair()
    w.answer("not_ok")
    broken = FakeSender(fail=True)
    with Session(engine) as s:
        run_once(s, broken)
        alert = s.exec(select(Alert).where(Alert.type == "not_ok")).one()
        assert alert.sent_at is None and alert.attempts == 1 and "rede" in alert.last_error

    good = FakeSender()
    with Session(engine) as s:
        run_once(s, good)  # ainda dentro da espera: não tenta
        assert good.sent == []
    clock.freeze(clock.utcnow() + __import__("datetime").timedelta(minutes=2))
    with Session(engine) as s:
        run_once(s, good)
        assert len([m for m in good.sent if m["data"]["type"] == "not_ok"]) == 1


def test_requires_authentication(client):
    assert client.get("/v1/family/elders").status_code == 401
    assert client.get("/v1/family/elders", headers={"Authorization": "Bearer lixo"}).status_code == 401
    assert client.get("/v1/device/schedule").status_code == 401
    assert client.get("/v1/device/schedule", headers=dev("token-falso")).status_code == 401


def test_supabase_jwt_mode(client, monkeypatch):
    secret = "segredo-de-teste-com-32-caracteres!!"
    monkeypatch.setattr(
        "app.core.security.get_settings",
        lambda: Settings(auth_mode="supabase", supabase_jwt_secret=secret),
    )
    user = uuid.uuid4()
    token = jwt.encode({"sub": str(user), "aud": "authenticated"}, secret, algorithm="HS256")
    ok = client.post("/v1/family/profile", json={"display_name": "Ana"}, headers={"Authorization": f"Bearer {token}"})
    assert ok.status_code == 200 and ok.json()["id"] == str(user)

    forged = jwt.encode({"sub": str(user), "aud": "authenticated"}, "outro-segredo-com-32-caracteres!!!", algorithm="HS256")
    assert client.post("/v1/family/profile", json={"display_name": "X"}, headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    # o modo dev não vale quando o modo é supabase
    assert client.post("/v1/family/profile", json={"display_name": "X"}, headers=fam(user)).status_code == 401


def test_dev_auth_blocked_in_production():
    import pytest

    with pytest.raises(RuntimeError):
        Settings(env="production", auth_mode="dev").assert_safe()
