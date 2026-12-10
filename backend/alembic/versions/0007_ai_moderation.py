"""Пометка непроверенных форм и действия модерации."""
from alembic import op
import sqlalchemy as sa
revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("forms", sa.Column("is_ai_unchecked", sa.Boolean(), nullable=False, server_default=sa.false()))
    table = sa.table("admin_action_types", sa.column("code", sa.String), sa.column("name", sa.String))
    op.bulk_insert(table, [{"code": "ai_check_form", "name": "Проверка формы ИИ"},
                           {"code": "approve_form_ai", "name": "Ручное одобрение формы"}])


def downgrade():
    # Записи удаляем вместе с видами действий, которых в прежней версии не было.
    op.execute("DELETE FROM admin_actions WHERE action_type_id IN (SELECT id FROM admin_action_types WHERE code IN ('ai_check_form', 'approve_form_ai'))")
    op.execute("DELETE FROM admin_action_types WHERE code IN ('ai_check_form', 'approve_form_ai')")
    op.drop_column("forms", "is_ai_unchecked")
