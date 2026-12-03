from datetime import datetime
from typing import Literal
from pydantic import BaseModel
from app.schemas.auth import RegistrationData


class AdminUserCreate(RegistrationData):
    role: Literal['participant', 'author', 'admin']


class UserRoleChange(BaseModel):
    role: Literal['participant', 'author']


class AdminUserResponse(BaseModel):
    id: int
    email: str
    name: str
    role: str
    is_author: bool
    is_admin: bool
    is_blocked: bool
    is_deleted: bool
    created_at: datetime
    forms_count: int
    attempts_count: int


class AdminUserList(BaseModel):
    total: int
    items: list[AdminUserResponse]
