"""ИИ-разбор завершённой попытки теста."""
from alembic import op
import sqlalchemy as sa
revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("forms", sa.Column("allow_ai_review", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table("attempt_ai_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("attempts.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("review_text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("timezone('utc', now())")))


def downgrade():
    op.drop_table("attempt_ai_reviews")
    op.drop_column("forms", "allow_ai_review")
