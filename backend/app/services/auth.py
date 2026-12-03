from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import User, Role
from app.models.role import AUTHOR, PARTICIPANT
from app.services.security import hash_password, verify_password


class EmailAlreadyExistsError(Exception):
    pass


def register_user(db: Session, email: str, password: str, name: str, is_author: bool) -> User:
    if db.scalar(select(User).where(func.lower(User.email) == email.lower())) is not None:
        raise EmailAlreadyExistsError
    role = db.scalars(select(Role).where(Role.code == (AUTHOR if is_author else PARTICIPANT))).one()
    user = User(email=email, password_hash=hash_password(password), name=name, role=role)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        # Уникальность защищает и от двух одновременных регистраций одного email.
        if getattr(error.orig, "sqlstate", None) == "23505":
            raise EmailAlreadyExistsError from error
        raise
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user is None or user.is_deleted or not verify_password(password, user.password_hash):
        return None
    return user


def change_password(db, user, old_password, new_password):
    try:
        if not verify_password(old_password, user.password_hash):
            raise ValueError('Неверный текущий пароль')
        user.password_hash = hash_password(new_password)
        db.commit()
    except Exception:
        db.rollback()
        raise
