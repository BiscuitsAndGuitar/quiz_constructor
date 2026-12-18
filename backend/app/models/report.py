from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, false, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ReportReason(Base):
    __tablename__ = 'report_reasons'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


class FormReport(Base):
    __tablename__ = 'form_reports'
    __table_args__ = (
        UniqueConstraint('attempt_id', name='uq_form_reports_attempt_id'),
        Index('ix_form_reports_form_id_is_reviewed', 'form_id', 'is_reviewed'),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    form_id: Mapped[int] = mapped_column(ForeignKey('forms.id', ondelete='CASCADE'), nullable=False)
    attempt_id: Mapped[int] = mapped_column(ForeignKey('attempts.id', ondelete='CASCADE'), nullable=False)
    reason_id: Mapped[int] = mapped_column(ForeignKey('report_reasons.id', ondelete='RESTRICT'), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                               server_default=text("timezone('utc', now())"))
