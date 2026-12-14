import secrets
import string
from datetime import datetime, timezone

from sqlalchemy import delete, func, select, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Attempt, Block, Form, GradingScale, User, FormCoauthor
from app.schemas.forms import FormSave, FormSettings
from app.services.form_validation import InvalidFormError
from app.services.form_validation import publication_problems
from app.services.admin_actions import record_action
from app.services.block_storage import read_blocks, validate_blocks, write_blocks


class PublishedFormError(Exception):
    pass


class PublicationError(Exception):
    def __init__(self, problems):
        self.problems = problems
        super().__init__("Форма не прошла проверку")


class ModerationRejectedError(Exception):
    def __init__(self, reason):
        self.reason = reason
        super().__init__("ИИ не пропустил форму")


def publish_form(db: Session, form: Form, client, config, user=None) -> dict:
    from app.services.ai_moderation import form_text, moderate_form
    try:
        db.refresh(form, with_for_update=True)
        if form.is_published:
            raise PublishedFormError("Форма уже опубликована")
        if user is not None:
            from app.dependencies import check_form_access
            from app.services.form_lock import check_lock
            check_form_access(db, form, user, ('owner', 'coauthor'))
            check_lock(db, form, user.id)
        snapshot = build_form_response(db, form)
        problems = publication_problems(snapshot)
        if problems:
            raise PublicationError(problems)
        form_id, author_id = form.id, form.author_id
        text = form_text(snapshot)
        # Отпускаем блокировку на время сети. Затем проверяем и состояние, и снимок:
        # сохранение черновика во время проверки не должно обойти проверку ИИ.
        db.commit()
        result = moderate_form(db, author_id, form_id, snapshot['is_test'], text, client, config)
        if result.status == 'rejected':
            raise ModerationRejectedError(result.reason)
        form = db.scalar(select(Form).where(Form.id == form_id).with_for_update()
                         .execution_options(populate_existing=True))
        if form is None or form.is_published:
            raise PublishedFormError("Форма удалена или уже опубликована")
        if form.author_id != author_id or build_form_response(db, form) != snapshot:
            raise PublishedFormError("Форма изменена во время проверки. Повторите публикацию")
        if user is not None:
            check_form_access(db, form, user, ('owner', 'coauthor'))
            check_lock(db, form, user.id)
        from app.services.form_lock import clear_lock
        clear_lock(form)
        form.is_published = True
        form.is_ai_unchecked = result.status == 'unavailable'
        form.published_at = datetime.now(timezone.utc).replace(tzinfo=None)
        db.flush()
        response = {"id": form.id, "is_published": True, "published_at": form.published_at,
                    "public_code": form.public_code, "is_ai_unchecked": form.is_ai_unchecked}
        db.commit()
        return response
    except Exception:
        db.rollback()
        raise


def list_forms(db: Session, author_id: int) -> list[dict]:
    attempts_count = (
        select(func.count(Attempt.id)).where(Attempt.form_id == Form.id)
        .correlate(Form).scalar_subquery()
    )
    rows = db.execute(
        select(Form, attempts_count).where(or_(Form.author_id == author_id,
            Form.id.in_(select(FormCoauthor.form_id).where(FormCoauthor.user_id == author_id))))
        .order_by(Form.created_at.desc(), Form.id.desc())
    )
    from app.services.form_lock import lock_info
    return [
        {"my_role": 'owner' if form.author_id == author_id else 'coauthor',
         "owner": {'id': form.author_id, 'name': db.get(User, form.author_id).name},
         "lock": lock_info(db, form, author_id), "id": form.id, "is_test": form.is_test, "title": form.title,
         "is_ai_unchecked": form.is_ai_unchecked, "is_published": form.is_published, "requires_login": form.requires_login,
         "public_code": form.public_code, "attempts_count": count, "is_blocked": form.is_blocked, "block_reason": form.block_reason,
         "created_at": form.created_at, "published_at": form.published_at}
        for form, count in rows
    ]


def generate_public_code() -> str:
    return "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(8))


def create_form(db: Session, author_id: int, title: str, is_test: bool) -> Form:
    while True:
        form = Form(author_id=author_id, title=title, is_test=is_test,
                    public_code=generate_public_code())
        try:
            db.add(form)
            db.flush()
            db.add(Block(form_id=form.id, title=None, position=1))
            db.commit()
            db.refresh(form)
            return form
        except IntegrityError as error:
            db.rollback()
            # UNIQUE защищает также от совпадения кодов в параллельных запросах.
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if getattr(error.orig, "sqlstate", None) != "23505" or constraint != "forms_public_code_key":
                raise
        except Exception:
            db.rollback()
            raise


def build_form_response(db: Session, form: Form, user=None) -> dict:
    blocks = db.scalars(select(Block).where(Block.form_id == form.id).order_by(Block.position, Block.id)).all()
    result = {field: getattr(form, field) for field in FormSettings.model_fields}
    result.update({
        "id": form.id, "is_test": form.is_test, "is_ai_unchecked": form.is_ai_unchecked, "is_published": form.is_published,
        "public_code": form.public_code, "is_blocked": form.is_blocked, "block_reason": form.block_reason,
        "blocks": read_blocks(db, blocks, form.is_test),
    })
    if form.is_test:
        scale = db.scalars(select(GradingScale).where(GradingScale.form_id == form.id)
                           .order_by(GradingScale.min_percent, GradingScale.id))
        result["grading_scale"] = [{"min_percent": row.min_percent, "grade": row.grade,
                                    "message": row.message} for row in scale]
    if user is not None:
        from app.dependencies import form_role
        from app.services.form_lock import lock_info
        result.update(my_role=form_role(db, form, user), lock=lock_info(db, form, user.id))
    return result


def save_form(db: Session, form: Form, data: FormSave, admin_id=None, *, commit=True, user=None) -> dict:
    # При генерации ИИ транзакцией управляет вызывающий сервис: сначала проверка полноты, затем commit.
    try:
        # Два сохранения одной формы выполняются по очереди и не смешивают блоки.
        db.refresh(form, with_for_update=True)
        if form.is_published:
            raise PublishedFormError("Опубликованную форму нельзя редактировать")
        if user is not None:
            from app.dependencies import check_form_access
            from app.services.form_lock import acquire
            check_form_access(db, form, user)
            acquire(db, form, user.id)
        operator_ids = validate_blocks(db, data, form.is_test)
        db.execute(delete(Block).where(Block.form_id == form.id))
        db.execute(delete(GradingScale).where(GradingScale.form_id == form.id))
        for field in FormSettings.model_fields:
            setattr(form, field, getattr(data, field))
        write_blocks(db, data.blocks, form.is_test, operator_ids, form_id=form.id)
        if form.is_test:
            for row in data.grading_scale or []:
                db.add(GradingScale(form_id=form.id, min_percent=row.min_percent,
                                    grade=row.grade, message=row.message))
        db.flush()
        result = build_form_response(db, form, user)
        if admin_id is not None:
            record_action(db, admin_id, "edit_draft_form", target_form_id=form.id,
                          details=f"Форма «{form.title}», автор: {db.get(User, form.author_id).email}")
        if commit:
            db.commit()
        return result
    except Exception:
        # Включая ошибки после удаления старых блоков: весь черновик восстанавливается.
        if commit:
            db.rollback()
        raise


def delete_form(db: Session, form: Form, *, commit=True) -> None:
    try:
        db.delete(form)
        db.flush()
        if commit:
            db.commit()
    except Exception:
        db.rollback()
        raise
