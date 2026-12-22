"""Textos das notificações push (pt-BR). Todo texto que o usuário lê fica aqui."""
from datetime import time as dtime

DEFAULT = "default"

# Tipo -> variante -> (título, corpo). Tipos sem variante usam só `DEFAULT`. Campos disponíveis nos
# textos (montados em `alerts.render_push`): name, ref ("a Maria", "o João" ou "Maria", D23), subject
# ("ela", "ele" ou o nome), time (hora falada), last_seen, battery, hours, who, received.
PUSH: dict[str, dict[str, tuple[str, str]]] = {
    "not_ok": {DEFAULT: ("{name} disse que não está bem", "Ligue agora para saber como {subject} está.")},
    "no_answer": {
        DEFAULT: (
            "{name} não respondeu o bom dia",
            "Último sinal do celular: {last_seen}. Bateria: {battery}.",
        )
    },
    "late_answer": {DEFAULT: ("{name} respondeu 👍", "Recebido às {received}. O bom dia chegou com atraso.")},
    "permission_lost": {
        DEFAULT: (
            "O celular de {name} perdeu uma permissão",
            "Abra o Tobem para ver o que precisa ser ajustado.",
        )
    },
    "device_silent": {
        DEFAULT: (
            "O celular de {name} está sem sinal",
            "Faz mais de {hours} horas que o celular não dá sinal.",
        )
    },
    "acknowledged": {DEFAULT: ("{who} está cuidando disso", "Sobre o bom dia de {name}.")},
    "ok": {DEFAULT: ("{name} deu bom dia 👍", "Às {received}.")},
    # O primeiro é o texto dos alertas antigos, sem variante no payload.
    "device_ready": {
        "has_schedule": ("O celular de {name} está pronto ✅", "O bom dia começa no próximo horário."),
        "no_schedule": ("O celular de {name} está pronto ✅", "Falta escolher a hora em que {ref} acorda."),
    },
    "elder_left": {
        "declined": (
            "{name} preferiu não usar o Tobem",
            "O bom dia não vai começar. Se um dia mudar de ideia, é só gerar um código novo.",
        ),
        "stopped": (
            "{name} parou de usar o Tobem",
            "O bom dia não toca mais, e o Tobem deixa de avisar a família. Para voltar, é só gerar um código novo.",
        ),
    },
    "wake_time_set": {
        "first_today": ("Hoje {ref} vai acordar às {time}", "É o primeiro bom dia com o Tobem."),
        "first_tomorrow": ("Amanhã {ref} vai acordar às {time}", "É o primeiro bom dia com o Tobem."),
        "change": ("A partir de amanhã, {ref} vai acordar às {time}", "O bom dia de hoje não muda."),
    },
}

_ARTICLES = {"she": "a", "he": "o"}
_SUBJECTS = {"she": "ela", "he": "ele"}


def name_ref(name: str, pronoun: str | None, *, capitalize: bool = False) -> str:
    """Como a família se refere ao idoso (D23): "a Maria" (she), "o João" (he) ou só "Maria" (nulo).

    O artigo depende do gênero e o app nunca o deduz pelo nome: só vale o que o idoso escolheu.
    `capitalize` é para quando a referência abre a frase ("A Maria ...").
    """
    article = _ARTICLES.get(pronoun or "")
    ref = f"{article} {name}" if article else name
    return ref[0].upper() + ref[1:] if capitalize else ref


def subject_ref(name: str, pronoun: str | None) -> str:
    """"ela" (she), "ele" (he) ou o nome (nulo): para frases em que o idoso é o sujeito ("como ela está")."""
    return _SUBJECTS.get(pronoun or "", name)


def spoken_time(value: dtime) -> str:
    """A hora como se fala: "7h", "7h30", "0h05", "12h" (sem zero à esquerda; minutos só se não forem zero)."""
    return f"{value.hour}h" if value.minute == 0 else f"{value.hour}h{value.minute:02d}"
