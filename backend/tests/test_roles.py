from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models import Role, User
from app.models.role import AUTHOR, PARTICIPANT, ADMIN
from app.services.security import hash_password
from test_auth import registration
from test_forms import users, headers
from test_attempts import published, start


def test_role_dictionary(db_session):
    roles = db_session.scalars(select(Role)).all()
    assert {role.code: role.name for role in roles} == {
        PARTICIPANT: 'Участник', AUTHOR: 'Составитель', ADMIN: 'Администратор',
    }


@pytest.mark.parametrize('is_author', [True, False])
def test_registration_cannot_assign_admin(client, db_session, registration, is_author):
    registration.update(is_author=is_author, is_admin=True, role_id=999, role=ADMIN)
    response = client.post('/auth/register', json=registration)
    assert response.status_code == 201, response.text
    result = response.json()
    assert result['is_author'] is is_author
    assert result['is_admin'] is False
    user = db_session.get(User, result['id'])
    assert user.role.code == (AUTHOR if is_author else PARTICIPANT)


@pytest.fixture
def administrator(db_session):
    user = User(email=f'admin-test-{uuid4().hex}@example.com', name='Администратор',
                password_hash=hash_password('password123'),
                role=db_session.scalars(select(Role).where(Role.code == ADMIN)).one())
    db_session.add(user)
    db_session.commit()
    return user


def test_admin_login_and_me(client, administrator):
    response = client.post('/auth/login', json={'email': administrator.email, 'password': 'password123'})
    assert response.status_code == 200
    result = response.json()
    assert result['user']['is_admin'] is True
    assert result['user']['is_author'] is False
    me = client.get('/auth/me', headers={'Authorization': f"Bearer {result['access_token']}"})
    assert me.status_code == 200
    assert me.json() == result['user']


def test_admin_cannot_use_author_endpoints(client, administrator):
    for method, path, body in [
        ('POST', '/forms', {'title': 'Запрещено', 'is_test': False}),
        ('GET', '/my/forms', None), ('GET', '/forms/1', None),
        ('PUT', '/forms/1', {'title': 'Запрещено', 'blocks': []}),
        ('DELETE', '/forms/1', None), ('POST', '/forms/1/publish', None),
        ('POST', '/forms/1/copy', None), ('GET', '/forms/1/stats', None),
        ('GET', '/forms/1/attempts', None), ('GET', '/attempts/1/details', None),
        ('GET', '/library/blocks', None), ('GET', '/library/blocks/1', None),
        ('GET', '/library/tags', None), ('POST', '/library/blocks', {}),
        ('PUT', '/library/blocks/1', {'title': 'Запрещено'}), ('DELETE', '/library/blocks/1', None),
        ('POST', '/images', None),
    ]:
        response = client.request(method, path, headers=headers(administrator.id), json=body)
        assert response.status_code == 403, (path, response.text)
        assert response.json()['detail'] == 'Доступ только для составителя'


def test_admin_cannot_use_participant_endpoints_even_with_anonymous_key(client, users, administrator):
    form = published(client, users)
    attempt = start(client, form)
    admin_headers = {**headers(administrator.id), 'X-Attempt-Key': attempt['attempt']['attempt_key']}
    for method, path, body in [
        ('POST', f"/forms/{form['id']}/attempts", None),
        ('POST', f"/attempts/{attempt['attempt']['id']}/finish", {'answers': []}),
        ('GET', f"/attempts/{attempt['attempt']['id']}/result", None),
    ]:
        response = client.request(method, path, headers=admin_headers, json=body)
        assert response.status_code == 403, response.text
        assert response.json()['detail'] == 'Составители не могут проходить формы'
    response = client.get('/my/attempts', headers=admin_headers)
    assert response.status_code == 403
    assert response.json()['detail'] == 'Доступ только для участника'


def test_migration_downgrade_admin_becomes_participant(db_session, administrator):
    from pathlib import Path
    import runpy
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import text

    migration = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'alembic/versions/0003_user_roles.py'))
    admin_id = administrator.id
    connection = db_session.connection()
    savepoint = connection.begin_nested()
    try:
        with Operations.context(MigrationContext.configure(connection)):
            migration['downgrade']()
            assert connection.scalar(text('SELECT is_author FROM users WHERE id=:id'), {'id': admin_id}) is False
            migration['upgrade']()
            assert connection.scalar(text('SELECT roles.code FROM users JOIN roles ON roles.id=users.role_id WHERE users.id=:id'),
                                     {'id': admin_id}) == PARTICIPANT
    finally:
        # DDL PostgreSQL тоже откатывается: рабочая схема и справочник остаются прежними.
        savepoint.rollback()
