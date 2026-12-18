from datetime import datetime
from pathlib import Path
from uuid import uuid4
import runpy

import pytest
from sqlalchemy import select, func, text
from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.models import User, Role, Form, Attempt, LibraryBlock, Block, Image, AdminAction, AdminActionType
from app.models.role import ADMIN, AUTHOR, PARTICIPANT
from app.services import admin_users
from app.services.security import hash_password, verify_password
from app.cli import create_admin
from test_forms import headers, users, create
from test_roles import administrator
from test_attempts import published, start
from test_library import payload, post


@pytest.fixture
def person(db_session):
    user = User(email=f'person-{uuid4().hex}@example.com', name='Проверка',
                password_hash=hash_password('password123'),
                role=db_session.scalars(select(Role).where(Role.code == PARTICIPANT)).one())
    db_session.add(user)
    db_session.commit()
    return user


def log_rows(db):
    return list(db.execute(select(AdminActionType.code, AdminAction.details, AdminAction.target_user_id)
                          .join(AdminAction, AdminAction.action_type_id == AdminActionType.id).order_by(AdminAction.id)))


def test_migration_and_dictionary(db_session):
    codes = {'create_user', 'block_user', 'unblock_user', 'delete_user', 'change_user_role',
             'reset_user_password', 'block_form', 'unblock_form', 'transfer_form', 'copy_form_for_author',
             'edit_draft_form', 'delete_form', 'view_attempt_details', 'delete_library_block', 'make_library_block_private'}
    assert set(db_session.scalars(select(AdminActionType.code))) == codes | {'ai_check_form', 'approve_form_ai', 'dismiss_form_reports'}
    migration = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'alembic/versions/0004_admin_users.py'))
    connection = db_session.connection()
    savepoint = connection.begin_nested()
    try:
        with Operations.context(MigrationContext.configure(connection)):
            migration['downgrade']()
            assert connection.scalar(text("SELECT to_regclass('admin_actions')")) is None
            role_id = connection.scalar(text("SELECT id FROM roles WHERE code='participant'"))
            uid = connection.scalar(text("INSERT INTO users(email,name,password_hash,role_id) VALUES ('migration@example.com','До миграции','invalid',:role) RETURNING id"), {'role': role_id})
            migration['upgrade']()
            assert tuple(connection.execute(text('SELECT is_blocked,is_deleted FROM users WHERE id=:id'), {'id': uid}).one()) == (False, False)
            assert set(connection.scalars(text('SELECT code FROM admin_action_types'))) == codes
            assert connection.scalar(text("SELECT count(*) FROM information_schema.columns WHERE table_name='forms' AND column_name IN ('is_blocked','block_reason')")) == 2
    finally:
        savepoint.rollback()


@pytest.mark.parametrize('kind', ['anonymous', 'participant', 'author'])
def test_access_to_every_admin_user_route(client, users, kind):
    auth = {} if kind == 'anonymous' else headers(users[2] if kind == 'participant' else users[0])
    for method, path, body in [('GET', '/admin/users', None), ('GET', '/admin/users/1', None),
        ('POST', '/admin/users', {}), ('POST', '/admin/users/1/block', None),
        ('POST', '/admin/users/1/unblock', None), ('PUT', '/admin/users/1/role', {'role': 'author'}),
        ('PUT', '/admin/users/1/password', {'new_password': 'password123'}), ('DELETE', '/admin/users/1', None)]:
        response = client.request(method, path, headers=auth, json=body)
        assert response.status_code == (401 if kind == 'anonymous' else 403), (path, response.text)


def test_blocked_login_tokens_and_unblock(client, administrator, person):
    auth = headers(administrator.id)
    token = headers(person.id)
    assert client.post(f'/admin/users/{person.id}/block', headers=auth).json()['is_blocked'] is True
    login = lambda password: client.post('/auth/login', json={'email': person.email, 'password': password})
    assert login('wrong').status_code == 401
    response = login('password123')
    assert response.status_code == 403 and response.json()['detail'] == 'Аккаунт заблокирован'
    for path in ['/auth/me', '/public/forms/unknown', '/my/attempts']:
        response = client.get(path, headers=token)
        assert response.status_code == 401 and response.json()['detail'] == 'Аккаунт заблокирован'
    assert client.post(f'/admin/users/{person.id}/unblock', headers=auth).json()['is_blocked'] is False
    assert client.get('/auth/me', headers=token).status_code == 200
    assert login('password123').status_code == 200


@pytest.mark.parametrize('role', [PARTICIPANT, AUTHOR, ADMIN])
def test_own_password_change(client, db_session, person, role):
    person.role = db_session.scalars(select(Role).where(Role.code == role)).one()
    db_session.commit()
    auth = headers(person.id)
    for old, new in [('wrong', 'newpassword123'), ('password123', 'short'), ('password123', 'я' * 37), ('password123', 'a' * 73)]:
        assert client.post('/auth/change-password', headers=auth, json={'old_password': old, 'new_password': new}).status_code == 422
    response = client.post('/auth/change-password', headers=auth, json={'old_password': 'password123', 'new_password': 'новыйпароль123'})
    assert response.status_code == 204 and not response.content
    assert client.get('/auth/me', headers=auth).status_code == 200
    assert client.post('/auth/login', json={'email': person.email, 'password': 'password123'}).status_code == 401
    assert client.post('/auth/login', json={'email': person.email, 'password': 'новыйпароль123'}).status_code == 200
    assert log_rows(db_session) == []


def test_all_actions_journal_idempotence_and_actual_responses(client, db_session, administrator):
    auth = headers(administrator.id)
    email = f'created-{uuid4().hex}@example.com'
    response = client.post('/admin/users', headers=auth, json={'email': email.upper(), 'name': ' Новый ', 'password': 'password123', 'role': 'participant'})
    assert response.status_code == 201, response.text
    user = response.json()
    assert user['email'] == email and user['name'] == 'Новый'
    assert user['forms_count'] == user['attempts_count'] == 0
    url = f"/admin/users/{user['id']}"
    assert client.get(url, headers=auth).json() == user
    for _ in range(2):
        assert client.post(url + '/block', headers=auth).json()['is_blocked'] is True
    for _ in range(2):
        assert client.post(url + '/unblock', headers=auth).json()['is_blocked'] is False
    for _ in range(2):
        result = client.put(url + '/role', headers=auth, json={'role': 'author'}).json()
        assert result['role'] == 'author' and result['is_author'] is True
    token = headers(user['id'])
    response = client.put(url + '/password', headers=auth, json={'new_password': 'newpassword123'})
    assert response.status_code == 204 and not response.content
    assert client.get('/auth/me', headers=token).status_code == 200
    assert client.post('/auth/login', json={'email': email, 'password': 'newpassword123'}).status_code == 200
    response = client.delete(url, headers=auth)
    assert response.status_code == 200
    deleted = response.json()
    assert deleted['name'] == 'Удалённый пользователь'
    assert deleted['email'] == f"deleted-{user['id']}@deleted.invalid"
    assert deleted['is_blocked'] and deleted['is_deleted']
    for method, path, body in [('DELETE', url, None), ('POST', url+'/block', None), ('POST', url+'/unblock', None),
        ('PUT', url+'/role', {'role': 'participant'}), ('PUT', url+'/password', {'new_password': 'password123'})]:
        assert client.request(method, path, headers=auth, json=body).status_code == 409
    for address in [email, deleted['email']]:
        assert client.post('/auth/login', json={'email': address, 'password': 'newpassword123'}).status_code == 401
    assert client.get('/auth/me', headers=token).status_code == 401
    rows = log_rows(db_session)
    assert [row.code for row in rows] == ['create_user', 'block_user', 'unblock_user', 'change_user_role', 'reset_user_password', 'delete_user']
    assert [row.details for row in rows] == [f'{email}; роль: participant', email, email, f'{email}: participant → author', email, email]
    assert all(row.target_user_id == user['id'] for row in rows)
    assert 'password123' not in str(rows)
    assert not verify_password('anything', db_session.get(User, user['id']).password_hash)


@pytest.mark.parametrize('role', ['participant', 'author', 'admin'])
def test_create_roles_and_duplicate_email(client, db_session, administrator, role):
    auth = headers(administrator.id)
    data = {'email': f'new-{uuid4().hex}@example.com', 'name': 'Имя', 'password': 'password123', 'role': role}
    response = client.post('/admin/users', headers=auth, json=data)
    assert response.status_code == 201
    assert response.json()['is_admin'] == (role == ADMIN)
    assert response.json()['is_author'] == (role == AUTHOR)
    data['email'] = data['email'].upper()
    assert client.post('/admin/users', headers=auth, json=data).status_code == 409
    for field, value in [('password', 'short'), ('password', 'я'*37), ('name', ''), ('email', 'bad'), ('role', 'unknown')]:
        assert client.post('/admin/users', headers=auth, json={**data, field: value}).status_code == 422
    assert len(log_rows(db_session)) == 1


def test_protections_and_no_logs_on_errors(client, db_session, administrator, person, users):
    auth = headers(administrator.id)
    for suffix in ['/block', '']:
        method = 'POST' if suffix else 'DELETE'
        assert client.request(method, f'/admin/users/{administrator.id}{suffix}', headers=auth).status_code == 409
    for id in [administrator.id, person.id]:
        assert client.put(f'/admin/users/{id}/role', headers=auth, json={'role': 'admin'}).status_code == 422
    assert client.put(f'/admin/users/{administrator.id}/role', headers=auth, json={'role': 'author'}).status_code == 409
    create(client, users[0])
    assert client.put(f'/admin/users/{users[0]}/role', headers=auth, json={'role': 'participant'}).status_code == 409
    assert client.put(f'/admin/users/{users[0]}/role', headers=auth, json={'role': 'author'}).status_code == 200
    for method, path, body in [('GET', '', None), ('DELETE', '', None), ('POST', '/block', None), ('POST', '/unblock', None),
        ('PUT', '/role', {'role': 'author'}), ('PUT', '/password', {'new_password': 'password123'})]:
        assert client.request(method, '/admin/users/2147483647'+path, headers=auth, json=body).status_code == 404
    assert log_rows(db_session) == []
    with pytest.raises(admin_users.AdminUserError, match='последнего'):
        admin_users.protect_user(person.id, administrator, 1)
    admin_users.protect_user(person.id, administrator, 2)


def test_listing_filters_pagination_counts(client, db_session, administrator, users):
    marker = uuid4().hex
    role = db_session.scalars(select(Role).where(Role.code == PARTICIPANT)).one()
    records = [User(email=f'{marker}-{i}@example.com', name=f'{marker} ' + ('100%_готово' if i == 0 else '100xx'),
                    password_hash='invalid', role=role, is_blocked=i==1, is_deleted=i==2, created_at=datetime(2026, 1, 1)) for i in range(3)]
    db_session.add_all(records); db_session.commit()
    auth = headers(administrator.id)
    def listing(**params):
        response = client.get('/admin/users', headers=auth, params={'query': marker, **params})
        assert response.status_code == 200, response.text
        return response.json()
    assert listing()['total'] == 2
    assert [r['id'] for r in listing()['items']] == [records[1].id, records[0].id]
    assert listing(include_deleted=True)['total'] == 3
    assert listing(limit=1, offset=1)['items'][0]['id'] == records[0].id
    assert listing(limit=1, offset=99) == {'total': 2, 'items': []}
    assert listing(is_blocked=True)['total'] == 1
    assert listing(is_blocked=False)['total'] == 1
    assert listing(role='author')['total'] == 0
    assert listing(query=f'{marker} 100%_')['total'] == 1
    assert listing(query=f'{marker.upper()} 100%_ГОТОВО')['total'] == 1
    for params in [{'limit': 0}, {'limit': 201}, {'offset': -1}, {'role': 'wrong'}, {'is_blocked': 'wrong'}]:
        assert client.get('/admin/users', headers=auth, params=params).status_code == 422
    assert client.get('/admin/users', headers=auth, params={'limit': 200}).status_code == 200
    form = published(client, users)
    start(client, form, users[2])
    assert client.get(f'/admin/users/{users[0]}', headers=auth).json()['forms_count'] == 1
    assert client.get(f'/admin/users/{users[2]}', headers=auth).json()['attempts_count'] == 1


def test_anonymization_cascades_and_preserves_published_attempts_images(client, db_session, administrator, users):
    author = users[0]
    draft = create(client, author)
    form = published(client, users)
    attempt = start(client, form, users[2])
    own = Attempt(form_id=form['id'], user_id=author, attempt_key='test', started_at=datetime(2026, 1, 1))
    image = Image(owner_id=author, file_name='retained-test.png', content_type='image/png', size=1)
    db_session.add_all([own, image]); db_session.commit()
    own_id, image_id = own.id, image.id
    item = post(client, author, payload())
    block_id = db_session.scalar(select(Block.id).where(Block.library_block_id == item['id']))
    response = client.delete(f'/admin/users/{author}', headers=headers(administrator.id))
    assert response.status_code == 200, response.text
    assert response.json()['forms_count'] == response.json()['attempts_count'] == 1
    db_session.expire_all()
    assert db_session.get(Form, draft['id']) is None
    assert db_session.get(LibraryBlock, item['id']) is None
    assert db_session.get(Block, block_id) is None
    assert db_session.get(Form, form['id']) is not None
    assert db_session.get(Attempt, attempt['attempt']['id']) is not None
    assert db_session.get(Attempt, own_id) is not None
    assert db_session.get(Image, image_id) is not None


def test_journal_failure_rolls_back_action_and_cascades(client, db_session, administrator, users, monkeypatch):
    draft = create(client, users[0])
    def fail(*args):
        raise RuntimeError('journal unavailable')
    monkeypatch.setattr(admin_users, 'record_action', fail)
    with pytest.raises(RuntimeError):
        client.delete(f'/admin/users/{users[0]}', headers=headers(administrator.id))
    db_session.expire_all()
    assert db_session.get(Form, draft['id']) is not None
    assert db_session.get(User, users[0]).is_deleted is False
    assert log_rows(db_session) == []


def test_cli_create_admin_and_duplicate(db_session):
    email = f'cli-{uuid4().hex}@example.com'
    user = create_admin(db_session, email.upper(), ' Администратор ', 'password123')
    assert user['is_admin'] and not user['is_author']
    assert user['email'] == email and user['name'] == 'Администратор'
    assert log_rows(db_session) == []
    with pytest.raises(admin_users.AdminUserError, match='email'):
        create_admin(db_session, email, 'Другой', 'password123')
    assert log_rows(db_session) == []


def test_other_admin_can_be_blocked_and_deleted_when_one_remains(client, db_session, administrator):
    other = create_admin(db_session, f'other-{uuid4().hex}@example.com', 'Второй', 'password123')
    auth = headers(administrator.id)
    url = f"/admin/users/{other['id']}"
    assert client.post(url + '/block', headers=auth).status_code == 200
    assert client.post(url + '/block', headers=auth).status_code == 200
    assert client.delete(url, headers=auth).status_code == 200
    assert [row.code for row in log_rows(db_session)] == ['block_user', 'delete_user']
    assert client.get('/auth/me', headers=auth).status_code == 200


def test_role_roundtrip_and_invalid_reset_are_atomic(client, db_session, administrator, person):
    auth = headers(administrator.id)
    url = f'/admin/users/{person.id}'
    for role in [AUTHOR, PARTICIPANT]:
        response = client.put(url + '/role', headers=auth, json={'role': role})
        assert response.status_code == 200 and response.json()['role'] == role
    before = log_rows(db_session)
    for password in ['short', 'я' * 37]:
        response = client.put(url + '/password', headers=auth, json={'new_password': password})
        assert response.status_code == 422
        assert password not in response.text
    assert log_rows(db_session) == before
    assert client.post('/auth/login', json={'email': person.email, 'password': 'password123'}).status_code == 200
    assert client.post('/auth/change-password', json={'old_password': 'password123', 'new_password': 'newpassword123'}).status_code == 401


def test_cli_exit_codes_and_no_password_output(db_session, monkeypatch, capsys):
    from contextlib import nullcontext
    from app import cli
    email = f'console-{uuid4().hex}@example.com'
    monkeypatch.setattr('sys.argv', ['cli', 'create_admin'])
    monkeypatch.setattr(cli, 'SessionLocal', lambda: nullcontext(db_session))
    for passwords, expected in [(['password123', 'password123'], 0),
                                 (['password123', 'password123'], 1),
                                 (['password123', 'different'], 1), (['short', 'short'], 1)]:
        inputs = iter([email, 'Администратор'])
        secrets = iter(passwords)
        monkeypatch.setattr('builtins.input', lambda prompt: next(inputs))
        monkeypatch.setattr(cli, 'getpass', lambda prompt: next(secrets))
        assert cli.main() == expected
        output = capsys.readouterr().out
        assert 'password123' not in output and 'short' not in output and 'different' not in output
    assert log_rows(db_session) == []
