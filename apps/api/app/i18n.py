"""Textos das notificações push (pt-BR). Todo texto que o usuário lê fica aqui."""

PUSH = {
    "not_ok": ("{name} disse que não está bem", "Ligue agora para saber como ela(e) está."),
    "no_answer": (
        "{name} não respondeu o bom dia",
        "Último sinal do celular: {last_seen}. Bateria: {battery}.",
    ),
    "late_answer": ("{name} respondeu 👍", "Recebido às {received}. O bom dia chegou com atraso."),
    "permission_lost": (
        "O celular de {name} perdeu uma permissão",
        "Abra o Tobem para ver o que precisa ser ajustado.",
    ),
    "device_silent": (
        "O celular de {name} está sem sinal",
        "Faz mais de {hours} horas que o celular não dá sinal.",
    ),
    "acknowledged": ("{who} está cuidando disso", "Sobre o bom dia de {name}."),
    "ok": ("{name} deu bom dia 👍", "Às {received}."),
    "device_ready": ("O celular de {name} está pronto ✅", "O bom dia começa no próximo horário."),
}
