from datetime import timedelta

from sqlmodel import Session

from app.core import clock
from app.models import PairingCode

from .helpers import World, dev, fam


def test_invalid_code(client):
    r = client.post("/v1/device/pair", json={"code": "000000", "platform": "android"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "pairing_code_invalid"


def test_malformed_code_is_validation_error(client):
    r = client.post("/v1/device/pair", json={"code": "12ab", "platform": "android"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_code_is_single_use(client):
    w = World(client)
    code = client.post(f"/v1/family/elders/{w.elder_id}/pairing-codes", headers=fam(w.ana)).json()["code"]
    assert client.post("/v1/device/pair", json={"code": code}).status_code == 200
    again = client.post("/v1/device/pair", json={"code": code})
    assert again.status_code == 400 and again.json()["error"]["code"] == "pairing_code_used"


def test_code_expires(client):
    w = World(client)
    code = client.post(f"/v1/family/elders/{w.elder_id}/pairing-codes", headers=fam(w.ana)).json()["code"]
    clock.freeze(clock.utcnow() + timedelta(minutes=31))
    r = client.post("/v1/device/pair", json={"code": code})
    assert r.status_code == 400 and r.json()["error"]["code"] == "pairing_code_expired"


def test_pairing_new_phone_revokes_old_one(client):
    w = World(client)
    old_token = w.pair()
    new_token = w.pair()
    assert old_token != new_token
    r = client.get("/v1/device/schedule", headers=dev(old_token))
    assert r.status_code == 401 and r.json()["error"]["code"] == "device_revoked"
    assert client.get("/v1/device/schedule", headers=dev(new_token)).status_code == 200


def test_device_token_is_stored_hashed(client, engine):
    from sqlmodel import select

    from app.models import Device

    w = World(client)
    token = w.pair()
    with Session(engine) as s:
        device = s.exec(select(Device)).first()
        assert device.token_hash != token and len(device.token_hash) == 64


def test_only_admin_creates_pairing_code(client, engine):
    import uuid

    from app.models import ElderMember

    w = World(client)
    joao = uuid.uuid4()
    client.post("/v1/family/profile", json={"display_name": "João"}, headers=fam(joao))
    with Session(engine) as s:
        s.add(ElderMember(elder_id=uuid.UUID(w.elder_id), user_id=joao, role="member"))
        s.commit()
    r = client.post(f"/v1/family/elders/{w.elder_id}/pairing-codes", headers=fam(joao))
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"


def test_stranger_cannot_see_elder(client):
    import uuid

    w = World(client)
    stranger = uuid.uuid4()
    client.post("/v1/family/profile", json={"display_name": "Intruso"}, headers=fam(stranger))
    r = client.get(f"/v1/family/elders/{w.elder_id}", headers=fam(stranger))
    assert r.status_code == 404
    assert PairingCode  # modelo importado para garantir a tabela


def _family_names(client, w):
    code = client.post(f"/v1/family/elders/{w.elder_id}/pairing-codes", headers=fam(w.ana)).json()["code"]
    r = client.post("/v1/device/pair", json={"code": code})
    assert r.status_code == 200, r.text
    return r.json()["family_names"]


def test_pair_returns_the_family_names(client):
    w = World(client)
    assert _family_names(client, w) == ["Ana"]


def test_family_names_include_members_without_alerts_admin_first(client, engine):
    """D37: o termo diz quem vai ver as respostas, e todo membro vê o painel."""
    import uuid
    from datetime import timedelta

    from app.models import ElderMember

    w = World(client)
    now = clock.utcnow()
    # nome do membro, papel, recebe alertas, minutos depois (negativo = antes da Ana)
    members = [
        ("Zeca", "member", True, -60),
        ("Rita", "member", False, 10),
        ("João", "member", True, 10),
        ("Bia", "admin", True, 30),
    ]
    with Session(engine) as s:
        for name, role, alerts_on, minutes in members:
            user = uuid.uuid4()
            client.post("/v1/family/profile", json={"display_name": name}, headers=fam(user))
            s.add(
                ElderMember(
                    elder_id=uuid.UUID(w.elder_id),
                    user_id=user,
                    role=role,
                    receives_alerts=alerts_on,
                    created_at=now + timedelta(minutes=minutes),
                )
            )
        s.commit()

    assert _family_names(client, w) == ["Ana", "Bia", "Zeca", "João", "Rita"]
