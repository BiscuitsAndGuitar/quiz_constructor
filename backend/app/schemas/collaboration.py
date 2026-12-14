from datetime import datetime
from pydantic import BaseModel


class Person(BaseModel):
    id: int
    name: str


class FormLock(BaseModel):
    locked_by: Person | None
    is_mine: bool
    expires_at: datetime | None


class Released(BaseModel):
    released: bool


class InviteLink(BaseModel):
    code: str
    expires_at: datetime


class Coauthor(BaseModel):
    user_id: int
    name: str
    added_at: datetime


class Coauthors(BaseModel):
    owner: Person
    coauthors: list[Coauthor]
    invite: InviteLink | None


class Invitation(BaseModel):
    form_title: str
    is_test: bool
    owner_name: str
    is_published: bool


class Accepted(BaseModel):
    form_id: int
