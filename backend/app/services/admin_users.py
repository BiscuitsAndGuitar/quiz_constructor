from app.services.form_collaboration import remove_user_collaboration
from sqlalchemy import select, func, or_
from sqlalchemy.exc import IntegrityError
from app.models import User, Role, Form, Attempt, LibraryBlock
from app.models.role import ADMIN, AUTHOR, PARTICIPANT
from app.services.admin_actions import record_action
from app.services.security import hash_password


class AdminUserError(Exception):
    def __init__(self, status, detail):
        self.status = status
        self.detail = detail
        super().__init__(detail)


def user_query():
    forms = select(func.count(Form.id)).where(Form.author_id == User.id).correlate(User).scalar_subquery()
    attempts = select(func.count(Attempt.id)).where(Attempt.user_id == User.id).correlate(User).scalar_subquery()
    return select(User, forms, attempts)


def user_data(row):
    user, forms_count, attempts_count = row
    return dict(id=user.id, email=user.email, name=user.name, role=user.role.code,
                is_author=user.is_author, is_admin=user.is_admin, is_blocked=user.is_blocked,
                is_deleted=user.is_deleted, created_at=user.created_at,
                forms_count=forms_count, attempts_count=attempts_count)


def get_user(db, id):
    row = db.execute(user_query().where(User.id == id if 1 <= id <= 2147483647 else False)).first()
    if row is None:
        raise AdminUserError(404, 'Пользователь не найден')
    return user_data(row)


def list_users(db, query=None, role=None, is_blocked=None, include_deleted=False, limit=50, offset=0):
    filters = []
    if not include_deleted:
        filters.append(User.is_deleted.is_(False))
    if query:
        filters.append(or_(User.email.icontains(query, autoescape=True), User.name.icontains(query, autoescape=True)))
    if role:
        filters.append(User.role.has(Role.code == role))
    if is_blocked is not None:
        filters.append(User.is_blocked == is_blocked)
    total = db.scalar(select(func.count(User.id)).where(*filters))
    rows = db.execute(user_query().where(*filters).order_by(User.created_at.desc(), User.id.desc()).limit(limit).offset(offset))
    return {'total': total, 'items': [user_data(row) for row in rows]}


def lock_admin_changes(db, admin_id=None):
    # Общая блокировка не позволяет двум администраторам одновременно заблокировать друг друга.
    db.execute(select(Role.id).where(Role.code == ADMIN).with_for_update()).one()
    if admin_id is not None:
        actor = db.get(User, admin_id, populate_existing=True)
        if actor is None or actor.is_blocked or actor.is_deleted:
            raise AdminUserError(401, 'Аккаунт заблокирован')
        if actor.role.code != ADMIN:
            raise AdminUserError(403, 'Доступ только для администратора')


def protect_user(admin_id, user, active_admins):
    if user.id == admin_id:
        raise AdminUserError(409, 'Нельзя заблокировать или удалить себя')
    if user.role.code == ADMIN and not user.is_blocked and not user.is_deleted and active_admins <= 1:
        raise AdminUserError(409, 'Нельзя заблокировать или удалить последнего администратора')


def create_user(db, data, admin_id=None):
    try:
        lock_admin_changes(db, admin_id)
        email = data.email.strip().lower()
        if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
            raise AdminUserError(409, 'Пользователь с таким email уже есть')
        role = db.scalars(select(Role).where(Role.code == data.role)).one()
        user = User(email=email, name=data.name, password_hash=hash_password(data.password), role=role)
        db.add(user)
        db.flush()
        if admin_id is not None:
            record_action(db, admin_id, 'create_user', user.id, f'{email}; роль: {role.code}')
        result = get_user(db, user.id)
        db.commit()
        return result
    except IntegrityError as error:
        db.rollback()
        if getattr(error.orig, 'sqlstate', None) == '23505':
            raise AdminUserError(409, 'Пользователь с таким email уже есть') from None
        raise
    except Exception:
        db.rollback()
        raise


def change_user(db, admin_id, id, action, value=None):
    try:
        lock_admin_changes(db, admin_id)
        user = db.scalar(select(User).where(User.id == id if 1 <= id <= 2147483647 else False)
                         .with_for_update(of=User).execution_options(populate_existing=True))
        if user is None:
            raise AdminUserError(404, 'Пользователь не найден')
        if user.is_deleted:
            raise AdminUserError(409, 'Пользователь уже удалён')
        details = user.email
        changed = True
        if action in ('block_user', 'delete_user'):
            count = db.scalar(select(func.count(User.id)).where(User.role.has(Role.code == ADMIN),
                              User.is_blocked.is_(False), User.is_deleted.is_(False)))
            protect_user(admin_id, user, count)
        if action == 'block_user':
            changed = not user.is_blocked
            user.is_blocked = True
        elif action == 'unblock_user':
            changed = user.is_blocked
            user.is_blocked = False
        elif action == 'change_user_role':
            if value not in (PARTICIPANT, AUTHOR):
                raise AdminUserError(422, 'Роль должна быть participant или author')
            if user.role.code == ADMIN:
                raise AdminUserError(409, 'Роль администратора менять нельзя')
            changed = user.role.code != value
            if changed and value == PARTICIPANT and db.scalar(select(Form.id).where(Form.author_id == id).limit(1)) is not None:
                raise AdminUserError(409, 'У составителя есть формы: сначала передайте или удалите их')
            details = f'{user.email}: {user.role.code} → {value}'
            if changed and value == PARTICIPANT:
                remove_user_collaboration(db, user.id)
            user.role = db.scalars(select(Role).where(Role.code == value)).one()
        elif action == 'reset_user_password':
            user.password_hash = hash_password(value)
        elif action == 'delete_user':
            remove_user_collaboration(db, user.id)
            # Как при обычном удалении: db.delete и каскады БД, но один commit вместе с журналом.
            for form in db.scalars(select(Form).where(Form.author_id == id, Form.is_published.is_(False))):
                db.delete(form)
            for block in db.scalars(select(LibraryBlock).where(LibraryBlock.owner_id == id)):
                db.delete(block)
            user.name = 'Удалённый пользователь'
            user.email = f'deleted-{id}@deleted.invalid'
            user.password_hash = '!deleted'
            user.is_deleted = True
            user.is_blocked = True
        else:
            raise ValueError('Неизвестное действие с пользователем')
        if changed:
            record_action(db, admin_id, action, id, details)
        db.flush()
        result = get_user(db, id)
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise
