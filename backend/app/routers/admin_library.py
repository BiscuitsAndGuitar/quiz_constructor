from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import require_admin
from app.schemas.admin_library import AdminLibraryList, AdminLibraryItem
from app.services.admin_library import list_library, change_library

router = APIRouter(prefix='/admin/library', tags=['Администратор: библиотека'])


@router.get('', response_model=AdminLibraryList)
def library(query: str | None = None, is_test: bool | None = None, is_public: bool | None = None,
            owner_id: int | None = None, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
            admin=Depends(require_admin), db: Session = Depends(get_db)):
    return list_library(db, query=query, is_test=is_test, is_public=is_public, owner_id=owner_id, limit=limit, offset=offset)


@router.post('/{id}/make-private', response_model=AdminLibraryItem)
def make_private(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return change_library(db, admin.id, id, 'make_library_block_private')


@router.delete('/{id}', status_code=204)
def delete(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    change_library(db, admin.id, id, 'delete_library_block')
    return Response(status_code=204)
