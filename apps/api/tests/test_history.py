"""Histórico de check-ins para a família: GET /v1/family/elders/{id}/occurrences."""
from sqlmodel import Session

from app.worker import run_once

from .helpers import FakeSender, World, fam


def _dates(client, w: World, query: str) -> list[str]:
    r = client.get(f"/v1/family/elders/{w.elder_id}/occurrences{query}", headers=fam(w.ana))
    assert r.status_code == 200, r.text
    return [o["local_date"] for o in r.json()]


def test_history_from_filter_is_respected(client, engine):
    w = World(client)
    w.pair()
    with Session(engine) as s:
        run_once(s, FakeSender())  # materializa 04/12 e 05/12

    assert _dates(client, w, "?from=2026-12-05&to=2026-12-05") == ["2026-12-05"]
    assert _dates(client, w, "?from=2026-12-04&to=2026-12-04") == ["2026-12-04"]
    assert _dates(client, w, "?from=2026-12-04&to=2026-12-05") == ["2026-12-05", "2026-12-04"]
    assert _dates(client, w, "?from=2026-12-06&to=2026-12-07") == []


def test_history_rejects_invalid_from(client):
    w = World(client)
    r = client.get(f"/v1/family/elders/{w.elder_id}/occurrences?from=ontem", headers=fam(w.ana))
    assert r.status_code == 422
