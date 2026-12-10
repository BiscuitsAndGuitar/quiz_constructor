from datetime import datetime
from pydantic import BaseModel, StrictInt, field_validator
from pydantic_core import PydanticCustomError


class FormBlockRequest(BaseModel):
    reason: str

    @field_validator('reason')
    @classmethod
    def check_reason(cls, value):
        value = value.strip()
        if not 1 <= len(value) <= 1000:
            raise PydanticCustomError('form', 'Укажите причину блокировки от 1 до 1000 символов')
        return value


class FormAuthorRequest(BaseModel):
    author_id: StrictInt


class FormAuthor(BaseModel):
    id: int
    name: str
    email: str
    is_deleted: bool


class FormBlockResponse(BaseModel):
    id: int
    is_blocked: bool
    block_reason: str | None


class FormTransferResponse(BaseModel):
    id: int
    author: FormAuthor


class AdminFormItem(FormBlockResponse):
    is_ai_unchecked: bool
    is_test: bool
    title: str
    is_published: bool
    public_code: str
    author: FormAuthor
    attempts_count: int
    created_at: datetime
    published_at: datetime | None


class AdminFormList(BaseModel):
    total: int
    items: list[AdminFormItem]


class FormAiApproved(BaseModel):
    id: int
    is_ai_unchecked: bool


class FormAiChecked(FormAiApproved):
    allowed: bool
    reason: str | None
