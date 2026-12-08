"""Textos dos avisos (D21, D23): hora falada, referência ao idoso com o pronome escolhido e as variantes."""
import uuid
from datetime import time as dtime

import pytest

from app.i18n import name_ref, spoken_time
from app.models import Alert
from app.services import alerts


def _alert(alert_type: str, pronoun: str | None, name: str = "Maria", **payload) -> Alert:
    return Alert(
        elder_id=uuid.uuid4(),
        type=alert_type,
        recipient_user_id=uuid.uuid4(),
        payload={"elder_name": name, "pronoun": pronoun, **payload},
    )


@pytest.mark.parametrize(
    "value, spoken",
    [
        (dtime(7, 0), "7h"),
        (dtime(7, 30), "7h30"),
        (dtime(0, 5), "0h05"),
        (dtime(12, 0), "12h"),
        (dtime(9, 2), "9h02"),
        (dtime(23, 59), "23h59"),
    ],
)
def test_spoken_time_drops_the_leading_zero_and_the_zero_minutes(value, spoken):
    assert spoken_time(value) == spoken


@pytest.mark.parametrize(
    "name, pronoun, ref",
    [("Maria", "she", "a Maria"), ("João", "he", "o João"), ("Maria", None, "Maria"), ("Dona Zeca", None, "Dona Zeca")],
)
def test_name_ref_uses_the_article_only_when_the_elder_chose_a_pronoun(name, pronoun, ref):
    assert name_ref(name, pronoun) == ref


def test_name_ref_capitalizes_when_it_opens_the_sentence():
    assert name_ref("Maria", "she", capitalize=True) == "A Maria"
    assert name_ref("João", "he", capitalize=True) == "O João"
    assert name_ref("Maria", None, capitalize=True) == "Maria"


def test_the_app_never_guesses_the_pronoun_from_the_name():
    """O nome termina em 'a', mas sem escolha do idoso (nulo) não há artigo; um 'he' escolhido vale mesmo assim."""
    assert name_ref("Maria", None) == "Maria"
    assert name_ref("Luca", "he") == "o Luca"


@pytest.mark.parametrize(
    "variant, name, pronoun, title, body",
    [
        ("first_today", "Maria", "she", "Hoje a Maria vai acordar às 7h30", "É o primeiro bom dia com o Tobem."),
        ("first_today", "João", "he", "Hoje o João vai acordar às 7h30", "É o primeiro bom dia com o Tobem."),
        ("first_today", "Maria", None, "Hoje Maria vai acordar às 7h30", "É o primeiro bom dia com o Tobem."),
        ("first_tomorrow", "Maria", "she", "Amanhã a Maria vai acordar às 7h30", "É o primeiro bom dia com o Tobem."),
        ("first_tomorrow", "Maria", None, "Amanhã Maria vai acordar às 7h30", "É o primeiro bom dia com o Tobem."),
        ("change", "Maria", "she", "A partir de amanhã, a Maria vai acordar às 7h30", "O bom dia de hoje não muda."),
        ("change", "João", "he", "A partir de amanhã, o João vai acordar às 7h30", "O bom dia de hoje não muda."),
        ("change", "Maria", None, "A partir de amanhã, Maria vai acordar às 7h30", "O bom dia de hoje não muda."),
    ],
)
def test_wake_time_set_text_by_variant_and_pronoun(variant, name, pronoun, title, body):
    alert = _alert("wake_time_set", pronoun, name=name, wake_time="7h30", variant=variant)
    assert alerts.render_push(alert) == (title, body)


@pytest.mark.parametrize(
    "name, pronoun, body",
    [
        ("Maria", "she", "Ligue agora para saber como ela está."),
        ("João", "he", "Ligue agora para saber como ele está."),
        ("Maria", None, "Ligue agora para saber como Maria está."),
    ],
)
def test_not_ok_body_uses_the_chosen_pronoun_or_the_name(name, pronoun, body):
    title, text = alerts.render_push(_alert("not_ok", pronoun, name=name))
    assert title == f"{name} disse que não está bem"  # o título não muda
    assert text == body


def test_not_ok_created_before_this_change_still_renders():
    """Alerta antigo, sem `pronoun` no payload: só o nome."""
    alert = Alert(elder_id=uuid.uuid4(), type="not_ok", recipient_user_id=uuid.uuid4(), payload={"elder_name": "Maria"})
    assert alerts.render_push(alert)[1] == "Ligue agora para saber como Maria está."


@pytest.mark.parametrize(
    "variant, name, pronoun, body",
    [
        ("has_schedule", "Maria", "she", "O bom dia começa no próximo horário."),
        ("has_schedule", "Maria", None, "O bom dia começa no próximo horário."),
        ("no_schedule", "Maria", None, "Falta escolher a hora em que Maria acorda."),
        ("no_schedule", "Maria", "she", "Falta escolher a hora em que a Maria acorda."),
        ("no_schedule", "João", "he", "Falta escolher a hora em que o João acorda."),
    ],
)
def test_device_ready_body_depends_on_whether_the_elder_already_has_a_schedule(variant, name, pronoun, body):
    title, text = alerts.render_push(_alert("device_ready", pronoun, name=name, variant=variant))
    assert title == f"O celular de {name} está pronto ✅"
    assert text == body


def test_device_ready_created_before_this_change_keeps_the_old_body():
    alert = Alert(elder_id=uuid.uuid4(), type="device_ready", recipient_user_id=uuid.uuid4(), payload={"elder_name": "Maria"})
    assert alerts.render_push(alert)[1] == "O bom dia começa no próximo horário."


def test_existing_notices_keep_the_name_without_an_article_whatever_the_pronoun():
    ok = _alert("ok", "she", received_local="09:02")
    assert alerts.render_push(ok) == ("Maria deu bom dia 👍", "Às 09:02.")  # "Às 9:02." não muda de formato
    late = _alert("late_answer", "he", received_local="09:41")
    assert alerts.render_push(late)[0] == "Maria respondeu 👍"
    assert alerts.render_push(_alert("no_answer", "she"))[0] == "Maria não respondeu o bom dia"
