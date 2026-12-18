from datetime import datetime

from pydantic import BaseModel, field_validator
from pydantic_core import PydanticCustomError

from app.schemas.admin_forms import FormAuthor


class ReportRequest(BaseModel):
    reason: str
    comment: str | None = None

    @field_validator('comment')
    @classmethod
    def check_comment(cls, value):
        if value is None:
            return None
        value = value.strip()
        if len(value) > 500:
            raise PydanticCustomError('form', 'Пояснение к жалобе должно быть не длиннее 500 символов')
        return value or None


class ReportCreated(BaseModel):
    id: int


class ReportReasonResponse(BaseModel):
    code: str
    name: str


class ReportReasonCount(ReportReasonResponse):
    count: int


class ReportForm(BaseModel):
    id: int
    title: str
    is_test: bool
    is_published: bool
    is_blocked: bool
    ai_unchecked: bool
    author: FormAuthor


class ReportGroup(BaseModel):
    form: ReportForm
    unreviewed_count: int
    total_count: int
    reasons: list[ReportReasonCount]
    last_report_at: datetime


class ReportList(BaseModel):
    total: int
    items: list[ReportGroup]


class ReportReviewer(BaseModel):
    id: int
    name: str


class ReportDetail(BaseModel):
    id: int
    reason: ReportReasonResponse
    comment: str | None
    is_reviewed: bool
    created_at: datetime
    reviewed_at: datetime | None
    reviewed_by: ReportReviewer | None


class ReportsDismissed(BaseModel):
    id: int
    dismissed: int
