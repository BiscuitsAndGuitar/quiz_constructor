from sqlalchemy import delete
from app.models import FormCoauthor
from app.services.form_lock import clear_lock
from sqlalchemy import select, func, or_
from app.models import Form, User, Attempt
from app.models.role import AUTHOR
from app.services.admin_users import AdminUserError, lock_admin_changes
from app.services.admin_actions import record_action
from app.services.forms import delete_form
from app.services.form_copy import copy_form


def author_data(user):
    return {'id': user.id, 'name': user.name, 'email': user.email, 'is_deleted': user.is_deleted}


def list_forms(db, *, query=None, is_test=None, is_published=None, is_blocked=None, is_ai_unchecked=None,
               author_id=None, limit=50, offset=0):
    count = select(func.count(Attempt.id)).where(Attempt.form_id == Form.id).correlate(Form).scalar_subquery()
    statement = select(Form, User, count).join(User, User.id == Form.author_id)
    for column, value in [(Form.is_test, is_test), (Form.is_published, is_published),
                          (Form.is_blocked, is_blocked), (Form.is_ai_unchecked, is_ai_unchecked), (Form.author_id, author_id)]:
        if value is not None:
            statement = statement.where(column == value)
    if query:
        statement = statement.where(or_(Form.title.icontains(query, autoescape=True),
                                        Form.public_code.icontains(query, autoescape=True)))
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    rows = db.execute(statement.order_by(Form.created_at.desc(), Form.id.desc()).limit(limit).offset(offset))
    items = []
    for form, author, attempts_count in rows:
        item = {field: getattr(form, field) for field in ('id', 'is_test', 'title', 'is_published',
                'is_ai_unchecked', 'is_blocked', 'block_reason', 'public_code', 'created_at', 'published_at')}
        item.update(author=author_data(author), attempts_count=attempts_count)
        items.append(item)
    return {'total': total, 'items': items}


def get_form(db, id):
    form = db.scalar(select(Form).where(Form.id == id).with_for_update()
                     .execution_options(populate_existing=True)) if 1 <= id <= 2147483647 else None
    if form is None:
        raise AdminUserError(404, 'Форма не найдена')
    return form


def get_new_author(db, id):
    user = db.get(User, id, populate_existing=True) if 1 <= id <= 2147483647 else None
    if user is None:
        raise AdminUserError(404, 'Составитель не найден')
    if user.role.code != AUTHOR or user.is_blocked or user.is_deleted:
        raise AdminUserError(422, 'Выберите незаблокированного и неудалённого составителя')
    return user


def change_form(db, admin_id, id, action, *, reason=None, author_id=None):
    try:
        # Общая блокировка с управлением пользователями: получателя нельзя удалить
        # или сменить ему роль посреди передачи формы.
        lock_admin_changes(db, admin_id)
        form = get_form(db, id)
        old_author = db.get(User, form.author_id)
        details = f'Форма «{form.title}», автор: {old_author.email}'
        target_user_id = None
        changed = True
        if action == 'block_form':
            if not form.is_published:
                raise AdminUserError(409, 'Заблокировать можно только опубликованную форму')
            if form.is_blocked:
                raise AdminUserError(409, 'Форма уже заблокирована')
            form.is_blocked = True
            form.block_reason = reason
            details += f'. Причина: {reason}'
        elif action == 'unblock_form':
            changed = form.is_blocked
            details += f'. Причина: {form.block_reason or ""}'
            form.is_blocked = False
            form.block_reason = None
        elif action in {'transfer_form', 'copy_form_for_author'}:
            author = get_new_author(db, author_id)
            target_user_id = author.id
            if action == 'transfer_form':
                changed = form.author_id != author.id
                details = f'Форма «{form.title}»: {old_author.email} → {author.email}'
                form.author_id = author.id
                db.execute(delete(FormCoauthor).where(FormCoauthor.form_id == form.id, FormCoauthor.user_id == author.id))
                clear_lock(form)
                result = {'id': form.id, 'author': author_data(author)}
            else:
                result = copy_form(db, form, author_id=author.id, commit=False)
                details = f'Форма «{form.title}» → копия №{result["id"]} для {author.email}'
        elif action == 'delete_form':
            count = db.scalar(select(func.count(Attempt.id)).where(Attempt.form_id == form.id))
            details += f'. Прохождений: {count}'
        else:
            raise ValueError('Неизвестное действие с формой')
        if changed:
            record_action(db, admin_id, action, target_user_id=target_user_id,
                          target_form_id=form.id, details=details)
        # Сначала вставляем журнал: удаление формы обнулит его внешний ключ через SET NULL.
        db.flush()
        if action == 'delete_form':
            delete_form(db, form, commit=False)
            result = None
        elif action in {'block_form', 'unblock_form'}:
            result = {'id': form.id, 'is_blocked': form.is_blocked, 'block_reason': form.block_reason}
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


def moderate_or_approve(db, admin_id, id, *, client=None, config=None, approve=False):
    from app.services.ai_moderation import moderate_form, form_text
    from app.services.forms import build_form_response
    try:
        form = get_form(db, id)
        if not form.is_ai_unchecked or (not approve and not form.is_published):
            raise AdminUserError(409, 'Форма не требует проверки ИИ')
        if not approve:
            text, is_test = form_text(build_form_response(db, form)), form.is_test
            db.commit()
            result = moderate_form(db, admin_id, id, is_test, text, client, config)
            if result.status in {'disabled', 'unavailable'}:
                raise AdminUserError(503, 'Сервис ИИ отключён или недоступен')
            form = get_form(db, id)
            if not form.is_ai_unchecked or not form.is_published:
                raise AdminUserError(409, 'Форма не требует проверки ИИ')
            allowed = result.status == 'allowed'
            form.is_ai_unchecked = not allowed
            record_action(db, admin_id, 'ai_check_form', target_form_id=id,
                          details='разрешено' if allowed else f'нарушение: {result.reason}')
            response = {'id': id, 'is_ai_unchecked': form.is_ai_unchecked, 'allowed': allowed, 'reason': result.reason}
        else:
            form.is_ai_unchecked = False
            record_action(db, admin_id, 'approve_form_ai', target_form_id=id, details='Ручное одобрение формы')
            response = {'id': id, 'is_ai_unchecked': False}
        db.commit()
        return response
    except Exception:
        db.rollback()
        raise
