"""Painel da família: `checkin_time` é o de hoje e `scheduled_change` é a troca marcada para amanhã (D20)."""
from app.core import clock

from .helpers import World, at, fam
from .test_schedule_versions import _change_time

ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]


def _detail(client, w: World) -> dict:
    r = client.get(f"/v1/family/elders/{w.elder_id}", headers=fam(w.ana))
    assert r.status_code == 200, r.text
    return r.json()


def _listed(client, w: World) -> dict:
    r = client.get("/v1/family/elders", headers=fam(w.ana))
    assert r.status_code == 200, r.text
    (elder,) = r.json()
    return elder


def test_change_shows_todays_time_and_the_change_scheduled_for_tomorrow(client):
    """08:00, 09:00 -> 08:30: o painel mostra 09:00 (hoje) e a troca para 08:30 a partir de amanhã."""
    w = World(client, "09:00")
    w.pair()
    _change_time(client, w, "08:30")
    expected = {"checkin_time": "08:30", "days_of_week": ALL_DAYS, "valid_from": "2026-12-05"}
    for elder in (_detail(client, w), _listed(client, w)):  # o detalhe e a lista usam o mesmo resumo
        assert elder["checkin_time"] == "09:00"
        assert elder["days_of_week"] == ALL_DAYS
        assert elder["scheduled_change"] == expected


def test_two_changes_show_only_the_last_as_the_scheduled_change(client):
    w = World(client, "09:00")
    w.pair()
    _change_time(client, w, "10:00")
    _change_time(client, w, "11:00")
    detail = _detail(client, w)
    assert detail["checkin_time"] == "09:00"
    assert detail["scheduled_change"] == {"checkin_time": "11:00", "days_of_week": ALL_DAYS, "valid_from": "2026-12-05"}


def test_change_of_days_only_is_also_a_scheduled_change(client):
    w = World(client, "09:00")
    w.pair()
    r = client.put(
        f"/v1/family/elders/{w.elder_id}/checkin-schedule",
        json={"local_time": "09:00", "days_of_week": [1, 2, 3, 4]},
        headers=fam(w.ana),
    )
    assert r.status_code == 200, r.text
    detail = _detail(client, w)
    assert detail["days_of_week"] == ALL_DAYS  # hoje (sexta) ainda vale a agenda de todos os dias
    assert detail["scheduled_change"] == {"checkin_time": "09:00", "days_of_week": [1, 2, 3, 4], "valid_from": "2026-12-05"}


def test_the_change_becomes_the_current_schedule_tomorrow(client):
    w = World(client, "09:00")
    w.pair()
    _change_time(client, w, "10:00")
    clock.freeze(at(11, 0, day=5))  # amanhã, 08:00 em São Paulo
    detail = _detail(client, w)
    assert detail["checkin_time"] == "10:00"
    assert detail["scheduled_change"] is None


def test_no_scheduled_change_without_a_change(client):
    w = World(client, "09:00")
    w.pair()
    detail = _detail(client, w)
    assert detail["checkin_time"] == "09:00"
    assert detail["scheduled_change"] is None
    assert _listed(client, w)["scheduled_change"] is None


def test_no_scheduled_change_when_the_first_schedule_has_not_started(client):
    """Idoso criado depois do horário: a 1ª versão começa amanhã e nenhuma vale hoje. Não é uma 'troca'."""
    w = World(client, "07:00")
    w.pair()
    detail = _detail(client, w)
    assert detail["checkin_time"] == "07:00"  # o próximo, como já era
    assert detail["scheduled_change"] is None


def test_change_before_the_first_schedule_starts_is_not_a_scheduled_change_either(client):
    w = World(client, "07:00")
    w.pair()
    _change_time(client, w, "10:00")
    detail = _detail(client, w)
    assert detail["checkin_time"] == "10:00"
    assert detail["scheduled_change"] is None
