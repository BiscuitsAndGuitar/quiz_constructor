"""Блокировка пользователей и журнал администратора."""
from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('is_blocked', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('users', sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.false()))
    types = op.create_table('admin_action_types',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('code', sa.String(40), unique=True, nullable=False),
        sa.Column('name', sa.String(100), nullable=False))
    op.bulk_insert(types, [
        {'code': code, 'name': name} for code, name in [
            ('create_user', 'Создание пользователя'), ('block_user', 'Блокировка пользователя'),
            ('unblock_user', 'Разблокировка пользователя'), ('delete_user', 'Удаление пользователя'),
            ('change_user_role', 'Смена роли пользователя'), ('reset_user_password', 'Сброс пароля пользователя'),
            ('block_form', 'Блокировка формы'), ('unblock_form', 'Разблокировка формы'),
            ('transfer_form', 'Передача формы'), ('copy_form_for_author', 'Копирование формы составителю'),
            ('edit_draft_form', 'Редактирование черновика'), ('delete_form', 'Удаление формы'),
            ('view_attempt_details', 'Просмотр ответов участника'), ('delete_library_block', 'Удаление блока библиотеки'),
            ('make_library_block_private', 'Скрытие блока из публичной библиотеки'),
        ]])
    op.create_table('admin_actions',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('admin_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('action_type_id', sa.Integer(), sa.ForeignKey('admin_action_types.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('target_user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('target_form_id', sa.Integer(), sa.ForeignKey('forms.id', ondelete='SET NULL'), nullable=True),
        sa.Column('details', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text("timezone('utc', now())")))
    op.create_index('ix_admin_actions_created_at', 'admin_actions', ['created_at'])


def downgrade():
    op.drop_index('ix_admin_actions_created_at', table_name='admin_actions')
    op.drop_table('admin_actions')
    op.drop_table('admin_action_types')
    op.drop_column('users', 'is_deleted')
    op.drop_column('users', 'is_blocked')
