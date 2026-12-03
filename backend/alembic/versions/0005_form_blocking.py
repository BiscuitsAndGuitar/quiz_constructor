"""Блокировка опубликованных форм."""
from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('forms', sa.Column('is_blocked', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('forms', sa.Column('block_reason', sa.Text(), nullable=True))


def downgrade():
    op.drop_column('forms', 'block_reason')
    op.drop_column('forms', 'is_blocked')
