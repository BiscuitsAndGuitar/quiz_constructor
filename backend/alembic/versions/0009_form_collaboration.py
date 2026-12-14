"""Соавторы, приглашения и занятие черновика."""
from alembic import op
import sqlalchemy as sa
revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade():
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
    op.bulk_insert(table, [{'code':'release_form_lock', 'name':'Принудительное освобождение формы'}])


def downgrade():
    op.execute("DELETE FROM admin_actions WHERE action_type_id IN (SELECT id FROM admin_action_types WHERE code = 'release_form_lock')")
    op.execute("DELETE FROM admin_action_types WHERE code = 'release_form_lock'")
    op.drop_table('form_invites')
    op.drop_table('form_coauthors')
    op.drop_constraint('fk_forms_locked_by_user_id', 'forms', type_='foreignkey')
    op.drop_column('forms', 'lock_expires_at')
    op.drop_column('forms', 'locked_by_user_id')
