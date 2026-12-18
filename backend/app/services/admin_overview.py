from datetime import datetime, timedelta, timezone
from sqlalchemy import select, func
from app.models import User, Role, Form, Attempt, LibraryBlock, AdminAction, AdminActionType
from app.models import FormReport
from app.models.role import PARTICIPANT, AUTHOR, ADMIN
from app.services.admin_users import AdminUserError


def summary(db, now=None):
    now = now if now is not None else datetime.now(timezone.utc).replace(tzinfo=None)
    roles = dict(db.execute(select(Role.code, func.count(User.id)).join(User, User.role_id == Role.id)
                            .where(User.is_deleted.is_(False)).group_by(Role.code)).all())
    def count(model, *conditions):
        return db.scalar(select(func.count()).select_from(model).where(*conditions))
    return {
        'users': {'participants': roles.get(PARTICIPANT, 0), 'authors': roles.get(AUTHOR, 0),
                  'admins': roles.get(ADMIN, 0),
                  'blocked': count(User, User.is_deleted.is_(False), User.is_blocked.is_(True)),
                  'deleted': count(User, User.is_deleted.is_(True))},
        'forms': {'surveys': count(Form, Form.is_test.is_(False)), 'tests': count(Form, Form.is_test.is_(True)),
                  'drafts': count(Form, Form.is_published.is_(False)), 'published': count(Form, Form.is_published.is_(True)),
                  'ai_unchecked': count(Form, Form.is_published.is_(True), Form.ai_unchecked.is_(True)),
                  'reported': count(Form, Form.id.in_(select(FormReport.form_id).where(FormReport.is_reviewed.is_(False)))),
                  'blocked': count(Form, Form.is_blocked.is_(True))},
        'attempts': {'total': count(Attempt), 'finished': count(Attempt, Attempt.finished_at.is_not(None)),
                     'last_7_days': count(Attempt, Attempt.started_at >= now - timedelta(days=7), Attempt.started_at <= now)},
        'library_blocks': count(LibraryBlock)}


def action_types(db):
    return [{'code': row.code, 'name': row.name} for row in db.scalars(select(AdminActionType).order_by(AdminActionType.id))]


def list_actions(db, *, action=None, admin_id=None, target_user_id=None, target_form_id=None, limit=50, offset=0):
    statement = (select(AdminAction, User, AdminActionType).join(User, User.id == AdminAction.admin_id)
                 .join(AdminActionType, AdminActionType.id == AdminAction.action_type_id))
    if action is not None:
        if db.scalar(select(AdminActionType.id).where(AdminActionType.code == action)) is None:
            raise AdminUserError(422, 'Неизвестный вид действия администратора')
        statement = statement.where(AdminActionType.code == action)
    for column, value in [(AdminAction.admin_id, admin_id), (AdminAction.target_user_id, target_user_id),
                          (AdminAction.target_form_id, target_form_id)]:
        if value is not None:
            statement = statement.where(column == value)
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    rows = db.execute(statement.order_by(AdminAction.created_at.desc(), AdminAction.id.desc()).limit(limit).offset(offset))
    return {'total': total, 'items': [
        {'id': row.id, 'created_at': row.created_at, 'admin': {'id': admin.id, 'name': admin.name},
         'action': {'code': kind.code, 'name': kind.name}, 'target_user_id': row.target_user_id,
         'target_form_id': row.target_form_id, 'details': row.details} for row, admin, kind in rows]}
