from datetime import datetime
from pydantic import BaseModel


class LibraryOwner(BaseModel):
    id: int
    name: str
    is_deleted: bool


class AdminLibraryItem(BaseModel):
    id: int
    title: str
    description: str | None
    is_test: bool
    is_public: bool
    tags: list[str]
    owner: LibraryOwner
    questions_count: int
    created_at: datetime


class AdminLibraryList(BaseModel):
    total: int
    items: list[AdminLibraryItem]
