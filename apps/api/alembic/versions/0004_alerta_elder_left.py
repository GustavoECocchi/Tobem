"""alerta elder_left: o idoso disse não ao termo ou parou de usar

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-21 12:00:00.000000

D38. Só muda a restrição `alerts_type`; o autogenerate do Alembic não compara CHECK, então esta
migração é escrita à mão.
"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_TYPES = (
    "not_ok", "no_answer", "late_answer", "permission_lost", "device_silent", "acknowledged", "ok", "device_ready",
    "wake_time_set",
)
NEW_TYPES = OLD_TYPES + ("elder_left",)


def _check(types: tuple[str, ...]) -> str:
    return "type in (" + ",".join(f"'{t}'" for t in types) + ")"


def upgrade() -> None:
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_constraint('alerts_type', type_='check')
        batch_op.create_check_constraint('alerts_type', _check(NEW_TYPES))


def downgrade() -> None:
    # A restrição antiga não aceita o tipo novo: remove esses alertas antes de restaurá-la.
    op.execute("DELETE FROM alerts WHERE type = 'elder_left'")
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_constraint('alerts_type', type_='check')
        batch_op.create_check_constraint('alerts_type', _check(OLD_TYPES))
