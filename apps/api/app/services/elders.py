"""Dados do idoso: o que ele escolhe e quem é a família dele."""
import uuid

from sqlalchemy import case
from sqlmodel import Session, select

from app.models import Elder, ElderMember, Profile


def family_contacts(session: Session, elder_id: uuid.UUID) -> list[dict]:
    """D37 e D43: todos os membros, também os que não recebem alertas, porque todos veem o painel.
    Admin primeiro; depois por entrada na família e, no empate, pelo nome."""
    rows = session.exec(
        select(Profile.display_name, Profile.phone, ElderMember.receives_alerts)
        .join(ElderMember, ElderMember.user_id == Profile.id)
        .where(ElderMember.elder_id == elder_id)
        .order_by(
            case((ElderMember.role == "admin", 0), else_=1),
            ElderMember.created_at,
            Profile.display_name,
        )
    ).all()
    return [
        {"name": name, "phone": (phone or "").strip() or None, "receives_alerts": receives}
        for name, phone, receives in rows
    ]


def family_names(session: Session, elder_id: uuid.UUID) -> list[str]:
    return [contact["name"] for contact in family_contacts(session, elder_id)]


def set_pronoun(session: Session, elder: Elder, pronoun: str | None) -> None:
    """D23: `she` (a Maria), `he` (o João) ou nulo (só o nome). Só vale para os avisos criados depois:
    cada alerta guarda o pronome do momento em que nasceu. Repetir é inofensivo."""
    if elder.pronoun != pronoun:
        elder.pronoun = pronoun
        session.add(elder)
        session.flush()
