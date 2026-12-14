from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Form, User
from app.dependencies import (get_visible_form, get_owned_form, get_managed_form, get_author_form,
                              get_current_user, require_author, form_role)
from app.schemas.collaboration import FormLock, Released, InviteLink, Coauthors, Invitation, Accepted
from app.services import form_collaboration as service

router = APIRouter(tags=['Соавторы и занятие формы'])


@router.post('/forms/{id}/lock', response_model=FormLock)
def acquire(form: Form = Depends(get_visible_form), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.change_lock(db, form.id, user, 'acquire')


@router.delete('/forms/{id}/lock', response_model=Released)
def release(form: Form = Depends(get_visible_form), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.change_lock(db, form.id, user, 'release')


@router.post('/forms/{id}/lock/force-release', response_model=Released)
def force_release(form: Form = Depends(get_managed_form), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.change_lock(db, form.id, user, 'force')


@router.get('/forms/{id}/coauthors', response_model=Coauthors)
def coauthors(form: Form = Depends(get_visible_form), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.coauthors(db, form, form_role(db, form, user))


@router.post('/forms/{id}/invite-link', response_model=InviteLink)
def invite_link(form: Form = Depends(get_owned_form), user: User = Depends(require_author), db: Session = Depends(get_db)):
    return service.change_invite(db, form.id, user, True)


@router.delete('/forms/{id}/invite-link', status_code=204)
def revoke_invite(form: Form = Depends(get_owned_form), user: User = Depends(require_author), db: Session = Depends(get_db)):
    service.change_invite(db, form.id, user, False)
    return Response(status_code=204)


@router.delete('/forms/{id}/coauthors/{user_id}', status_code=204)
def remove_coauthor(user_id: int, form: Form = Depends(get_author_form), user: User = Depends(require_author), db: Session = Depends(get_db)):
    service.remove_coauthor(db, form.id, user, user_id)
    return Response(status_code=204)


@router.get('/invites/{code}', response_model=Invitation)
def invitation(code: str, user: User = Depends(require_author), db: Session = Depends(get_db)):
    return service.invitation(db, code)


@router.post('/invites/{code}/accept', response_model=Accepted)
def accept(code: str, user: User = Depends(require_author), db: Session = Depends(get_db)):
    return service.accept_invite(db, code, user)
