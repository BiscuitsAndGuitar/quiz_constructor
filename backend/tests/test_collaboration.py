from datetime import timedelta
from pathlib import Path
import runpy
import pytest
from sqlalchemy import select, text
from alembic.migration import MigrationContext
from alembic.operations import Operations
from app.models import Form, FormCoauthor, FormInvite, AdminAction, AdminActionType, User
from app.services.form_lock import now_utc
from app.services import admin_users, admin_forms
from test_forms import users, headers, create, draft
from test_roles import administrator


def add_coauthor(client, owner, coauthor, form_id):
    link = client.post(f'/forms/{form_id}/invite-link', headers=headers(owner))
    assert link.status_code == 200, link.text
    code = link.json()['code']
    response = client.post(f'/invites/{code}/accept', headers=headers(coauthor))
    assert response.status_code == 200, response.text
    return code


def test_invites_and_roles(client, db_session, users, administrator):
    owner, coauthor, participant = users
    id = create(client, owner)['id']; base = f'/forms/{id}'
    assert client.post(base+'/lock', headers=headers(coauthor)).status_code == 403
    assert client.post(base+'/lock', headers=headers(participant)).status_code == 403
    code = add_coauthor(client, owner, coauthor, id)
    for user in [owner, coauthor]:
        assert client.post(f'/invites/{code}/accept', headers=headers(user)).status_code == 409
    assert client.get(f'/invites/{code}', headers=headers(coauthor)).json()['form_title'] == 'Новая форма'
    assert client.post(f'/invites/{code}/accept', headers=headers(participant)).status_code == 403
    assert client.post(f'/invites/{code}/accept').status_code == 401
    assert client.get('/invites/missing', headers=headers(coauthor)).status_code == 404
    for user, role in [(owner,'owner'), (coauthor,'coauthor'), (administrator.id,'admin')]:
        assert client.get(base, headers=headers(user)).json()['my_role'] == role
        data = client.get(base+'/coauthors', headers=headers(user)).json()
        assert len(data['coauthors']) == 1
        assert bool(data['invite']) == (role != 'coauthor')
    listing = client.get('/my/forms', headers=headers(coauthor)).json()
    assert listing[0]['my_role'] == 'coauthor' and listing[0]['owner']['id'] == owner
    assert listing[0]['lock']['locked_by'] is None
    assert client.delete(base, headers=headers(coauthor)).status_code == 403
    assert client.post(base+'/invite-link', headers=headers(coauthor)).status_code == 403
    for path in ['/stats', '/attempts']:
        assert client.get(base+path, headers=headers(coauthor)).status_code == 200
    copy = client.post(base+'/copy', headers=headers(coauthor))
    assert copy.status_code == 201
    copied = db_session.get(Form, copy.json()['id'])
    assert copied.author_id == coauthor and copied.locked_by_user_id is None
    assert db_session.get(FormCoauthor, (copied.id, coauthor)) is None
    assert db_session.scalar(select(FormInvite).where(FormInvite.form_id == copied.id)) is None
    new = client.post(base+'/invite-link', headers=headers(owner)).json()['code']
    assert new != code
    assert client.get(f'/invites/{code}', headers=headers(coauthor)).status_code == 404
    invite = db_session.scalar(select(FormInvite).where(FormInvite.code == new))
    invite.expires_at = now_utc()-timedelta(seconds=1); db_session.commit()
    assert client.get(f'/invites/{new}', headers=headers(coauthor)).status_code == 404
    assert client.delete(base+'/invite-link', headers=headers(owner)).status_code == 204
    assert client.delete(base+'/invite-link', headers=headers(owner)).status_code == 404


def test_locks_save_force_and_publish(client, db_session, users, administrator):
    owner, coauthor, _ = users
    id = create(client, owner)['id']; base = f'/forms/{id}'
    add_coauthor(client, owner, coauthor, id)
    first = client.post(base+'/lock', headers=headers(owner)).json()
    second = client.post(base+'/lock', headers=headers(coauthor))
    assert second.status_code == 409
    assert second.json()['locked_by']['id'] == owner and second.json()['expires_at'] == first['expires_at']
    renewed = client.post(base+'/lock', headers=headers(owner)).json()
    assert renewed['expires_at'] >= first['expires_at']
    assert client.delete(base+'/lock', headers=headers(coauthor)).json() == {'released':False}
    before = client.get(base, headers=headers(owner)).json()
    assert client.put(base, headers=headers(coauthor), json=draft()).status_code == 409
    assert client.get(base, headers=headers(owner)).json() == before
    assert client.post(base+'/publish', headers=headers(coauthor)).status_code == 409
    assert client.post(base+'/lock/force-release', headers=headers(coauthor)).status_code == 403
    assert client.post(base+'/lock/force-release', headers=headers(administrator.id)).json()['released']
    action = db_session.scalar(select(AdminAction).join(AdminActionType).where(AdminActionType.code == 'release_form_lock'))
    assert db_session.get(User,owner).name in action.details
    # После освобождения свободная форма снова занимается сохранением.
    saved = client.put(base, headers=headers(coauthor), json=draft())
    assert saved.status_code == 200, saved.text
    assert saved.json()['lock']['is_mine']
    assert client.post(base+'/lock/force-release', headers=headers(owner)).json()['released']
    assert client.post(base+'/lock', headers=headers(owner)).status_code == 200
    assert client.put(base, headers=headers(coauthor), json=draft()).status_code == 409
    form = db_session.get(Form,id); form.lock_expires_at=now_utc()-timedelta(seconds=1);db_session.commit()
    assert client.put(base, headers=headers(owner), json=draft()).status_code == 200
    assert client.delete(base+'/lock', headers=headers(owner)).json()['released']
    assert not client.delete(base+'/lock', headers=headers(owner)).json()['released']
    assert client.post(base+'/lock', headers=headers(coauthor)).status_code == 200
    assert client.post(base+'/publish', headers=headers(coauthor)).status_code == 200
    db_session.refresh(form)
    assert form.locked_by_user_id is None and form.lock_expires_at is None
    assert client.post(base+'/lock', headers=headers(owner)).status_code == 409
    assert client.get(base, headers=headers(owner)).json()['lock']['locked_by'] is None
    public = client.get('/public/forms/'+form.public_code).json()
    assert not {'my_role','lock','owner','coauthors'} & public.keys()
    started = client.post(base+'/attempts').json()
    assert not {'my_role','lock','owner','coauthors'} & started['form'].keys()
    assert client.get(f"/attempts/{started['attempt']['id']}/details",headers=headers(coauthor)).status_code == 200


def test_remove_and_cascade(client, db_session, users):
    owner, coauthor, other = users
    id=create(client,owner)['id'];base=f'/forms/{id}'
    add_coauthor(client,owner,coauthor,id)
    assert client.delete(base+f'/coauthors/{coauthor}',headers=headers(other)).status_code == 403
    assert client.delete(base+f'/coauthors/{owner}',headers=headers(coauthor)).status_code == 403
    client.post(base+'/lock',headers=headers(coauthor))
    assert client.delete(base+f'/coauthors/{coauthor}',headers=headers(coauthor)).status_code == 204
    assert client.get(base,headers=headers(owner)).json()['lock']['locked_by'] is None
    add_coauthor(client,owner,coauthor,id)
    assert client.delete(base+f'/coauthors/{coauthor}',headers=headers(owner)).status_code == 204
    add_coauthor(client,owner,coauthor,id)
    assert client.delete(base,headers=headers(owner)).status_code == 204
    assert db_session.get(FormCoauthor,(id,coauthor)) is None
    assert db_session.scalar(select(FormInvite).where(FormInvite.form_id == id)) is None


@pytest.mark.parametrize('action',['delete_user','change_user_role'])
def test_user_cleanup(client,db_session,users,administrator,action):
    owner,coauthor,_=users
    id=create(client,owner)['id'];add_coauthor(client,owner,coauthor,id)
    client.post(f'/forms/{id}/lock',headers=headers(coauthor))
    # Приглашение могло остаться после передачи формы новому владельцу.
    invite=db_session.scalar(select(FormInvite).where(FormInvite.form_id==id))
    invite.created_by_id=coauthor;db_session.commit()
    admin_users.change_user(db_session,administrator.id,coauthor,action,'participant' if action=='change_user_role' else None)
    assert db_session.get(FormCoauthor,(id,coauthor)) is None
    assert db_session.get(Form,id).locked_by_user_id is None
    assert db_session.scalar(select(FormInvite).where(FormInvite.created_by_id==coauthor)) is None
    assert db_session.get(User,coauthor) is not None


def test_transfer(client,db_session,users,administrator):
    owner,coauthor,_=users
    id=create(client,owner)['id'];add_coauthor(client,owner,coauthor,id)
    client.post(f'/forms/{id}/lock',headers=headers(coauthor))
    admin_forms.change_form(db_session,administrator.id,id,'transfer_form',author_id=coauthor)
    assert db_session.get(FormCoauthor,(id,coauthor)) is None
    assert db_session.get(Form,id).locked_by_user_id is None
    assert client.get(f'/forms/{id}',headers=headers(owner)).status_code == 403


def test_migration(db_session):
    migration=runpy.run_path(str(Path(__file__).resolve().parents[1]/'alembic/versions/0009_form_collaboration.py'))
    connection=db_session.connection();savepoint=connection.begin_nested()
    try:
        with Operations.context(MigrationContext.configure(connection)):
            migration['downgrade']()
            assert connection.scalar(text("SELECT to_regclass('form_invites')")) is None
            assert connection.scalar(text("SELECT count(*) FROM admin_action_types WHERE code='release_form_lock'")) == 0
            migration['upgrade']()
            assert connection.scalar(text("SELECT to_regclass('form_coauthors')")) is not None
            assert connection.scalar(text("SELECT count(*) FROM admin_action_types")) == 18
    finally: savepoint.rollback()


def test_expired_locks_and_admin_save(client, db_session, users, administrator):
    owner, coauthor, outsider = users
    id=create(client,owner)['id'];base=f'/forms/{id}'
    add_coauthor(client,owner,coauthor,id)
    assert client.post(base+'/lock/force-release',headers=headers(outsider)).status_code==403
    assert client.post(base+'/lock',headers=headers(administrator.id)).status_code==200
    assert client.put(base,headers=headers(owner),json=draft()).status_code==409
    assert client.put(base,headers=headers(administrator.id),json=draft()).status_code==200
    form=db_session.get(Form,id)
    form.lock_expires_at=now_utc()-timedelta(seconds=1);db_session.commit()
    assert client.get(base,headers=headers(owner)).json()['lock']=={'locked_by':None,'is_mine':False,'expires_at':None}
    assert client.post(base+'/lock',headers=headers(coauthor)).status_code==200
    assert client.put(base,headers=headers(administrator.id),json=draft()).status_code==409
    assert client.post(base+'/lock/force-release',headers=headers(owner)).json()['released']
    assert client.post(base+'/lock/force-release',headers=headers(owner)).json()=={'released':False}
    before=client.get(base,headers=headers(owner)).json()
    invalid=draft();invalid['blocks'][0]['questions'][0]['type']='missing'
    assert client.put(base,headers=headers(owner),json=invalid).status_code==422
    assert client.get(base,headers=headers(owner)).json()==before


def test_migration_removes_its_journal(client,db_session,users,administrator):
    id=create(client,users[0])['id']
    client.post(f'/forms/{id}/lock',headers=headers(users[0]))
    client.post(f'/forms/{id}/lock/force-release',headers=headers(administrator.id))
    migration=runpy.run_path(str(Path(__file__).resolve().parents[1]/'alembic/versions/0009_form_collaboration.py'))
    connection=db_session.connection();savepoint=connection.begin_nested()
    try:
        with Operations.context(MigrationContext.configure(connection)):
            action_id=connection.scalar(text("SELECT id FROM admin_action_types WHERE code='release_form_lock'"))
            assert connection.scalar(text('SELECT count(*) FROM admin_actions WHERE action_type_id=:id'),{'id':action_id})==1
            migration['downgrade']()
            assert connection.scalar(text('SELECT count(*) FROM admin_actions WHERE action_type_id=:id'),{'id':action_id})==0
            assert connection.scalar(text('SELECT count(*) FROM forms WHERE id=:id'),{'id':id})==1
            migration['upgrade']()
    finally:savepoint.rollback()


@pytest.mark.parametrize('change', ['lock', 'remove'])
def test_publish_rechecks_after_ai(client, db_session, users, monkeypatch, change):
    from app.config import settings
    from app.services.ai_client import get_ai_client, AiResponse
    from app.main import app
    owner, coauthor, _=users
    id=create(client,owner)['id'];base=f'/forms/{id}'
    add_coauthor(client,owner,coauthor,id)
    assert client.put(base,headers=headers(coauthor),json=draft()).status_code==200
    monkeypatch.setattr(settings,'AI_ENABLED',True)
    class Fake:
        def generate(self, system, message):
            assert not db_session.in_transaction()
            form=db_session.get(Form,id)
            if change=='lock':
                form.locked_by_user_id=owner
                form.lock_expires_at=now_utc()+timedelta(minutes=5)
            else:
                db_session.delete(db_session.get(FormCoauthor,(id,coauthor)))
            db_session.commit()
            return AiResponse('{"allowed":true,"reason":""}',1,1)
    app.dependency_overrides[get_ai_client]=lambda: Fake()
    try:
        response=client.post(base+'/publish',headers=headers(coauthor))
        assert response.status_code==(409 if change=='lock' else 403),response.text
        assert not db_session.get(Form,id).is_published
    finally: app.dependency_overrides.pop(get_ai_client,None)


def test_coauthor_library_and_images(client,db_session,users):
    from app.models import Image, LibraryBlock
    from test_library import payload, post
    from uuid import uuid4
    owner, coauthor, _=users
    id=create(client,owner)['id'];add_coauthor(client,owner,coauthor,id)
    image=Image(owner_id=coauthor,file_name=uuid4().hex+'.png',content_type='image/png',size=1)
    db_session.add(image);db_session.commit()
    body=draft();body['blocks'][0]['questions'][0]['image_id']=image.id
    saved=client.put(f'/forms/{id}',headers=headers(coauthor),json=body)
    assert saved.status_code==200,saved.text
    assert saved.json()['blocks'][0]['questions'][0]['image']['id']==image.id
    library=payload();library['block']['questions'][0]['image_id']=image.id
    result=post(client,coauthor,library)
    assert db_session.get(LibraryBlock,result['id']).owner_id==coauthor
