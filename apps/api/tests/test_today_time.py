"""D41: o `PUT /device/checkin-schedule` diz a hora que vale hoje, para o app não calcular datas."""
from app.core import clock

from .helpers import World, at


def _paired(client) -> World:
    w = World(client, None)
    w.pair()
    return w


def _choose(w: World, local_time: str) -> dict:
    r = w.set_wake_time(local_time)
    assert r.status_code == 200, r.text
    return r.json()


def test_first_time_still_ahead_counts_today(client):
    w = _paired(client)
    clock.freeze(at(21, 0))  # 18:00 em São Paulo

    assert _choose(w, "20:00")["today_time"] == "20:00"


def test_first_time_already_past_has_no_good_morning_today(client):
    w = _paired(client)
    clock.freeze(at(21, 0))  # 18:00

    assert _choose(w, "07:00")["today_time"] is None


def test_correcting_a_time_that_already_counts_today_keeps_today(client):
    w = _paired(client)
    clock.freeze(at(21, 0))  # 18:00
    _choose(w, "20:00")

    changed = _choose(w, "21:00")

    assert changed["today_time"] == "20:00"
    assert changed["valid_from"] == "2026-12-05"


def test_correction_before_any_good_morning_today_takes_the_new_time(client):
    w = _paired(client)
    clock.freeze(at(11, 0))  # 08:00
    _choose(w, "07:30")  # já passou: só amanhã

    assert _choose(w, "09:00")["today_time"] == "09:00"


def test_repeating_answers_the_same(client):
    w = _paired(client)
    clock.freeze(at(21, 0))
    _choose(w, "20:00")
    _choose(w, "21:00")

    again = _choose(w, "21:00")

    assert (again["changed"], again["today_time"]) == (False, "20:00")


def test_today_is_the_elder_day_not_the_utc_day(client):
    w = _paired(client)
    clock.freeze(at(1, 0, day=5))  # 22:00 do dia 4 em São Paulo
    _choose(w, "23:30")

    changed = _choose(w, "22:30")  # só a partir do dia 5

    assert changed["today_time"] == "23:30"
