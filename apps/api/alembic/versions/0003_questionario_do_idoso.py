"""questionário do idoso: agenda criada pelo celular, pronome e alerta wake_time_set

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-08 12:00:00.000000

D21: quem escolhe e muda a hora do bom dia é o idoso, pelo celular: `schedules.created_by` passa a
aceitar nulo e ganha o par `created_by_device` (mesmo padrão de `pauses`), com um CHECK que exige
exatamente um dos dois. D23: `elders.pronoun` ('she', 'he' ou nulo = só o nome). Alerta novo
`wake_time_set`. O autogenerate do Alembic não compara CHECK, então esta migração é escrita à mão.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_TYPES = (
    "not_ok", "no_answer", "late_answer", "permission_lost", "device_silent", "acknowledged", "ok", "device_ready",
)
NEW_TYPES = OLD_TYPES + ("wake_time_set",)

CREATED_BY_ONE = (
    "(created_by IS NOT NULL AND created_by_device IS NULL)"
    " OR (created_by IS NULL AND created_by_device IS NOT NULL)"
)
PRONOUN = "pronoun IN ('she', 'he')"
DEVICE_FK = 'schedules_created_by_device_fkey'


def _check(types: tuple[str, ...]) -> str:
    return "type in (" + ",".join(f"'{t}'" for t in types) + ")"


def upgrade() -> None:
    with op.batch_alter_table('schedules', schema=None) as batch_op:
        batch_op.add_column(sa.Column('created_by_device', sa.Uuid(), nullable=True))
        batch_op.alter_column('created_by', existing_type=sa.Uuid(), nullable=True)
        batch_op.create_foreign_key(DEVICE_FK, 'devices', ['created_by_device'], ['id'])
        batch_op.create_check_constraint('schedules_created_by_one', CREATED_BY_ONE)
    with op.batch_alter_table('elders', schema=None) as batch_op:
        batch_op.add_column(sa.Column('pronoun', sa.String(), nullable=True))
        batch_op.create_check_constraint('elders_pronoun', PRONOUN)
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_constraint('alerts_type', type_='check')
        batch_op.create_check_constraint('alerts_type', _check(NEW_TYPES))


def downgrade() -> None:
    # D12: não se apaga histórico de agenda. Uma agenda criada pelo celular não cabe no esquema antigo
    # (`created_by` obrigatório): parar com um erro claro é melhor que apagar ou inventar um autor.
    bind = op.get_bind()
    by_device = bind.execute(sa.text("SELECT COUNT(*) FROM schedules WHERE created_by IS NULL")).scalar()
    if by_device:
        raise RuntimeError(
            f"Não dá para voltar da 0003: {by_device} agenda(s) foram criadas pelo celular do idoso "
            "(schedules.created_by é nulo) e o histórico de agendas não pode ser apagado (D12). "
            "Resolva isso à mão antes de repetir o downgrade."
        )
    # A restrição antiga de `alerts_type` não aceita o tipo novo: remove esses alertas antes de restaurá-la.
    op.execute("DELETE FROM alerts WHERE type = 'wake_time_set'")
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_constraint('alerts_type', type_='check')
        batch_op.create_check_constraint('alerts_type', _check(OLD_TYPES))
    with op.batch_alter_table('elders', schema=None) as batch_op:
        batch_op.drop_constraint('elders_pronoun', type_='check')
        batch_op.drop_column('pronoun')
    with op.batch_alter_table('schedules', schema=None) as batch_op:
        batch_op.drop_constraint('schedules_created_by_one', type_='check')
        batch_op.drop_constraint(DEVICE_FK, type_='foreignkey')
        batch_op.drop_column('created_by_device')
        batch_op.alter_column('created_by', existing_type=sa.Uuid(), nullable=False)
