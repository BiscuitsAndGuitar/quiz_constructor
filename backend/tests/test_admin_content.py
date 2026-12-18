from datetime import datetime, timedelta
from pathlib import Path
import runpy
import pytest
from sqlalchemy import select, func, text
from alembic.migration import MigrationContext
from alembic.operations import Operations
from app.models import Form, User, Attempt, AttemptAnswer, AdminAction, AdminActionType, Block, LibraryBlock
from app.services import admin_forms, admin_library, forms as forms_service
from app.services.admin_overview import summary
from test_forms import users, headers, create, draft
from test_roles import administrator
from test_attempts import published, start, finish
from test_library import post, payload


def logs(db):
    return list(db.execute(select(AdminActionType.code, AdminAction.target_form_id,
                                 AdminAction.target_user_id, AdminAction.details)
                           .join(AdminAction, AdminAction.action_type_id == AdminActionType.id)
                           .order_by(AdminAction.id)))


def test_migration_0005(db_session, users):
    form = Form(author_id=users[0], title='До миграции', public_code='migration5', is_test=False)
    db_session.add(form)
    db_session.flush()
    id = form.id
    migration = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'alembic/versions/0005_form_blocking.py'))
    connection = db_session.connection()
    savepoint = connection.begin_nested()
    try:
        with Operations.context(MigrationContext.configure(connection)):
            migration['downgrade']()
            assert connection.scalar(text("SELECT count(*) FROM information_schema.columns WHERE table_name='forms' AND column_name='is_blocked'")) == 0
            migration['upgrade']()
            assert tuple(connection.execute(text('SELECT title,is_blocked,block_reason FROM forms WHERE id=:id'), {'id': id}).one()) == ('До миграции', False, None)
    finally:
        savepoint.rollback()


@pytest.mark.parametrize('kind', ['anonymous', 'participant', 'author'])
def test_all_admin_content_routes_protected(client, users, kind):
    auth = {} if kind == 'anonymous' else headers(users[2] if kind == 'participant' else users[0])
    routes = [('GET', '/admin/forms', None), ('POST', '/admin/forms/1/block', {'reason': 'Причина'}),
              ('POST', '/admin/forms/1/unblock', None), ('POST', '/admin/forms/1/transfer', {'author_id': users[0]}),
              ('POST', '/admin/forms/1/copy-for-author', {'author_id': users[0]}), ('DELETE', '/admin/forms/1', None),
              ('GET', '/admin/library', None), ('POST', '/admin/library/1/make-private', None),
              ('DELETE', '/admin/library/1', None), ('GET', '/admin/summary', None),
              ('GET', '/admin/actions', None), ('GET', '/admin/action-types', None)]
    for method, url, body in routes:
        result = client.request(method, url, headers=auth, json=body)
        assert result.status_code == (401 if kind == 'anonymous' else 403), (url, result.text)


def test_shared_access_and_edit_logging(client, db_session, users, administrator):
    form = create(client, users[0])
    auth = headers(administrator.id)
    for suffix in ['', '/stats', '/attempts']:
        url = f'/forms/{form["id"]}{suffix}'
        assert client.get(url, headers=auth).status_code == 200
        for uid in [users[1], users[2]]:
            assert client.get(url, headers=headers(uid)).status_code == 403
    assert logs(db_session) == []
    data = draft()
    data.update(is_blocked=True, block_reason='Не принимается')
    saved = client.put(f'/forms/{form["id"]}', headers=auth, json=data)
    assert saved.status_code == 200, saved.text
    assert saved.json()['is_blocked'] is False and saved.json()['block_reason'] is None
    assert [row[0] for row in logs(db_session)] == ['edit_draft_form']
    assert logs(db_session)[0][1] == form['id']
    assert db_session.get(User, users[0]).email in logs(db_session)[0][3]
    assert client.put(f'/forms/{form["id"]}', headers=headers(users[0]), json=data).status_code == 200
    assert len(logs(db_session)) == 1
    assert client.post(f'/forms/{form["id"]}/publish', headers=headers(users[0])).status_code == 200
    assert client.put(f'/forms/{form["id"]}', headers=auth, json=data).status_code == 409
    for uid in [None, users[2]]:
        attempt = start(client, form, uid)
        url = f'/attempts/{attempt["attempt"]["id"]}/details'
        assert client.get(url, headers=auth).status_code == 200
        row = logs(db_session)[-1]
        assert row[0:3] == ('view_attempt_details', form['id'], uid)
        for forbidden in [users[1], users[2]]:
            assert client.get(url, headers=headers(forbidden)).status_code == 403
    assert len(logs(db_session)) == 3


@pytest.mark.parametrize('uid_index', [None, 2])
def test_blocked_form_lifecycle(client, db_session, users, administrator, uid_index):
    data = draft()
    data['blocks'][0]['questions'][0]['is_answer_required'] = False
    form = published(client, users, data=data)
    uid = users[uid_index] if uid_index is not None else None
    completed = start(client, form, uid)
    assert finish(client, completed, [], uid).status_code == 200
    pending = start(client, form, uid)
    auth = headers(administrator.id)
    url = f'/admin/forms/{form["id"]}'
    assert client.post(url + '/block', headers=auth, json={'reason': '  Причина  '}).json() == {
        'id': form['id'], 'is_blocked': True, 'block_reason': 'Причина'}
    assert client.post(url + '/block', headers=auth, json={'reason': 'Другая'}).status_code == 409
    for response in [client.get(f'/public/forms/{form["public_code"]}'),
                     client.post(f'/forms/{form["id"]}/attempts', headers=headers(uid) if uid else {}),
                     finish(client, pending, [], uid)]:
        assert response.status_code == 403 and response.json()['detail'] == 'Форма недоступна'
    db_session.expire_all()
    assert db_session.get(Attempt, pending['attempt']['id']).finished_at is None
    assert db_session.scalar(select(func.count(AttemptAnswer.id)).where(AttemptAnswer.attempt_id == pending['attempt']['id'])) == 0
    assert client.post(f'/attempts/{pending["attempt"]["id"]}/finish', json={'answers': []}).status_code == 401
    assert finish(client, completed, [], uid).status_code == 403
    completed_auth = headers(uid) if uid else {'X-Attempt-Key': completed['attempt']['attempt_key']}
    assert client.get(f'/attempts/{completed["attempt"]["id"]}/result', headers=completed_auth).status_code == 200
    assert client.get(f'/forms/{form["id"]}/stats', headers=headers(users[0])).status_code == 200
    assert client.get(f'/forms/{form["id"]}', headers=headers(users[0])).json()['block_reason'] == 'Причина'
    assert client.get('/my/forms', headers=headers(users[0])).json()[0]['is_blocked'] is True
    copied = client.post(f'/forms/{form["id"]}/copy', headers=headers(users[0]))
    assert copied.status_code == 201
    copy_data = client.get(f'/forms/{copied.json()["id"]}', headers=headers(users[0])).json()
    assert copy_data['is_blocked'] is False and copy_data['block_reason'] is None
    assert client.post(url + '/unblock', headers=auth).json()['block_reason'] is None
    assert client.post(url + '/unblock', headers=auth).status_code == 200
    assert [row[0] for row in logs(db_session)] == ['block_form', 'unblock_form']
    assert finish(client, pending, [], uid).status_code == 200
    assert client.get(f'/public/forms/{form["public_code"]}').status_code == 200
    start(client, form, uid)
    assert client.post(url + '/block', headers=auth, json={'reason': 'Причина'}).status_code == 200
    denied = client.delete(f'/forms/{form["id"]}', headers=headers(users[0]))
    assert denied.status_code == 403
    assert denied.json() == {'detail': 'Заблокированную форму нельзя удалить'}
    db_session.expire_all()
    assert db_session.get(Form, form['id']) is not None
    assert db_session.get(Attempt, completed['attempt']['id']) is not None
    assert db_session.get(Attempt, pending['attempt']['id']) is not None
    foreign = client.delete(f'/forms/{form["id"]}', headers=headers(users[1]))
    assert foreign.status_code == 403 and foreign.json()['detail'] == 'Нет доступа к чужой форме'
    assert client.delete('/forms/2147483647', headers=headers(users[0])).status_code == 404
    assert client.post(url + '/unblock', headers=auth).status_code == 200
    assert client.delete(f'/forms/{form["id"]}', headers=headers(users[0])).status_code == 204
    db_session.expire_all()
    assert db_session.get(Form, form['id']) is None
    assert db_session.get(Attempt, completed['attempt']['id']) is None



def test_form_rules_transfer_copy_delete(client, db_session, users, administrator):
    form = create(client, users[0])
    auth = headers(administrator.id)
    url = f'/admin/forms/{form["id"]}'
    assert client.post(url + '/block', headers=auth, json={'reason': 'Причина'}).status_code == 409
    for reason in ['', '  ', 'я' * 1001, None]:
        assert client.post(url + '/block', headers=auth, json={'reason': reason}).status_code == 422
    assert client.post(url + '/block', headers=auth, json={}).status_code == 422
    for recipient, status in [(users[2], 422), (administrator.id, 422), (2147483648, 404)]:
        for action in ['transfer', 'copy-for-author']:
            assert client.post(url + '/' + action, headers=auth, json={'author_id': recipient}).status_code == status
    target = db_session.get(User, users[1])
    for flag in ['is_blocked', 'is_deleted']:
        setattr(target, flag, True)
        db_session.commit()
        for action in ['transfer', 'copy-for-author']:
            assert client.post(url + '/' + action, headers=auth, json={'author_id': target.id}).status_code == 422
        setattr(target, flag, False)
        db_session.commit()
    assert client.post(url + '/transfer', headers=auth, json={'author_id': users[0]}).status_code == 200
    assert logs(db_session) == []
    assert client.put(f'/forms/{form["id"]}', headers=headers(users[0]), json=draft()).status_code == 200
    transferred = client.post(url + '/transfer', headers=auth, json={'author_id': users[1]})
    assert transferred.status_code == 200 and transferred.json()['author']['id'] == users[1]
    assert client.get(f'/forms/{form["id"]}', headers=headers(users[0])).status_code == 403
    assert client.post(f'/forms/{form["id"]}/publish', headers=headers(users[1])).status_code == 200
    started = start(client, form)
    assert client.post(url + '/block', headers=auth, json={'reason': 'Причина'}).status_code == 200
    copied = client.post(url + '/copy-for-author', headers=auth, json={'author_id': users[0]})
    assert copied.status_code == 201, copied.text
    result = client.get(f'/forms/{copied.json()["id"]}', headers=headers(users[0])).json()
    assert result['is_blocked'] is False and result['is_published'] is False
    assert result['block_reason'] is None and len(result['blocks'][0]['questions']) == 2
    assert client.delete(url, headers=auth).status_code == 204
    db_session.expire_all()
    assert db_session.get(Form, form['id']) is None
    assert db_session.get(Attempt, started['attempt']['id']) is None
    records = logs(db_session)
    assert [row[0] for row in records] == ['transfer_form', 'block_form', 'copy_form_for_author', 'delete_form']
    assert all(row[1] is None for row in records)
    assert records[0][2] == users[1] and records[2][2] == users[0]
    assert 'Прохождений: 1' in records[-1][3]
    assert client.delete(url, headers=auth).status_code == 404


def test_library_admin(client, db_session, users, administrator):
    auth = headers(administrator.id)
    data = payload()
    data.update(title='Точный%_блок', description='Описание ПОИСКА', is_public=True)
    first = post(client, users[0], data)
    second = post(client, users[1])
    assert client.get(f'/library/blocks/{second["id"]}', headers=auth).status_code == 200
    for params, count in [({}, 2), ({'query': '%_'}, 1), ({'query': 'поиска'}, 1),
                          ({'query': 'АЛГЕБРА'}, 2), ({'owner_id': users[1]}, 1),
                          ({'is_public': True}, 1), ({'is_test': True}, 0)]:
        response = client.get('/admin/library', headers=auth, params=params)
        assert response.status_code == 200, response.text
        assert response.json()['total'] == count
    items = client.get('/admin/library', headers=auth).json()['items']
    assert [item['id'] for item in items] == [second['id'], first['id']]
    assert items[0]['questions_count'] == 2
    assert items[0]['owner']['is_deleted'] is False
    assert len(client.get('/admin/library?limit=1&offset=1', headers=auth).json()['items']) == 1
    for _ in range(2):
        result = client.post(f'/admin/library/{first["id"]}/make-private', headers=auth)
        assert result.status_code == 200 and result.json()['is_public'] is False
    block_id = db_session.scalar(select(Block.id).where(Block.library_block_id == first['id']))
    assert client.delete(f'/admin/library/{first["id"]}', headers=auth).status_code == 204
    db_session.expire_all()
    assert db_session.get(Block, block_id) is None
    assert [row[0] for row in logs(db_session)] == ['make_library_block_private', 'delete_library_block']


def test_forms_list_filters(client, users, administrator, db_session):
    auth = headers(administrator.id)
    first = create(client, users[0], title='Точный%_опрос')
    second = create(client, users[1], True, title='ТЕСТ')
    for params, expected in [({}, 2), ({'query': '%_'}, 1), ({'query': 'тест'}, 1),
                            ({'query': first['public_code'].upper()}, 1), ({'author_id': users[0]}, 1),
                            ({'is_test': True}, 1), ({'is_published': True}, 0), ({'is_blocked': True}, 0)]:
        result = client.get('/admin/forms', headers=auth, params=params)
        assert result.status_code == 200 and result.json()['total'] == expected
    timestamp = datetime(2026, 1, 1)
    for id in [first['id'], second['id']]:
        db_session.get(Form, id).created_at = timestamp
    db_session.commit()
    result = client.get('/admin/forms?limit=1&offset=1', headers=auth).json()
    assert result['total'] == 2 and result['items'][0]['id'] == first['id']
    assert result['items'][0]['attempts_count'] == 0


def test_summary_and_journal(client, db_session, users, administrator):
    auth = headers(administrator.id)
    form = published(client, users)
    create(client, users[1], True)
    post(client, users[0])
    old = start(client, form)
    new = start(client, form, users[2])
    now = datetime(2026, 12, 3, 12)
    db_session.get(Attempt, old['attempt']['id']).started_at = now - timedelta(days=8)
    recent = db_session.get(Attempt, new['attempt']['id'])
    recent.started_at = now - timedelta(days=7)
    recent.finished_at = now
    db_session.get(User, users[1]).is_deleted = True
    db_session.get(User, users[1]).is_blocked = True
    db_session.get(User, users[2]).is_blocked = True
    db_session.commit()
    assert client.post(f'/admin/forms/{form["id"]}/block', headers=auth, json={'reason': 'Причина'}).status_code == 200
    result = summary(db_session, now)
    assert result == {'users': {'participants': 1, 'authors': 1, 'admins': 1, 'blocked': 1, 'deleted': 1},
        'forms': {'surveys': 1, 'tests': 1, 'drafts': 1, 'published': 1, 'blocked': 1, 'ai_unchecked': 0, 'reported': 0},
        'attempts': {'total': 2, 'finished': 1, 'last_7_days': 1}, 'library_blocks': 1}
    assert client.get('/admin/summary', headers=auth).status_code == 200
    assert client.get(f'/attempts/{new["attempt"]["id"]}/details', headers=auth).status_code == 200
    actions = client.get('/admin/actions', headers=auth).json()
    assert actions['total'] == 2 and actions['items'][0]['action']['code'] == 'view_attempt_details'
    for params in [{'action': 'block_form'}, {'target_user_id': users[2]}]:
        assert client.get('/admin/actions', headers=auth, params=params).json()['total'] == 1
    assert client.get('/admin/actions', headers=auth, params={'admin_id': administrator.id, 'target_form_id': form['id']}).json()['total'] == 2
    assert client.get('/admin/actions?limit=1&offset=1', headers=auth).json()['items'][0]['action']['code'] == 'block_form'
    assert client.get('/admin/actions?action=unknown', headers=auth).status_code == 422
    types = client.get('/admin/action-types', headers=auth).json()
    assert [item['code'] for item in types] == list(db_session.scalars(select(AdminActionType.code).order_by(AdminActionType.id)))
    for method in ['POST', 'PUT', 'DELETE']:
        for url in ['/admin/actions', '/admin/actions/1', '/admin/action-types']:
            assert client.request(method, url, headers=auth, json={}).status_code in {404, 405}
    for url in ['/admin/forms', '/admin/library', '/admin/actions']:
        for query in ['limit=201', 'limit=0', 'offset=-1', 'limit=abc']:
            assert client.get(url + '?' + query, headers=auth).status_code == 422


@pytest.mark.parametrize('operation', ['transfer', 'copy', 'delete', 'block', 'library', 'save'])
def test_action_failure_rolls_back(client, db_session, users, administrator, monkeypatch, operation):
    form = published(client, users)
    library = post(client, users[0])
    draft_form = create(client, users[0])
    def fail(*args, **kwargs):
        raise RuntimeError('Ошибка журнала')
    module = admin_library if operation == 'library' else forms_service if operation == 'save' else admin_forms
    monkeypatch.setattr(module, 'record_action', fail)
    auth = headers(administrator.id)
    with pytest.raises(RuntimeError, match='Ошибка журнала'):
        if operation == 'save':
            client.put(f'/forms/{draft_form["id"]}', headers=auth, json=draft())
        elif operation == 'library':
            client.delete(f'/admin/library/{library["id"]}', headers=auth)
        elif operation == 'delete':
            client.delete(f'/admin/forms/{form["id"]}', headers=auth)
        else:
            action, body = {'transfer': ('transfer', {'author_id': users[1]}),
                            'copy': ('copy-for-author', {'author_id': users[1]}),
                            'block': ('block', {'reason': 'Причина'})}[operation]
            client.post(f'/admin/forms/{form["id"]}/{action}', headers=auth, json=body)
    db_session.expire_all()
    assert db_session.get(Form, form['id']).author_id == users[0]
    assert db_session.get(Form, form['id']).is_blocked is False
    assert db_session.get(Form, draft_form['id']).title == 'Новая форма'
    assert db_session.get(LibraryBlock, library['id']) is not None
    assert db_session.scalar(select(func.count(Form.id))) == 2
    assert logs(db_session) == []


def test_block_preserves_auth_errors_and_transfer_published(client, db_session, users, administrator):
    data = draft()
    data['requires_login'] = True
    form = published(client, users, data=data)
    attempt = start(client, form, users[2])
    auth = headers(administrator.id)
    assert client.post(f'/admin/forms/{form["id"]}/block', headers=auth, json={'reason': 'Причина'}).status_code == 200
    assert client.post(f'/forms/{form["id"]}/attempts').status_code == 401
    assert client.get(f'/public/forms/{form["public_code"]}', headers={'Authorization': 'Bearer bad'}).status_code == 401
    assert client.get('/public/forms/missing').status_code == 404
    assert client.post('/forms/2147483648/attempts').status_code == 404
    assert client.post(f'/admin/forms/{form["id"]}/transfer', headers=auth, json={'author_id': users[1]}).status_code == 200
    db_session.expire_all()
    assert db_session.get(Attempt, attempt['attempt']['id']).form_id == form['id']
    assert db_session.get(Form, form['id']).is_published is True
    assert db_session.get(Form, form['id']).is_blocked is True
    assert client.get(f'/forms/{form["id"]}/attempts', headers=headers(users[1])).json()[0]['attempt_id'] == attempt['attempt']['id']
    for action in ['block', 'unblock', 'transfer', 'copy-for-author']:
        assert client.post(f'/admin/forms/2147483648/{action}', headers=auth,
                           json={'reason': 'Причина', 'author_id': users[1]}).status_code == 404
    assert client.post('/admin/library/2147483648/make-private', headers=auth).status_code == 404
    assert client.delete('/admin/library/2147483648', headers=auth).status_code == 404


@pytest.mark.parametrize('kind', ['form', 'library'])
def test_delete_and_log_rollback_at_commit(client, db_session, users, administrator, monkeypatch, kind):
    form = published(client, users)
    attempt = start(client, form)
    library = post(client, users[0])
    sample_id = db_session.scalar(select(Block.id).where(Block.library_block_id == library['id']))
    def fail():
        raise RuntimeError('Не удалось завершить транзакцию')
    monkeypatch.setattr(db_session, 'commit', fail)
    url = f'/admin/forms/{form["id"]}' if kind == 'form' else f'/admin/library/{library["id"]}'
    with pytest.raises(RuntimeError):
        client.delete(url, headers=headers(administrator.id))
    db_session.expire_all()
    assert db_session.get(Form, form['id']) is not None
    assert db_session.get(Attempt, attempt['attempt']['id']) is not None
    assert db_session.get(Block, sample_id) is not None
    assert logs(db_session) == []


def test_journal_stable_order_and_filters(client, db_session, users, administrator):
    auth = headers(administrator.id)
    form = published(client, users)
    url = f'/admin/forms/{form["id"]}'
    client.post(url + '/block', headers=auth, json={'reason': 'Причина'})
    client.post(url + '/unblock', headers=auth)
    records = db_session.scalars(select(AdminAction).order_by(AdminAction.id)).all()
    for row in records:
        row.created_at = datetime(2026, 1, 1)
    db_session.commit()
    response = client.get('/admin/actions', headers=auth).json()
    assert [item['id'] for item in response['items']] == [row.id for row in reversed(records)]
    for params in [{'admin_id': users[0]}, {'target_form_id': 2147483647}, {'target_user_id': users[2]}]:
        assert client.get('/admin/actions', headers=auth, params=params).json() == {'total': 0, 'items': []}
