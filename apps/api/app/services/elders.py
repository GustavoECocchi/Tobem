"""Dados do idoso: o que ele escolhe e quem é a família dele."""
import uuid

from sqlalchemy import case
from sqlmodel import Session, select

from app.models import Elder, ElderMember, Profile


def family_names(session: Session, elder_id: uuid.UUID) -> list[str]:
    """D37: todos os membros, também os que não recebem alertas, porque todos veem o painel.
    Admin primeiro; depois por entrada na família e, no empate, pelo nome."""
    return list(
        session.exec(
            select(Profile.display_name)
            .join(ElderMember, ElderMember.user_id == Profile.id)
            .where(ElderMember.elder_id == elder_id)
            .order_by(
                case((ElderMember.role == "admin", 0), else_=1),
                ElderMember.created_at,
                Profile.display_name,
            )
        ).all()
    )


def set_pronoun(session: Session, elder: Elder, pronoun: str | None) -> None:
    """D23: `she` (a Maria), `he` (o João) ou nulo (só o nome). Só vale para os avisos criados depois:
    cada alerta guarda o pronome do momento em que nasceu. Repetir é inofensivo."""
    if elder.pronoun != pronoun:
        elder.pronoun = pronoun
        session.add(elder)
        session.flush()
