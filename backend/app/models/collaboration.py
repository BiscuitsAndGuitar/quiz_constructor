from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class FormCoauthor(Base):
    __tablename__ = 'form_coauthors'
    form_id: Mapped[int] = mapped_column(ForeignKey('forms.id', ondelete='CASCADE'), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("timezone('utc', now())"))


class FormInvite(Base):
    __tablename__ = 'form_invites'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    form_id: Mapped[int] = mapped_column(ForeignKey('forms.id', ondelete='CASCADE'), unique=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("timezone('utc', now())"))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
