"""O questionário do idoso (D21): ele escolhe e muda a hora em que acorda, pelo celular; a família vê e é avisada."""
import uuid

import pytest
from sqlmodel import Session, select

from app.core import clock
from app.models import Alert, Device, Elder, ElderMember, Schedule
from app.services import alerts, occurrences
from app.worker import run_once

from .helpers import FakeSender, World, at, dev, fam
from .test_schedule_versions import (
    _assert_one_schedule_per_date,
    _occurrences,
    _schedules,
    _status_by_schedule,
    _worker,
)

ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]


def _detail(client, w: World) -> dict:
    r = client.get(f"/v1/family/elders/{w.elder_id}", headers=fam(w.ana))
    assert r.status_code == 200, r.text
    return r.json()


def _alerts(engine, alert_type: str) -> list[Alert]:
    with Session(engine) as s:
        return list(s.exec(select(Alert).where(Alert.type == alert_type)).all())


def _pushes(engine, alert_type: str) -> list[dict]:
    sender = FakeSender()
    with Session(engine) as s:
        run_once(s, sender)
    return [m for m in sender.sent if m["data"]["type"] == alert_type]


def _device_schedule(client, w: World) -> dict:
    r = client.get("/v1/device/schedule", headers=dev(w.token))
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- a primeira hora (vale hoje se ainda não passou)


def test_first_time_before_the_hour_starts_today_and_tells_the_family(client, engine):
    """08:00, idoso sem agenda, celular pronto, ele escolhe 9h: vale hoje, o worker materializa hoje."""
    w = World(client, None, name="Maria")
    w.pair()
    assert w.set_pronoun("she").status_code == 200  # a primeira pergunta do questionário
    r = w.set_wake_time("09:00")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["valid_from"] == "2026-12-04" and body["changed"] is True
    assert body["local_time"] == "09:00" and body["days_of_week"] == ALL_DAYS

    (schedule,) = _schedules(engine, w)
    with Session(engine) as s:
        device = s.exec(select(Device)).one()
    assert schedule.created_by_device == device.id  # quem criou foi o celular...
    assert schedule.created_by is None  # ...e não um familiar
    assert str(schedule.id) == body["id"]

    assert w.today()["status"] == "scheduled"
    (push,) = _pushes(engine, "wake_time_set")  # o worker materializa e também envia o aviso
    (occ,) = _occurrences(engine, "2026-12-04")
    assert occ.due_at == at(12, 0) and occ.status == "pending"  # hoje às 09:00 em São Paulo
    detail = _detail(client, w)
    assert detail["checkin_time"] == "09:00" and detail["scheduled_change"] is None

    assert push["title"] == "Hoje a Maria vai acordar às 9h"
    assert push["body"] == "É o primeiro bom dia com o Tobem."
    assert push["urgent"] is False
    assert alerts.build_expo_message(push["token"], push["title"], push["body"], push["data"], push["urgent"])[
        "channelId"
    ] == "avisos"


def test_first_time_after_the_hour_starts_tomorrow(client, engine):
    """08:00, ele escolhe 7h30: já passou, então só amanhã. Sem pronome, o aviso traz só o nome."""
    w = World(client, None)
    w.pair()
    body = w.set_wake_time("07:30").json()
    assert body["valid_from"] == "2026-12-05" and body["changed"] is True

    assert w.today()["status"] == "not_scheduled"  # nada a cobrar hoje
    (push,) = _pushes(engine, "wake_time_set")  # o worker materializa e também envia o aviso
    assert _occurrences(engine, "2026-12-04") == []
    (tomorrow,) = _occurrences(engine, "2026-12-05")
    assert tomorrow.due_at == at(10, 30, day=5)  # 07:30 em São Paulo
    data = _device_schedule(client, w)  # o celular recebe a de amanhã
    assert [(s["local_time"], s["valid_from"]) for s in data["schedules"]] == [("07:30", "2026-12-05")]
    detail = _detail(client, w)
    assert detail["checkin_time"] == "07:30" and detail["scheduled_change"] is None  # 1ª hora não é "troca"

    assert push["title"] == "Amanhã Maria vai acordar às 7h30"
    assert push["body"] == "É o primeiro bom dia com o Tobem."


def test_first_time_on_days_that_exclude_today_starts_tomorrow(client, engine):
    """O horário ainda não passou, mas hoje (sexta) não está nos dias escolhidos: o aviso diz 'Amanhã'."""
    w = World(client, None)
    w.pair()
    body = w.set_wake_time("09:00", days_of_week=[0, 1, 2, 3, 4]).json()  # sexta é 5
    assert body["valid_from"] == "2026-12-05"
    (push,) = _pushes(engine, "wake_time_set")
    assert push["title"] == "Amanhã Maria vai acordar às 9h"


# ---------------------------------------------------------------- trocas (D20)


def test_change_from_the_phone_starts_tomorrow_and_tells_the_family(client, engine):
    w = World(client, "09:00", name="João")
    w.pair()
    w.set_pronoun("he")
    _worker(engine)
    body = w.set_wake_time("10:30").json()
    assert body["valid_from"] == "2026-12-05" and body["changed"] is True  # D20: a partir de amanhã

    detail = _detail(client, w)
    assert detail["checkin_time"] == "09:00"  # o de hoje não muda
    assert detail["scheduled_change"] == {"checkin_time": "10:30", "days_of_week": ALL_DAYS, "valid_from": "2026-12-05"}
    old, new = sorted(_schedules(engine, w), key=lambda x: x.local_time)
    assert old.created_by == w.ana and old.created_by_device is None  # a primeira, criada pelo World
    assert new.created_by is None and new.created_by_device is not None  # a troca, pelo celular

    (push,) = _pushes(engine, "wake_time_set")
    assert push["title"] == "A partir de amanhã, o João vai acordar às 10h30"
    assert push["body"] == "O bom dia de hoje não muda."


def test_correcting_the_first_time_before_any_good_morning_starts_today_if_not_passed(client, engine):
    """D24: 08:00, ele escolhe 7h30 (já passou: vale amanhã) e corrige para 9h: nenhum bom dia começou, então
    a 9h segue a regra da primeira vez e vale hoje; o aviso é o de primeira hora, não o de troca."""
    w = World(client, None, name="Maria")
    w.pair()
    assert w.set_pronoun("she").status_code == 200
    first = w.set_wake_time("07:30").json()
    assert first["valid_from"] == "2026-12-05"
    (first_push,) = _pushes(engine, "wake_time_set")  # o worker cria a ocorrência de amanhã e envia o 1º aviso
    assert (first_push["title"], first_push["body"]) == (
        "Amanhã a Maria vai acordar às 7h30",
        "É o primeiro bom dia com o Tobem.",
    )
    (tomorrow_first,) = _occurrences(engine, "2026-12-05")
    assert tomorrow_first.due_at == at(10, 30, day=5) and tomorrow_first.status == "pending"

    r = w.set_wake_time("09:00")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["valid_from"] == "2026-12-04" and body["changed"] is True

    (second_push,) = _pushes(engine, "wake_time_set")  # só o aviso novo: o 1º já foi enviado
    assert (second_push["title"], second_push["body"]) == (
        "Hoje a Maria vai acordar às 9h",
        "É o primeiro bom dia com o Tobem.",
    )
    assert sorted(a.payload["variant"] for a in _alerts(engine, "wake_time_set")) == ["first_today", "first_tomorrow"]

    (today,) = _occurrences(engine, "2026-12-04")  # hoje há uma única ocorrência, às 09:00
    assert today.due_at == at(12, 0) and today.status == "pending" and str(today.schedule_id) == body["id"]
    tomorrow = _status_by_schedule(engine, "2026-12-05")
    assert tomorrow == {first["id"]: "cancelled", body["id"]: "pending"}

    first_schedule = next(x for x in _schedules(engine, w) if str(x.id) == first["id"])
    assert first_schedule.valid_until < first_schedule.valid_from  # D16: a 1ª versão nunca valeu
    _assert_one_schedule_per_date(engine, w)
    detail = _detail(client, w)
    assert detail["checkin_time"] == "09:00" and detail["scheduled_change"] is None
    assert [(x["local_time"], x["valid_from"]) for x in _device_schedule(client, w)["schedules"]] == [
        ("09:00", "2026-12-04")
    ]


def test_correcting_the_first_time_to_an_hour_that_has_passed_starts_tomorrow_as_a_first_time(client, engine):
    """D24: 08:00, "07:30" e depois "07:45": as duas já passaram. A 2ª vale amanhã e o aviso é o de primeira
    hora ("Amanhã… É o primeiro bom dia"), não o de troca ("O bom dia de hoje não muda.")."""
    w = World(client, None)
    w.pair()
    first = w.set_wake_time("07:30").json()
    second = w.set_wake_time("07:45").json()
    assert second["valid_from"] == "2026-12-05" and second["changed"] is True and second["id"] != first["id"]

    pushes = _pushes(engine, "wake_time_set")
    assert sorted((p["title"], p["body"]) for p in pushes) == [
        ("Amanhã Maria vai acordar às 7h30", "É o primeiro bom dia com o Tobem."),
        ("Amanhã Maria vai acordar às 7h45", "É o primeiro bom dia com o Tobem."),
    ]
    assert [a.payload["variant"] for a in _alerts(engine, "wake_time_set")] == ["first_tomorrow", "first_tomorrow"]
    assert _occurrences(engine, "2026-12-04") == []
    assert [(x["local_time"], x["valid_from"]) for x in _device_schedule(client, w)["schedules"]] == [
        ("07:45", "2026-12-05")
    ]
    _assert_one_schedule_per_date(engine, w)


def test_once_there_is_a_good_morning_today_a_correction_follows_d20(client, engine):
    """Guarda de regressão: com um bom dia valendo hoje ("09:00"), "09:30" é troca (D20): vale amanhã."""
    w = World(client, None)
    w.pair()
    assert w.set_wake_time("09:00").json()["valid_from"] == "2026-12-04"
    body = w.set_wake_time("09:30").json()
    assert body["valid_from"] == "2026-12-05" and body["changed"] is True

    pushes = _pushes(engine, "wake_time_set")
    assert sorted((p["title"], p["body"]) for p in pushes) == [
        ("A partir de amanhã, Maria vai acordar às 9h30", "O bom dia de hoje não muda."),
        ("Hoje Maria vai acordar às 9h", "É o primeiro bom dia com o Tobem."),
    ]
    detail = _detail(client, w)
    assert detail["checkin_time"] == "09:00"
    assert detail["scheduled_change"] == {"checkin_time": "09:30", "days_of_week": ALL_DAYS, "valid_from": "2026-12-05"}
    _assert_one_schedule_per_date(engine, w)


def test_change_of_days_only_is_a_change(client, engine):
    w = World(client, "09:00")
    w.pair()
    body = w.set_wake_time("09:00", days_of_week=[1, 2, 3, 4]).json()
    assert body["changed"] is True and body["days_of_week"] == [1, 2, 3, 4]
    assert _detail(client, w)["scheduled_change"]["days_of_week"] == [1, 2, 3, 4]
    assert len(_alerts(engine, "wake_time_set")) == 1


# ---------------------------------------------------------------- idempotência (regra 3 do CLAUDE.md)


def test_same_time_again_changes_nothing_and_does_not_tell_the_family_again(client, engine):
    w = World(client, None)
    w.pair()
    first = w.set_wake_time("09:00").json()
    assert first["changed"] is True
    again = w.set_wake_time("09:00")
    assert again.status_code == 200
    assert again.json() == {**first, "changed": False}  # a mesma versão, sem nenhuma nova
    assert len(_schedules(engine, w)) == 1
    assert len(_alerts(engine, "wake_time_set")) == 1


def test_same_time_as_the_one_already_set_by_the_family_side_world_is_not_a_change(client, engine):
    """O idoso confirma a hora que a agenda já tem: nada muda e ninguém é avisado."""
    w = World(client, "09:00")
    w.pair()
    r = w.set_wake_time("09:00")
    assert r.json()["changed"] is False and r.json()["id"] == w.schedule_id
    assert len(_schedules(engine, w)) == 1
    assert _alerts(engine, "wake_time_set") == []


def test_the_same_change_repeated_makes_one_version_and_one_alert(client, engine):
    w = World(client, "09:00")
    w.pair()
    first = w.set_wake_time("10:30").json()
    second = w.set_wake_time("10:30").json()
    assert first["changed"] is True and second["changed"] is False and second["id"] == first["id"]
    assert sorted(x.local_time.strftime("%H:%M") for x in _schedules(engine, w)) == ["09:00", "10:30"]
    assert len(_alerts(engine, "wake_time_set")) == 1
    _assert_one_schedule_per_date(engine, w)


def test_seconds_are_dropped_so_the_same_time_with_seconds_is_still_the_same(client, engine):
    w = World(client, None)
    w.pair()
    assert w.set_wake_time("07:30:45").json()["local_time"] == "07:30"
    assert w.set_wake_time("07:30").json()["changed"] is False


def test_family_members_who_receive_alerts_all_get_the_notice(client, engine):
    w = World(client, None)
    joao, rita = uuid.uuid4(), uuid.uuid4()
    for user, name in ((joao, "João"), (rita, "Rita")):
        client.post("/v1/family/profile", json={"display_name": name}, headers=fam(user))
    with Session(engine) as s:
        s.add(ElderMember(elder_id=uuid.UUID(w.elder_id), user_id=joao, role="member"))
        s.add(ElderMember(elder_id=uuid.UUID(w.elder_id), user_id=rita, role="member", receives_alerts=False))
        s.commit()
    w.pair()
    w.set_wake_time("09:00")
    assert sorted(str(a.recipient_user_id) for a in _alerts(engine, "wake_time_set")) == sorted([str(w.ana), str(joao)])


# ---------------------------------------------------------------- ida e volta (D16)


def test_going_back_to_the_original_time_the_same_day_is_not_a_scheduled_change(client, engine):
    """9h -> 10h -> 9h no mesmo dia: o painel não mostra uma 'troca' para o mesmo horário."""
    w = World(client, "09:00")
    w.pair()
    assert w.set_wake_time("10:00").json()["changed"] is True
    assert _detail(client, w)["scheduled_change"]["checkin_time"] == "10:00"
    back = w.set_wake_time("09:00").json()
    assert back["changed"] is True and back["valid_from"] == "2026-12-05"

    detail = _detail(client, w)
    assert detail["checkin_time"] == "09:00" and detail["scheduled_change"] is None
    (listed,) = client.get("/v1/family/elders", headers=fam(w.ana)).json()
    assert listed["scheduled_change"] is None
    _assert_one_schedule_per_date(engine, w)  # D16: no máximo uma agenda por data
    assert sorted(x.local_time.strftime("%H:%M") for x in _schedules(engine, w)) == ["09:00", "09:00", "10:00"]
    # `GET /device/schedule` não muda: continua trazendo a de hoje e a que começa amanhã
    assert [s["local_time"] for s in _device_schedule(client, w)["schedules"]] == ["09:00", "09:00"]


def test_scheduled_change_with_the_same_time_but_other_days_is_still_shown(client):
    w = World(client, "09:00")
    w.pair()
    w.set_wake_time("09:00", days_of_week=[1, 2, 3, 4])
    assert _detail(client, w)["scheduled_change"]["days_of_week"] == [1, 2, 3, 4]


# ---------------------------------------------------------------- erros e autenticação


def test_choosing_the_time_requires_consent(client, engine):
    w = World(client, None)
    w.pair(accept_terms=False)
    r = w.set_wake_time("09:00")
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_required"
    assert _schedules(engine, w) == []


def test_choosing_the_time_requires_a_device_token(client):
    r = client.put("/v1/device/checkin-schedule", json={"local_time": "09:00"})
    assert r.status_code == 401


@pytest.mark.parametrize(
    "body",
    [
        {"local_time": "09:00", "days_of_week": [7]},
        {"local_time": "09:00", "days_of_week": [-1, 2]},
        {"local_time": "09:00", "days_of_week": []},
        {"local_time": "25:00"},
        {"local_time": "cedo"},
        {},
    ],
)
def test_invalid_schedule_is_422_and_changes_nothing(client, engine, body):
    w = World(client, None)
    w.pair()
    r = client.put("/v1/device/checkin-schedule", json=body, headers=dev(w.token))
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    assert _schedules(engine, w) == [] and _alerts(engine, "wake_time_set") == []


def test_the_family_can_no_longer_change_the_time(client, engine):
    w = World(client, "09:00")
    r = client.put(f"/v1/family/elders/{w.elder_id}/checkin-schedule", json={"local_time": "10:00"}, headers=fam(w.ana))
    assert r.status_code in (404, 405)
    assert len(_schedules(engine, w)) == 1


# ---------------------------------------------------------------- antes de o idoso escolher a hora


def test_creating_an_elder_does_not_create_a_schedule(client, engine):
    ana = uuid.uuid4()
    client.post("/v1/family/profile", json={"display_name": "Ana"}, headers=fam(ana))
    r = client.post(
        "/v1/family/elders",
        json={"display_name": "Maria", "checkin_time": "09:00"},  # um app antigo ainda manda: é ignorado
        headers=fam(ana),
    )
    assert r.status_code == 201, r.text
    assert set(r.json()) == {"id", "display_name", "device"}  # sem `checkin_schedule_id`
    with Session(engine) as s:
        assert s.exec(select(Schedule)).all() == []


def test_panel_before_the_elder_chooses_the_time(client, engine):
    w = World(client, None)
    for elder in (_detail(client, w), client.get("/v1/family/elders", headers=fam(w.ana)).json()[0]):
        assert elder["checkin_time"] is None
        assert elder["days_of_week"] == []
        assert elder["scheduled_change"] is None
        assert elder["today"]["status"] == "awaiting_device"  # sem celular pronto
    w.pair(accept_terms=False)
    assert w.today()["status"] == "awaiting_device"
    w.consent()
    for elder in (_detail(client, w), client.get("/v1/family/elders", headers=fam(w.ana)).json()[0]):
        assert elder["today"]["status"] == "not_scheduled"  # celular pronto, mas nenhuma hora escolhida
        assert elder["checkin_time"] is None and elder["days_of_week"] == [] and elder["scheduled_change"] is None
    assert _worker(engine)["materialized"] == 0  # e nada é cobrado


def test_device_schedule_is_empty_before_the_elder_chooses_the_time(client):
    """É por aqui que o app sabe que precisa perguntar a hora."""
    w = World(client, None)
    w.pair()
    data = _device_schedule(client, w)
    assert data["schedules"] == []
    w.set_wake_time("09:00")
    assert len(_device_schedule(client, w)["schedules"]) == 1


# ---------------------------------------------------------------- device_ready (D19) com e sem agenda


def test_device_ready_without_a_schedule_asks_for_the_time(client, engine):
    w = World(client, None)
    w.pair()
    (push,) = _pushes(engine, "device_ready")
    assert push["title"] == "O celular de Maria está pronto ✅"
    assert push["body"] == "Falta escolher a hora em que Maria acorda."


def test_device_ready_with_a_schedule_says_the_good_morning_starts_next_time(client, engine):
    """Celular trocado: o idoso já tem agenda."""
    w = World(client, "09:00")
    w.pair()
    (push,) = _pushes(engine, "device_ready")
    assert push["body"] == "O bom dia começa no próximo horário."


def test_device_ready_variant_is_decided_at_the_first_consent_and_kept(client, engine):
    w = World(client, None)
    w.pair()
    w.set_wake_time("09:00")
    w.consent()  # reenvio: não avisa de novo e não muda o que já foi dito
    (ready,) = _alerts(engine, "device_ready")
    assert ready.payload["variant"] == "no_schedule"
    assert alerts.render_push(ready)[1] == "Falta escolher a hora em que Maria acorda."


def test_new_phone_of_an_elder_who_already_chose_gets_the_has_schedule_text(client, engine):
    w = World(client, None)
    w.pair()
    w.set_wake_time("09:00")
    w.pair()  # outro celular: o idoso já tem agenda
    variants = sorted(a.payload["variant"] for a in _alerts(engine, "device_ready"))
    assert variants == ["has_schedule", "no_schedule"]


# ---------------------------------------------------------------- serviço


def test_replace_checkin_schedule_needs_exactly_one_author(client, engine):
    w = World(client, None)
    w.pair()
    with Session(engine) as s:
        elder = s.get(Elder, uuid.UUID(w.elder_id))
        device = s.exec(select(Device)).one()
        kwargs = {"local_time": clock.utcnow().time(), "days_of_week": ALL_DAYS, "now": clock.utcnow()}
        with pytest.raises(ValueError):
            occurrences.replace_checkin_schedule(s, elder, **kwargs)
        with pytest.raises(ValueError):
            occurrences.replace_checkin_schedule(s, elder, user_id=w.ana, device_id=device.id, **kwargs)
