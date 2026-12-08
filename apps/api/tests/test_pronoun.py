"""Como a família se refere ao idoso (D23): `PATCH /device/elder`, o painel e os avisos."""
import uuid

import pytest
from sqlmodel import Session, select

from app.core import clock
from app.models import Alert, Elder
from app.worker import run_once

from .helpers import FakeSender, World, at, dev, fam
from .test_schedule_versions import _worker


def _patch(client, w: World, body: dict, token: str | None = None):
    return client.patch("/v1/device/elder", json=body, headers=dev(token or w.token))


def _stored(engine, w: World) -> str | None:
    with Session(engine) as s:
        return s.get(Elder, uuid.UUID(w.elder_id)).pronoun


@pytest.mark.parametrize("pronoun", ["she", "he", None])
def test_device_sets_the_pronoun(client, engine, pronoun):
    w = World(client)
    w.pair()
    r = _patch(client, w, {"pronoun": pronoun})
    assert r.status_code == 200, r.text
    assert r.json() == {"pronoun": pronoun}
    assert _stored(engine, w) == pronoun


def test_null_goes_back_to_only_the_name_and_repeating_is_harmless(client, engine):
    w = World(client)
    w.pair()
    for _ in range(2):
        assert _patch(client, w, {"pronoun": "she"}).json() == {"pronoun": "she"}
    assert _patch(client, w, {"pronoun": None}).json() == {"pronoun": None}
    assert _stored(engine, w) is None


@pytest.mark.parametrize("body", [{"pronoun": "they"}, {"pronoun": "ela"}, {"pronoun": ""}, {"pronoun": 1}, {}])
def test_invalid_pronoun_is_422_and_changes_nothing(client, engine, body):
    w = World(client)
    w.pair()
    _patch(client, w, {"pronoun": "he"})
    r = _patch(client, w, body)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    assert _stored(engine, w) == "he"


def test_pronoun_requires_consent_and_a_device_token(client):
    w = World(client)
    w.pair(accept_terms=False)
    r = _patch(client, w, {"pronoun": "she"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_required"
    assert client.patch("/v1/device/elder", json={"pronoun": "she"}).status_code == 401


def test_family_panel_shows_the_pronoun(client):
    w = World(client)
    assert client.get(f"/v1/family/elders/{w.elder_id}", headers=fam(w.ana)).json()["pronoun"] is None
    w.pair()
    _patch(client, w, {"pronoun": "she"})
    detail = client.get(f"/v1/family/elders/{w.elder_id}", headers=fam(w.ana)).json()
    (listed,) = client.get("/v1/family/elders", headers=fam(w.ana)).json()
    assert detail["pronoun"] == listed["pronoun"] == "she"


def test_family_cannot_set_the_pronoun_through_the_elder_patch(client):
    """Só o idoso escolhe (D23): `PATCH /family/elders/{id}` ignora o campo, como ignora qualquer desconhecido."""
    w = World(client)
    client.patch(f"/v1/family/elders/{w.elder_id}", json={"pronoun": "she"}, headers=fam(w.ana))
    assert client.get(f"/v1/family/elders/{w.elder_id}", headers=fam(w.ana)).json()["pronoun"] is None


def _alerts(engine, alert_type: str) -> list[Alert]:
    with Session(engine) as s:
        return list(s.exec(select(Alert).where(Alert.type == alert_type)).all())


@pytest.mark.parametrize(
    "pronoun, body",
    [
        ("she", "Ligue agora para saber como ela está."),
        ("he", "Ligue agora para saber como ele está."),
        (None, "Ligue agora para saber como Maria está."),
    ],
)
def test_not_ok_push_uses_the_pronoun_the_elder_chose(client, engine, pronoun, body):
    w = World(client)
    w.pair()
    _patch(client, w, {"pronoun": pronoun})
    _worker(engine)
    assert w.answer("not_ok").status_code == 200
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    (push,) = [m for m in sender.sent if m["data"]["type"] == "not_ok"]
    assert push["title"] == "Maria disse que não está bem"
    assert push["body"] == body
    assert push["urgent"] is True


def test_pronoun_is_kept_in_the_alert_when_it_is_created(client, engine):
    """Vale para os avisos criados depois; os já criados não mudam."""
    w = World(client)
    w.pair()  # o device_ready nasce antes de qualquer escolha
    _patch(client, w, {"pronoun": "she"})
    _worker(engine)
    w.answer("not_ok")
    _patch(client, w, {"pronoun": "he"})  # a escolha muda depois

    (ready,) = _alerts(engine, "device_ready")
    (not_ok,) = _alerts(engine, "not_ok")
    assert ready.payload["pronoun"] is None
    assert not_ok.payload["pronoun"] == "she"
    from app.services import alerts

    assert alerts.render_push(not_ok)[1] == "Ligue agora para saber como ela está."  # o alerta já criado não muda


def test_other_notices_keep_the_name_without_an_article(client, engine):
    w = World(client)
    w.pair()
    _patch(client, w, {"pronoun": "she"})
    _worker(engine)
    clock.freeze(at(12, 2))
    w.answer("ok")
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    (push,) = [m for m in sender.sent if m["data"]["type"] == "ok"]
    assert push["title"] == "Maria deu bom dia 👍" and push["body"] == "Às 09:02."
