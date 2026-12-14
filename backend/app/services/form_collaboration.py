import secrets
from datetime import timedelta
from sqlalchemy import delete, select, update
from app.models import Form, FormCoauthor, FormInvite, User
from app.services.form_lock import (CollaborationError, now_utc, read_locked_form, acquire, release, lock_info, clear_lock)
from app.services.admin_actions import record_action


def change_lock(db, form_id, user, action):
    from app.dependencies import check_form_access
    try:
        form = read_locked_form(db, form_id)
        check_form_access(db, form, user, ('owner', 'admin') if action == 'force' else ('owner', 'coauthor', 'admin'))
        if action == 'acquire':
            acquire(db, form, user.id)
            result = lock_info(db, form, user.id)
        else:
            previous = db.get(User, form.locked_by_user_id) if form.locked_by_user_id else None
            changed = release(form, user.id, force=action == 'force')
            if changed and action == 'force' and user.is_admin:
                record_action(db, user.id, 'release_form_lock', target_form_id=form.id,
                              details=f'Форма «{form.title}», занимал: {previous.name if previous else "неизвестно"}')
            result = {'released': changed}
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


def coauthors(db, form, role):
    owner = db.get(User, form.author_id)
    rows = db.execute(select(FormCoauthor, User).join(User, User.id == FormCoauthor.user_id)
                      .where(FormCoauthor.form_id == form.id).order_by(FormCoauthor.created_at, User.id))
    invite = db.scalar(select(FormInvite).where(FormInvite.form_id == form.id, FormInvite.expires_at > now_utc())) if role in ('owner', 'admin') else None
    return {'owner': {'id': owner.id, 'name': owner.name},
            'coauthors': [{'user_id': user.id, 'name': user.name, 'added_at': row.created_at} for row, user in rows],
            'invite': {'code': invite.code, 'expires_at': invite.expires_at} if invite else None}


def change_invite(db, form_id, user, create):
    from app.dependencies import check_form_access
    try:
        form = read_locked_form(db, form_id)
        check_form_access(db, form, user, ('owner',))
        old = db.scalar(select(FormInvite).where(FormInvite.form_id == form.id))
        if old is None and not create:
            raise CollaborationError(404, 'Ссылка не найдена')
        if old:
            db.delete(old)
            db.flush()
        result = None
        if create:
            invite = FormInvite(form_id=form.id, created_by_id=user.id, code=secrets.token_urlsafe(30), expires_at=now_utc()+timedelta(days=7))
            db.add(invite)
            result = {'code': invite.code, 'expires_at': invite.expires_at}
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


def remove_coauthor(db, form_id, actor, user_id):
    from app.dependencies import check_form_access
    try:
        form = read_locked_form(db, form_id)
        role = check_form_access(db, form, actor, ('owner', 'coauthor'))
        if role != 'owner' and actor.id != user_id:
            raise CollaborationError(403, 'Можно убрать только себя из соавторов')
        row = db.get(FormCoauthor, (form.id, user_id))
        if row is None:
            raise CollaborationError(404, 'Соавтор не найден')
        db.delete(row)
        if form.locked_by_user_id == user_id:
            clear_lock(form)
        db.commit()
    except Exception:
        db.rollback()
        raise


def find_invite(db, code):
    invite = db.scalar(select(FormInvite).where(FormInvite.code == code, FormInvite.expires_at > now_utc()))
    if invite is None:
        raise CollaborationError(404, 'Ссылка не найдена или истекла')
    return invite


def invitation(db, code):
    invite = find_invite(db, code)
    form = db.get(Form, invite.form_id)
    return {'form_title': form.title, 'is_test': form.is_test, 'is_published': form.is_published,
            'owner_name': db.get(User, form.author_id).name}


def accept_invite(db, code, user):
    try:
        invite = find_invite(db, code)
        form = read_locked_form(db, invite.form_id)
        # Повторно читаем после ожидания строки формы: ссылку могли отозвать или заменить.
        invite = find_invite(db, code)
        if form.author_id == user.id or db.get(FormCoauthor, (form.id, user.id)) is not None:
            raise CollaborationError(409, 'Вы владелец этой формы или уже соавтор')
        db.add(FormCoauthor(form_id=form.id, user_id=user.id))
        db.commit()
        return {'form_id': form.id}
    except Exception:
        db.rollback()
        raise


def remove_user_collaboration(db, user_id):
    db.execute(delete(FormCoauthor).where(FormCoauthor.user_id == user_id))
    db.execute(update(Form).where(Form.locked_by_user_id == user_id).values(locked_by_user_id=None, lock_expires_at=None))
    # Анонимизация не удаляет users: каскад здесь не сработает.
    db.execute(delete(FormInvite).where(FormInvite.created_by_id == user_id))
