"""Relógio injetável. Em produção devolve a hora real; nos testes dá para congelar."""
from datetime import datetime, timezone

_frozen: datetime | None = None


def utcnow() -> datetime:
    return _frozen or datetime.now(timezone.utc)


def freeze(moment: datetime) -> None:
    global _frozen
    if moment.tzinfo is None:
        raise ValueError("freeze() exige datetime com fuso")
    _frozen = moment.astimezone(timezone.utc)


def unfreeze() -> None:
    global _frozen
    _frozen = None
