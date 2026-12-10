from app.config import settings
from app.services.ai_client import get_ai_client
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import require_admin
from app.schemas.admin_forms import (AdminFormList, FormBlockRequest, FormAuthorRequest,
                                     FormBlockResponse, FormTransferResponse, FormAiChecked, FormAiApproved)
from app.schemas.forms import FormCopied
from app.services import admin_forms

router = APIRouter(prefix='/admin/forms', tags=['Администратор: формы'])


@router.get('', response_model=AdminFormList)
def list_forms(query: str | None = None, is_test: bool | None = None,
               is_published: bool | None = None, is_blocked: bool | None = None, is_ai_unchecked: bool | None = None,
               author_id: int | None = None, limit: int = Query(50, ge=1, le=200),
               offset: int = Query(0, ge=0), admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_forms.list_forms(db, query=query, is_test=is_test, is_published=is_published,
                                 is_blocked=is_blocked, is_ai_unchecked=is_ai_unchecked, author_id=author_id, limit=limit, offset=offset)


@router.post('/{id}/block', response_model=FormBlockResponse)
def block(id: int, data: FormBlockRequest, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_forms.change_form(db, admin.id, id, 'block_form', reason=data.reason)


@router.post('/{id}/unblock', response_model=FormBlockResponse)
def unblock(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_forms.change_form(db, admin.id, id, 'unblock_form')


@router.post('/{id}/transfer', response_model=FormTransferResponse)
def transfer(id: int, data: FormAuthorRequest, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_forms.change_form(db, admin.id, id, 'transfer_form', author_id=data.author_id)


@router.post('/{id}/copy-for-author', status_code=201, response_model=FormCopied)
def copy_for_author(id: int, data: FormAuthorRequest, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_forms.change_form(db, admin.id, id, 'copy_form_for_author', author_id=data.author_id)


@router.delete('/{id}', status_code=204)
def delete(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    admin_forms.change_form(db, admin.id, id, 'delete_form')
    return Response(status_code=204)


@router.post('/{id}/ai-check', response_model=FormAiChecked)
def ai_check(id: int, admin=Depends(require_admin), db: Session = Depends(get_db), client=Depends(get_ai_client)):
    return admin_forms.moderate_or_approve(db, admin.id, id, client=client, config=settings)


@router.post('/{id}/approve-ai', response_model=FormAiApproved)
def approve_ai(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_forms.moderate_or_approve(db, admin.id, id, approve=True)
