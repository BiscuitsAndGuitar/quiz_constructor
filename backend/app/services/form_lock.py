from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.models import Form, User

LOCK_MINUTES = 5


def now_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class CollaborationError(Exception):
    def __init__(self, status, detail):
        self.status = status
        self.body = {'detail': detail}
        super().__init__(detail)


class FormLockedError(CollaborationError):
    def __init__(self, locked_by, expires_at):
        super().__init__(409, 'Форму сейчас редактирует другой пользователь')
        self.locked_by, self.expires_at = locked_by, expires_at
        self.body.update(locked_by=locked_by, expires_at=expires_at)


def active_holder(form, now=None):
    if not form.is_published and form.locked_by_user_id is not None and form.lock_expires_at is not None and form.lock_expires_at > (now or now_utc()):
        return form.locked_by_user_id
    return None


def lock_info(db, form, user_id):
    holder = active_holder(form)
    user = db.get(User, holder) if holder is not None else None
    return {'locked_by': {'id': user.id, 'name': user.name} if user else None,
            'is_mine': holder is not None and holder == user_id,
            'expires_at': form.lock_expires_at if holder is not None else None}


def read_locked_form(db, id):
    # Короткая блокировка строки сериализует проверку и запись: два запроса не займут форму одновременно.
    form = db.scalar(select(Form).where(Form.id == id).with_for_update().execution_options(populate_existing=True))
    if form is None:
        raise CollaborationError(404, 'Форма не найдена')
    return form


def check_draft(form):
    if form.is_published:
        raise CollaborationError(409, 'Форма уже опубликована')


def check_lock(db, form, user_id):
    check_draft(form)
    holder = active_holder(form)
    if holder is not None and holder != user_id:
        info = lock_info(db, form, user_id)
        raise FormLockedError(info['locked_by'], info['expires_at'])


def acquire(db, form, user_id):
    check_lock(db, form, user_id)
    form.locked_by_user_id = user_id
    form.lock_expires_at = now_utc() + timedelta(minutes=LOCK_MINUTES)


def clear_lock(form):
    form.locked_by_user_id = None
    form.lock_expires_at = None


def release(form, user_id, force=False):
    check_draft(form)
    holder = active_holder(form)
    if holder is None or (not force and holder != user_id):
        return False
    clear_lock(form)
    return True
