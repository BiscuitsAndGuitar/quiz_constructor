from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import delete, func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.models import Attempt, Form, FormReport, ReportReason
from app.services import reports
from test_admin_content import logs
from test_admin_users import person
from test_attempts import finish, published, questions, start
from test_forms import headers, users
from test_roles import administrator
from test_schema_cleanup import migrate, normalized_schema


REASONS = [
    ('insult_hate', 'Оскорбления и ненависть'), ('violence', 'Насилие и опасные призывы'),
    ('sexual', 'Сексуальный контент'), ('fraud', 'Мошенничество и фишинг'),
    ('illegal', 'Незаконное содержание'), ('other', 'Другое'),
]


def send(client, attempt, user=None, **data):
    auth = headers(user) if user else {'X-Attempt-Key': attempt['attempt']['attempt_key']}
    return client.post(f"/attempts/{attempt['attempt']['id']}/report", headers=auth,
                       json={'reason': 'other', **data})


def test_dictionary_and_migration(client, db_session, users, administrator):
    expected = [{'code': code, 'name': name} for code, name in REASONS]
    assert client.get('/report-reasons').json() == expected
    assert list(db_session.execute(select(ReportReason.code, ReportReason.name).order_by(ReportReason.id))) == REASONS
    form = published(client, users)
    attempt = start(client, form)
    assert send(client, attempt).status_code == 201
    assert client.post(f"/admin/forms/{form['id']}/reports/dismiss", headers=headers(administrator.id)).status_code == 200
    connection = db_session.connection()
    before = normalized_schema(connection)
    assert len(before) == 27
    assert connection.scalar(text('SELECT count(*) FROM admin_action_types')) == 18
    savepoint = connection.begin_nested()
    try:
        connection.execute(text("INSERT INTO admin_actions (admin_id, action_type_id, details) SELECT :id, id, 'оставить' FROM admin_action_types WHERE code='block_form'"), {'id': administrator.id})
        migrate(connection, '0011', 'downgrade')
        assert len(normalized_schema(connection)) == 25
        assert 'form_reports' not in inspect(connection).get_table_names()
        assert 'report_reasons' not in inspect(connection).get_table_names()
        assert connection.scalar(text('SELECT count(*) FROM admin_action_types')) == 17
        assert list(connection.scalars(text('SELECT details FROM admin_actions'))) == ['оставить']
        assert connection.scalar(text('SELECT count(*) FROM attempts')) == 1
        migrate(connection, '0011', 'upgrade')
        assert normalized_schema(connection) == before
        assert connection.scalar(text('SELECT count(*) FROM admin_action_types')) == 18
        assert list(connection.execute(text('SELECT code, name FROM report_reasons ORDER BY id'))) == REASONS
        assert connection.scalar(text('SELECT count(*) FROM form_reports')) == 0
    finally:
        savepoint.rollback()


@pytest.mark.parametrize('anonymous', [False, True])
@pytest.mark.parametrize('completed', [False, True])
def test_report_ownership_success_and_privacy(client, db_session, users, anonymous, completed):
    form = published(client, users)
    user = None if anonymous else users[2]
    attempt = start(client, form, user)
    if completed:
        question = questions(attempt)[0]
        result = finish(client, attempt, [{'question_id': question['id'], 'option_ids': [question['options'][0]['id']]}], user)
        assert result.status_code == 200, result.text
    response = send(client, attempt, user, comment='  Проверить вопрос  ')
    assert response.status_code == 201, response.text
    assert set(response.json()) == {'id'}
    row = db_session.get(FormReport, response.json()['id'])
    assert (row.form_id, row.attempt_id, row.comment) == (form['id'], attempt['attempt']['id'], 'Проверить вопрос')
    assert row.is_reviewed is False and row.reviewed_by_id is None and row.reviewed_at is None
    assert row.created_at is not None
    assert set(FormReport.__table__.columns.keys()) == {
        'id', 'form_id', 'attempt_id', 'reason_id', 'comment', 'is_reviewed', 'reviewed_by_id', 'reviewed_at', 'created_at'}
    assert send(client, attempt, user).json() == {'detail': reports.DUPLICATE_REPORT}
    assert send(client, attempt, user).status_code == 409
    second = start(client, form, user)
    assert send(client, second, user).status_code == 201


@pytest.mark.parametrize('comment,stored,status', [(None, None, 201), ('', None, 201), (' \t\n ', None, 201),
    ('  ответ  ', 'ответ', 201), ('  ' + 'я' * 500 + '  ', 'я' * 500, 201), ('я' * 501, None, 422), (123, None, 422)])
def test_comment(client, db_session, users, comment, stored, status):
    attempt = start(client, published(client, users))
    response = send(client, attempt, comment=comment)
    assert response.status_code == status, response.text
    rows = list(db_session.scalars(select(FormReport)))
    if status == 201:
        assert len(rows) == 1 and rows[0].comment == stored
    else:
        assert rows == []
        assert '500' in response.json()['detail']


@pytest.mark.parametrize('body', [{}, {'reason': 'missing'}, {'reason': None}, {'reason': 12}])
def test_invalid_reason(client, db_session, users, body):
    attempt = start(client, published(client, users))
    response = client.post(f"/attempts/{attempt['attempt']['id']}/report",
        headers={'X-Attempt-Key': attempt['attempt']['attempt_key']}, json=body)
    assert response.status_code == 422
    assert 'причин' in response.json()['detail']
    assert db_session.scalar(select(func.count()).select_from(FormReport)) == 0


def test_access_and_form_state(client, db_session, users, administrator, person):
    form = published(client, users)
    attempt = start(client, form, users[2])
    url = f"/attempts/{attempt['attempt']['id']}/report"
    body = {'reason': 'other'}
    for uid in [users[0], administrator.id, person.id]:
        assert client.post(url, headers=headers(uid), json=body).status_code == 403
    assert client.post(url, json=body).status_code == 401
    anonymous = start(client, form)
    anon_url = f"/attempts/{anonymous['attempt']['id']}/report"
    assert client.post(anon_url, json=body).status_code == 401
    assert client.post(anon_url, headers={'X-Attempt-Key': 'wrong'}, json=body).status_code == 403
    assert client.post('/attempts/2147483648/report', headers=headers(users[2]), json=body).status_code == 404
    stored = db_session.get(Form, form['id'])
    stored.is_published = False
    db_session.commit()
    assert send(client, attempt, users[2]).status_code == 409
    stored.is_published = True
    stored.is_blocked = True
    db_session.commit()
    response = send(client, attempt, users[2])
    assert response.status_code == 403 and response.json() == {'detail': 'Форма недоступна'}
    assert db_session.scalar(select(func.count()).select_from(FormReport)) == 0


def test_unique_constraint_race_becomes_409(client, db_session, users, monkeypatch):
    attempt = start(client, published(client, users))
    original_flush = db_session.flush
    def duplicate_flush(*args, **kwargs):
        if any(isinstance(row, FormReport) for row in db_session.new):
            error = Exception('unique violation')
            error.diag = SimpleNamespace(constraint_name='uq_form_reports_attempt_id')
            raise IntegrityError('INSERT', {}, error)
        return original_flush(*args, **kwargs)
    monkeypatch.setattr(db_session, 'flush', duplicate_flush)
    response = send(client, attempt)
    assert response.status_code == 409 and response.json() == {'detail': reports.DUPLICATE_REPORT}
    assert db_session.scalar(select(func.count()).select_from(FormReport)) == 0


@pytest.mark.parametrize('role', ['anonymous', 'participant', 'author'])
def test_admin_access(client, users, role):
    auth = {} if role == 'anonymous' else headers(users[2] if role == 'participant' else users[0])
    for method, path in [('GET', '/admin/reports'), ('GET', '/admin/forms/1/reports'),
                         ('POST', '/admin/forms/1/reports/dismiss')]:
        assert client.request(method, path, headers=auth).status_code == (401 if role == 'anonymous' else 403)


@pytest.mark.parametrize('query', ['limit=201', 'limit=0', 'offset=-1', 'include_reviewed=abc', 'limit=abc'])
def test_list_parameters(client, administrator, query):
    assert client.get('/admin/reports?' + query, headers=headers(administrator.id)).status_code == 422


def test_groups_details_sorting_and_summary(client, db_session, users, administrator):
    auth = headers(administrator.id)
    forms = [published(client, users) for _ in range(4)]
    now = datetime(2026, 12, 18, 12)
    ids = []
    # Две формы с одинаковым числом новых жалоб: порядок решает последняя дата.
    for index, reasons in enumerate([['sexual', 'sexual', 'sexual', 'other'], ['fraud'], ['other'], ['illegal']]):
        for reason in reasons:
            response = send(client, start(client, forms[index]), reason=reason, comment='Пояснение')
            assert response.status_code == 201
            row = db_session.get(FormReport, response.json()['id'])
            row.created_at = now + timedelta(hours=index, minutes=len(ids))
            ids.append(row.id)
    # Одна рассмотренная жалоба не входит в причины и новые, но входит в total_count.
    row = db_session.get(FormReport, ids[0])
    row.is_reviewed = True
    row.reviewed_by_id = administrator.id
    row.reviewed_at = now
    db_session.commit()
    assert client.post(f"/admin/forms/{forms[3]['id']}/reports/dismiss", headers=auth).status_code == 200
    response = client.get('/admin/reports', headers=auth)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data['total'] == 3
    assert [item['form']['id'] for item in data['items']] == [forms[i]['id'] for i in [0, 2, 1]]
    first = data['items'][0]
    assert (first['unreviewed_count'], first['total_count']) == (3, 4)
    assert first['reasons'] == [{'code': 'sexual', 'name': 'Сексуальный контент', 'count': 2},
                                {'code': 'other', 'name': 'Другое', 'count': 1}]
    assert set(first['form']) == {'id', 'title', 'is_test', 'is_published', 'is_blocked', 'ai_unchecked', 'author'}
    assert first['form']['author']['id'] == users[0]
    page = client.get('/admin/reports?limit=1&offset=1', headers=auth).json()
    assert page == {'total': 3, 'items': [data['items'][1]]}
    all_items = client.get('/admin/reports?include_reviewed=true', headers=auth).json()
    assert all_items['total'] == 4 and all_items['items'][-1]['reasons'] == []
    assert all_items['items'][-1]['unreviewed_count'] == 0
    assert client.get('/admin/summary', headers=auth).json()['forms']['reported'] == 3
    details = client.get(f"/admin/forms/{forms[0]['id']}/reports", headers=auth).json()
    assert [item['id'] for item in details] == ids[3::-1]
    assert set(details[0]) == {'id', 'reason', 'comment', 'is_reviewed', 'created_at', 'reviewed_at', 'reviewed_by'}
    assert details[0]['comment'] == 'Пояснение' and details[0]['reviewed_by'] is None
    assert details[-1]['reviewed_by'] == {'id': administrator.id, 'name': administrator.name}
    assert details[-1]['reviewed_at'] == now.isoformat()
    for suffix in ['/reports', '/reports/dismiss']:
        method = 'POST' if suffix.endswith('dismiss') else 'GET'
        assert client.request(method, '/admin/forms/2147483648' + suffix, headers=auth).status_code == 404


def test_dismiss_and_block(client, db_session, users, administrator):
    form = published(client, users)
    auth = headers(administrator.id)
    base = f"/admin/forms/{form['id']}"
    first = send(client, start(client, form), comment='Секретный комментарий').json()['id']
    second = send(client, start(client, form)).json()['id']
    result = client.post(base + '/reports/dismiss', headers=auth)
    assert result.status_code == 200 and result.json() == {'id': form['id'], 'dismissed': 2}
    for id in [first, second]:
        row = db_session.get(FormReport, id)
        assert row.is_reviewed and row.reviewed_by_id == administrator.id and row.reviewed_at is not None
    reviewed_at = db_session.get(FormReport, first).reviewed_at
    assert db_session.get(Form, form['id']).is_blocked is False
    assert client.get(f"/public/forms/{form['public_code']}").status_code == 200
    actions = logs(db_session)
    assert len(actions) == 1 and actions[0][0] == 'dismiss_form_reports' and actions[0][1] == form['id']
    assert form['title'] in actions[0][3] and '2' in actions[0][3]
    assert 'Секретный комментарий' not in actions[0][3]
    assert client.post(base + '/reports/dismiss', headers=auth).status_code == 409
    assert len(logs(db_session)) == 1
    third = send(client, start(client, form)).json()['id']
    response = client.post(base + '/block', headers=auth, json={'reason': 'Нарушение'})
    assert response.status_code == 200
    assert db_session.get(FormReport, third).is_reviewed
    assert db_session.get(FormReport, third).reviewed_by_id == administrator.id
    assert db_session.get(FormReport, first).reviewed_at == reviewed_at
    assert client.get('/admin/reports', headers=auth).json() == {'total': 0, 'items': []}
    assert client.get('/admin/summary', headers=auth).json()['forms']['reported'] == 0
    assert [row[0] for row in logs(db_session)] == ['dismiss_form_reports', 'block_form']
    assert client.post(base + '/unblock', headers=auth).status_code == 200
    assert all(row.is_reviewed for row in db_session.scalars(select(FormReport)))


@pytest.mark.parametrize('admin_delete', [False, True])
def test_form_deletion_cascades(client, db_session, users, administrator, admin_delete):
    form = published(client, users)
    attempt = start(client, form)
    assert send(client, attempt).status_code == 201
    if admin_delete:
        assert client.post(f"/admin/forms/{form['id']}/block", headers=headers(administrator.id), json={'reason': 'Причина'}).status_code == 200
    path = ('/admin' if admin_delete else '') + f"/forms/{form['id']}"
    response = client.delete(path, headers=headers(administrator.id if admin_delete else users[0]))
    assert response.status_code == 204, response.text
    assert db_session.scalar(select(func.count()).select_from(FormReport)) == 0
    assert db_session.scalar(select(Attempt.id).where(Attempt.id == attempt['attempt']['id'])) is None


def test_database_constraints_and_attempt_cascade(client, db_session, users):
    form = published(client, users)
    attempt = start(client, form)
    id = send(client, attempt).json()['id']
    row = db_session.get(FormReport, id)
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(FormReport(form_id=row.form_id, attempt_id=row.attempt_id, reason_id=row.reason_id))
            db_session.flush()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.execute(delete(ReportReason).where(ReportReason.id == row.reason_id))
    db_session.execute(delete(Attempt).where(Attempt.id == row.attempt_id))
    db_session.flush()
    assert db_session.scalar(select(func.count()).select_from(FormReport)) == 0
    assert db_session.get(Form, form['id']) is not None


@pytest.mark.parametrize('action', ['dismiss', 'block'])
def test_review_and_action_rollback_together(client, db_session, users, administrator, monkeypatch, action):
    from app.services import admin_forms
    form = published(client, users)
    id = send(client, start(client, form)).json()['id']
    def fail(*args, **kwargs):
        raise RuntimeError('Ошибка журнала')
    monkeypatch.setattr(reports if action == 'dismiss' else admin_forms, 'record_action', fail)
    with pytest.raises(RuntimeError, match='Ошибка журнала'):
        if action == 'dismiss':
            reports.dismiss_reports(db_session, form['id'], administrator.id)
        else:
            admin_forms.change_form(db_session, administrator.id, form['id'], 'block_form', reason='Причина')
    assert db_session.get(FormReport, id).is_reviewed is False
    assert db_session.get(Form, form['id']).is_blocked is False
    assert logs(db_session) == []
