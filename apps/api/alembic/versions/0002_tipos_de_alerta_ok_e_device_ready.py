"""tipos de alerta ok e device_ready

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-07 22:30:00.000000

D18: toda resposta do idoso notifica a família (alerta `ok`). D19: avisa a família quando o celular
fica pronto (alerta `device_ready`). Só muda a restrição `alerts_type`; o autogenerate do Alembic
não compara CHECK, então esta migração é escrita à mão.
"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_TYPES = ("not_ok", "no_answer", "late_answer", "permission_lost", "device_silent", "acknowledged")
NEW_TYPES = OLD_TYPES + ("ok", "device_ready")


def _check(types: tuple[str, ...]) -> str:
    return "type in (" + ",".join(f"'{t}'" for t in types) + ")"


def upgrade() -> None:
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_constraint('alerts_type', type_='check')
        batch_op.create_check_constraint('alerts_type', _check(NEW_TYPES))


def downgrade() -> None:
    # A restrição antiga não aceita os tipos novos: remove esses alertas antes de restaurá-la.
    op.execute("DELETE FROM alerts WHERE type IN ('ok', 'device_ready')")
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_constraint('alerts_type', type_='check')
        batch_op.create_check_constraint('alerts_type', _check(OLD_TYPES))
