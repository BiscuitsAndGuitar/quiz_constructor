from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from app.models import AiRequest, AiRequestType


class AiLimitError(Exception):
    def __init__(self, limit, used):
        self.body = {"detail": "Лимит запросов к ИИ исчерпан", "limit": limit, "used": used}


def ai_limits(db, user_id, config, now=None):
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    used = db.scalar(select(func.count(AiRequest.id)).join(AiRequestType).where(
        AiRequestType.code != "moderate_form",
        AiRequest.user_id == user_id, AiRequest.created_at >= now - timedelta(hours=24),
        AiRequest.created_at <= now))
    return {"enabled": config.ai_enabled, "daily_limit": config.AI_DAILY_LIMIT,
            "used": used, "remaining": max(0, config.AI_DAILY_LIMIT - used)}
