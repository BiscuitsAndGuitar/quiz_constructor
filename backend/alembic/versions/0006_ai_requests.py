"""Журнал обращений к ИИ и справочник видов запросов."""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    types = op.create_table("ai_request_types",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False))
    op.bulk_insert(types, [
        {"code": "generate_form", "name": "Создание формы по описанию"},
        {"code": "moderate_form", "name": "Проверка формы при публикации"},
        {"code": "review_results", "name": "Обзор результатов теста"},
    ])
    op.create_table("ai_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("request_type_id", sa.Integer(), sa.ForeignKey("ai_request_types.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("form_id", sa.Integer(), sa.ForeignKey("forms.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_success", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("error_text", sa.Text(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("timezone('utc', now())")))
    op.create_index("ix_ai_requests_user_id_created_at", "ai_requests", ["user_id", "created_at"])


def downgrade():
    op.drop_index("ix_ai_requests_user_id_created_at", table_name="ai_requests")
    op.drop_table("ai_requests")
    op.drop_table("ai_request_types")
