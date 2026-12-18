from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.models import Form, FormReport, ReportReason, User
from app.services.admin_actions import record_action


DUPLICATE_REPORT = 'Вы уже отправили жалобу на эту форму'


class ReportError(Exception):
    def __init__(self, status, detail):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def report_reasons(db):
    return [{'code': row.code, 'name': row.name}
            for row in db.scalars(select(ReportReason).order_by(ReportReason.id))]


def get_form(db, form_id, *, lock=False):
    if not 1 <= form_id <= 2147483647:
        raise ReportError(404, 'Форма не найдена')
    statement = select(Form).where(Form.id == form_id)
    if lock:
        statement = statement.with_for_update()
    form = db.scalar(statement.execution_options(populate_existing=True))
    if form is None:
        raise ReportError(404, 'Форма не найдена')
    return form


def create_report(db, attempt, data):
    try:
        # Блокировка формы не позволяет добавить новую жалобу одновременно с её рассмотрением.
        form = get_form(db, attempt.form_id, lock=True)
        if not form.is_published:
            raise ReportError(409, 'Форма не опубликована')
        if form.is_blocked:
            raise ReportError(403, 'Форма недоступна')
        if db.scalar(select(FormReport.id).where(FormReport.attempt_id == attempt.id)) is not None:
            raise ReportError(409, DUPLICATE_REPORT)
        reason_id = db.scalar(select(ReportReason.id).where(ReportReason.code == data.reason))
        if reason_id is None:
            raise ReportError(422, 'Неизвестная причина жалобы')
        report = FormReport(form_id=form.id, attempt_id=attempt.id, reason_id=reason_id, comment=data.comment)
        db.add(report)
        db.flush()
        result = {'id': report.id}
        db.commit()
        return result
    except IntegrityError as error:
        db.rollback()
        # Обрабатываем именно повтор попытки, не скрывая другие ошибки целостности.
        if getattr(getattr(error.orig, 'diag', None), 'constraint_name', None) == 'uq_form_reports_attempt_id':
            raise ReportError(409, DUPLICATE_REPORT) from error
        raise
    except Exception:
        db.rollback()
        raise


def list_reports(db, *, include_reviewed=False, limit=50, offset=0):
    counts = select(
        FormReport.form_id,
        func.count().label('total_count'),
        func.count().filter(FormReport.is_reviewed.is_(False)).label('unreviewed_count'),
        func.max(FormReport.created_at).label('last_report_at'),
    ).group_by(FormReport.form_id).subquery()
    statement = (select(Form, User, counts.c.total_count, counts.c.unreviewed_count, counts.c.last_report_at)
                 .join(counts, counts.c.form_id == Form.id).join(User, User.id == Form.author_id))
    if not include_reviewed:
        statement = statement.where(counts.c.unreviewed_count > 0)
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    rows = db.execute(statement.order_by(counts.c.unreviewed_count.desc(), counts.c.last_report_at.desc(), Form.id.desc())
                      .limit(limit).offset(offset)).all()
    reasons_by_form = {}
    if rows:
        reasons = db.execute(select(FormReport.form_id, ReportReason.code, ReportReason.name, func.count().label('count'))
            .join(ReportReason, ReportReason.id == FormReport.reason_id)
            .where(FormReport.form_id.in_([row[0].id for row in rows]), FormReport.is_reviewed.is_(False))
            .group_by(FormReport.form_id, ReportReason.id)
            .order_by(func.count().desc(), ReportReason.id))
        for form_id, code, name, count in reasons:
            reasons_by_form.setdefault(form_id, []).append({'code': code, 'name': name, 'count': count})
    items = []
    for form, author, total_count, unreviewed_count, last_report_at in rows:
        form_data = {key: getattr(form, key) for key in ('id', 'title', 'is_test', 'is_published', 'is_blocked', 'ai_unchecked')}
        form_data['author'] = {key: getattr(author, key) for key in ('id', 'name', 'email', 'is_deleted')}
        items.append({'form': form_data, 'total_count': total_count, 'unreviewed_count': unreviewed_count,
                      'last_report_at': last_report_at, 'reasons': reasons_by_form.get(form.id, [])})
    return {'total': total, 'items': items}


def form_reports(db, form_id):
    get_form(db, form_id)
    rows = db.execute(select(FormReport, ReportReason, User)
        .join(ReportReason, ReportReason.id == FormReport.reason_id)
        .outerjoin(User, User.id == FormReport.reviewed_by_id)
        .where(FormReport.form_id == form_id).order_by(FormReport.created_at.desc(), FormReport.id.desc()))
    return [{'id': row.id, 'reason': {'code': reason.code, 'name': reason.name}, 'comment': row.comment,
             'is_reviewed': row.is_reviewed, 'created_at': row.created_at, 'reviewed_at': row.reviewed_at,
             'reviewed_by': {'id': reviewer.id, 'name': reviewer.name} if reviewer else None}
            for row, reason, reviewer in rows]


def mark_reviewed(db, form_id, admin_id):
    # Транзакцией управляет вызывающая функция: отметки и блокировка/журнал сохраняются вместе.
    result = db.execute(update(FormReport).where(FormReport.form_id == form_id, FormReport.is_reviewed.is_(False))
        .values(is_reviewed=True, reviewed_by_id=admin_id, reviewed_at=datetime.now(timezone.utc).replace(tzinfo=None)))
    return result.rowcount


def dismiss_reports(db, form_id, admin_id):
    try:
        form = get_form(db, form_id, lock=True)
        count = mark_reviewed(db, form.id, admin_id)
        if count == 0:
            raise ReportError(409, 'Нерассмотренных жалоб нет')
        record_action(db, admin_id, 'dismiss_form_reports', target_form_id=form.id,
                      details=f'Форма «{form.title}». Отклонено жалоб: {count}')
        db.commit()
        return {'id': form_id, 'dismissed': count}
    except Exception:
        db.rollback()
        raise
