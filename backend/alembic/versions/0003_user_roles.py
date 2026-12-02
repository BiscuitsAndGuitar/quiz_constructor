"""Справочник ролей вместо users.is_author.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade():
    roles = op.create_table('roles',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('code', sa.String(20), nullable=False, unique=True),
        sa.Column('name', sa.String(50), nullable=False),
    )
    op.bulk_insert(roles, [
        {'code': 'participant', 'name': 'Участник'},
        {'code': 'author', 'name': 'Составитель'},
        {'code': 'admin', 'name': 'Администратор'},
    ])
    op.add_column('users', sa.Column('role_id', sa.Integer(), nullable=True))
    # Сначала переносим существующие роли, затем запрещаем NULL и удаляем старое поле.
    op.execute("""UPDATE users SET role_id = roles.id FROM roles
                  WHERE roles.code = CASE WHEN users.is_author THEN 'author' ELSE 'participant' END""")
    op.alter_column('users', 'role_id', nullable=False)
    op.create_foreign_key('fk_users_role_id_roles', 'users', 'roles', ['role_id'], ['id'], ondelete='RESTRICT')
    op.create_index('ix_users_role_id', 'users', ['role_id'])
    op.drop_column('users', 'is_author')


def downgrade():
    op.add_column('users', sa.Column('is_author', sa.Boolean(), nullable=False, server_default=sa.false()))
    # Старая схема не знает администратора: при откате он становится участником.
    op.execute("""UPDATE users SET is_author = (roles.code = 'author')
                  FROM roles WHERE users.role_id = roles.id""")
    op.drop_index('ix_users_role_id', table_name='users')
    op.drop_constraint('fk_users_role_id_roles', 'users', type_='foreignkey')
    op.drop_column('users', 'role_id')
    op.drop_table('roles')
