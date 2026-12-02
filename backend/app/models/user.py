from datetime import datetime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import DateTime, ForeignKey, Integer, String, text

from app.database import Base
from app.models.role import Role, AUTHOR, ADMIN


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False, index=True,
    )
    role: Mapped[Role] = relationship(lazy="joined")

    @property
    def is_author(self) -> bool:
        return self.role.code == AUTHOR

    @property
    def is_admin(self) -> bool:
        return self.role.code == ADMIN

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=text("timezone('utc', now())"),
    )
