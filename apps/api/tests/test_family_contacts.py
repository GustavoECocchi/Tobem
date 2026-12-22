"""D43: o celular do idoso recebe os contatos da família, para poder ligar sem internet."""
import uuid

from sqlmodel import Session

from app.models import ElderMember, Profile

from .helpers import World, dev, fam


def _schedule(client, w: World):
    r = client.get("/v1/device/schedule", headers=dev(w.token))
    assert r.status_code == 200, r.text
    return r


def _member(client, engine, w: World, name: str, phone: str | None, receives_alerts: bool = True) -> uuid.UUID:
    user = uuid.uuid4()
    client.post("/v1/family/profile", json={"display_name": name, "phone": phone}, headers=fam(user))
    with Session(engine) as s:
        s.add(ElderMember(elder_id=uuid.UUID(w.elder_id), user_id=user, role="member", receives_alerts=receives_alerts))
        s.commit()
    return user


def test_schedule_brings_the_family_contacts_in_the_same_order_as_the_pairing(client, engine):
    w = World(client)
    _member(client, engine, w, "João", "+55 11 98888-0000", receives_alerts=False)
    _member(client, engine, w, "Rita", "   ")
    w.pair()

    family = _schedule(client, w).json()["family"]

    assert family == [
        {"name": "Ana", "phone": None, "receives_alerts": True},
        {"name": "João", "phone": "+55 11 98888-0000", "receives_alerts": False},
        {"name": "Rita", "phone": None, "receives_alerts": True},
    ]


def test_changing_a_phone_changes_the_etag(client, engine):
    w = World(client)
    w.pair()
    before = _schedule(client, w).headers["ETag"]

    with Session(engine) as s:
        ana = s.get(Profile, w.ana)
        ana.phone = "+5511977770000"
        s.add(ana)
        s.commit()

    after = client.get("/v1/device/schedule", headers={**dev(w.token), "If-None-Match": before})
    assert after.status_code == 200
    assert after.headers["ETag"] != before
    assert after.json()["family"][0]["phone"] == "+5511977770000"
