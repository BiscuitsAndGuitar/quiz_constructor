from datetime import datetime
from pydantic import BaseModel


class UserCounts(BaseModel):
    participants: int
    authors: int
    admins: int
    blocked: int
    deleted: int


class FormCounts(BaseModel):
    reported: int
    ai_unchecked: int
    surveys: int
    tests: int
    drafts: int
    published: int
    blocked: int


class AttemptCounts(BaseModel):
    total: int
    finished: int
    last_7_days: int


class AdminSummary(BaseModel):
    users: UserCounts
    forms: FormCounts
    attempts: AttemptCounts
    library_blocks: int


class ActionType(BaseModel):
    code: str
    name: str


class ActionAdmin(BaseModel):
    id: int
    name: str


class ActionItem(BaseModel):
    id: int
    created_at: datetime
    admin: ActionAdmin
    action: ActionType
    target_user_id: int | None
    target_form_id: int | None
    details: str


class ActionList(BaseModel):
    total: int
    items: list[ActionItem]
