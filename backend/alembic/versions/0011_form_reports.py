"""Жалобы участников на содержимое форм."""
from alembic import op
import sqlalchemy as sa

revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None


def upgrade():
    reasons = op.create_table('report_reasons',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('code', sa.String(30), nullable=False, unique=True),
        sa.Column('name', sa.String(100), nullable=False))
    op.bulk_insert(reasons, [
        {'code': code, 'name': name} for code, name in [
            ('insult_hate', 'Оскорбления и ненависть'),
            ('violence', 'Насилие и опасные призывы'),
            ('sexual', 'Сексуальный контент'),
            ('fraud', 'Мошенничество и фишинг'),
            ('illegal', 'Незаконное содержание'),
            ('other', 'Другое')]])
    op.create_table('form_reports',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('form_id', sa.Integer(), sa.ForeignKey('forms.id', ondelete='CASCADE'), nullable=False),
        sa.Column('attempt_id', sa.Integer(), sa.ForeignKey('attempts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('reason_id', sa.Integer(), sa.ForeignKey('report_reasons.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('comment', sa.Text(), nullable=True),
        sa.Column('is_reviewed', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('reviewed_by_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text("timezone('utc', now())")),
        sa.UniqueConstraint('attempt_id', name='uq_form_reports_attempt_id'))
    op.create_index('ix_form_reports_form_id_is_reviewed', 'form_reports', ['form_id', 'is_reviewed'])
    op.execute("INSERT INTO admin_action_types (code, name) VALUES ('dismiss_form_reports', 'Отклонение жалоб на форму')")


def downgrade():
    op.execute("DELETE FROM admin_actions WHERE action_type_id IN (SELECT id FROM admin_action_types WHERE code='dismiss_form_reports')")
    op.execute("DELETE FROM admin_action_types WHERE code='dismiss_form_reports'")
    op.drop_index('ix_form_reports_form_id_is_reviewed', table_name='form_reports')
    op.drop_table('form_reports')
    op.drop_table('report_reasons')
