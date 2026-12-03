from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class AdminActionType(Base):
    __tablename__ = 'admin_action_types'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


class AdminAction(Base):
    __tablename__ = 'admin_actions'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    admin_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    action_type_id: Mapped[int] = mapped_column(ForeignKey('admin_action_types.id', ondelete='RESTRICT'), nullable=False)
    target_user_id: Mapped[int | None] = mapped_column(ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    target_form_id: Mapped[int | None] = mapped_column(ForeignKey('forms.id', ondelete='SET NULL'), nullable=True)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True,
                                              server_default=text("timezone('utc', now())"))
