"""Dados do idoso que o próprio idoso escolhe."""
from sqlmodel import Session

from app.models import Elder


def set_pronoun(session: Session, elder: Elder, pronoun: str | None) -> None:
    """D23: `she` (a Maria), `he` (o João) ou nulo (só o nome). Só vale para os avisos criados depois:
    cada alerta guarda o pronome do momento em que nasceu. Repetir é inofensivo."""
    if elder.pronoun != pronoun:
        elder.pronoun = pronoun
        session.add(elder)
        session.flush()
