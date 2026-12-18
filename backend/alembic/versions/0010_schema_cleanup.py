"""Удаление совместного редактирования и упрощение схемы."""
from alembic import op
import sqlalchemy as sa

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None

OWNER_CHECK = (
    '(CASE WHEN block_id IS NOT NULL THEN 1 ELSE 0 END + '
    'CASE WHEN question_id IS NOT NULL THEN 1 ELSE 0 END + '
    'CASE WHEN early_finish_rule_id IS NOT NULL THEN 1 ELSE 0 END = 1)'
)
PREVIOUS_CHECK = (
    '(parent_group_id IS NULL AND ' + OWNER_CHECK + ') OR '
    '(parent_group_id IS NOT NULL AND block_id IS NULL AND question_id IS NULL '
    'AND early_finish_rule_id IS NULL)'
)


def upgrade():
    # Проверка выполняется до удаления данных; блокировка исключает вставку между проверкой и DDL.
    op.execute('LOCK TABLE condition_groups IN ACCESS EXCLUSIVE MODE')
    if op.get_bind().scalar(sa.text('SELECT EXISTS (SELECT 1 FROM condition_groups WHERE parent_group_id IS NOT NULL)')):
        raise RuntimeError('Миграция 0010 остановлена: найдены вложенные группы условий '
                           '(parent_group_id заполнен). Сначала разберите эти данные; изменения не применены.')

    op.drop_table('form_invites')
    op.drop_table('form_coauthors')
    op.drop_constraint('fk_forms_locked_by_user_id', 'forms', type_='foreignkey')
    op.drop_column('forms', 'locked_by_user_id')
    op.drop_column('forms', 'lock_expires_at')
    op.execute("DELETE FROM admin_actions WHERE action_type_id IN (SELECT id FROM admin_action_types WHERE code = 'release_form_lock')")
    op.execute("DELETE FROM admin_action_types WHERE code = 'release_form_lock'")
    # Поле не имеет отдельных индексов или ограничений; default и NOT NULL сохраняются.
    op.alter_column('forms', 'is_ai_unchecked', new_column_name='ai_unchecked')
    op.drop_constraint('ck_condition_groups_owner', 'condition_groups', type_='check')
    op.drop_constraint('condition_groups_parent_group_id_fkey', 'condition_groups', type_='foreignkey')
    op.drop_column('condition_groups', 'parent_group_id')
    op.create_check_constraint('ck_condition_groups_owner', 'condition_groups', OWNER_CHECK)


def downgrade():
    op.drop_constraint('ck_condition_groups_owner', 'condition_groups', type_='check')
    op.add_column('condition_groups', sa.Column('parent_group_id', sa.Integer(), nullable=True))
    op.create_foreign_key('condition_groups_parent_group_id_fkey', 'condition_groups', 'condition_groups',
                          ['parent_group_id'], ['id'], ondelete='CASCADE')
    op.create_check_constraint('ck_condition_groups_owner', 'condition_groups', PREVIOUS_CHECK)
    op.alter_column('forms', 'ai_unchecked', new_column_name='is_ai_unchecked')
    op.add_column('forms', sa.Column('locked_by_user_id', sa.Integer(), nullable=True))
    op.add_column('forms', sa.Column('lock_expires_at', sa.DateTime(), nullable=True))
    op.create_foreign_key('fk_forms_locked_by_user_id', 'forms', 'users', ['locked_by_user_id'], ['id'], ondelete='SET NULL')
    op.create_table('form_coauthors',
        sa.Column('form_id', sa.Integer(), sa.ForeignKey('forms.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text("timezone('utc', now())")))
    op.create_index('ix_form_coauthors_user_id', 'form_coauthors', ['user_id'])
    op.create_table('form_invites',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('form_id', sa.Integer(), sa.ForeignKey('forms.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('code', sa.String(40), nullable=False, unique=True),
        sa.Column('created_by_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text("timezone('utc', now())")),
        sa.Column('expires_at', sa.DateTime(), nullable=False))
    table = sa.table('admin_action_types', sa.column('code', sa.String), sa.column('name', sa.String))
    op.bulk_insert(table, [{'code': 'release_form_lock', 'name': 'Принудительное освобождение формы'}])
