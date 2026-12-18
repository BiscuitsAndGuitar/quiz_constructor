from app import models
from app.database import Base


def test_table_names():
    expected = {
        "users", "roles", "forms", "blocks", "questions", "question_types",
        "question_choices", "correct_text_answers", "images", "grading_scale",
        "condition_groups", "conditions", "condition_operators", "attempts",
        "attempt_answers", "attempt_answer_choices", "library_blocks", "tags",
        "library_block_tags", "early_finish_rules", "admin_actions", "admin_action_types", "ai_requests", "ai_request_types", "attempt_ai_reviews", "report_reasons", "form_reports",
    }
    assert set(Base.metadata.tables) == expected
    assert len(Base.metadata.tables) == 27
