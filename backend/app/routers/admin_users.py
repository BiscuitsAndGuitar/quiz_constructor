from typing import Literal
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import require_admin
from app.schemas.admin_users import AdminUserCreate, UserRoleChange, AdminUserResponse, AdminUserList
from app.schemas.auth import NewPasswordRequest
from app.services import admin_users

router = APIRouter(prefix='/admin/users', tags=['Администратор: пользователи'])


@router.get('', response_model=AdminUserList)
def list_users(query: str | None = None, role: Literal['participant', 'author', 'admin'] | None = None,
               is_blocked: bool | None = None, include_deleted: bool = False,
               limit: int = Query(default=50, ge=1, le=200), offset: int = Query(default=0, ge=0),
               admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_users.list_users(db, query, role, is_blocked, include_deleted, limit, offset)


@router.get('/{id}', response_model=AdminUserResponse)
def get_user(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_users.get_user(db, id)


@router.post('', status_code=201, response_model=AdminUserResponse)
def create_user(data: AdminUserCreate, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_users.create_user(db, data, admin.id)


@router.post('/{id}/block', response_model=AdminUserResponse)
def block_user(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_users.change_user(db, admin.id, id, 'block_user')


@router.post('/{id}/unblock', response_model=AdminUserResponse)
def unblock_user(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_users.change_user(db, admin.id, id, 'unblock_user')


@router.put('/{id}/role', response_model=AdminUserResponse)
def change_role(id: int, data: UserRoleChange, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_users.change_user(db, admin.id, id, 'change_user_role', data.role)


@router.put('/{id}/password', status_code=204)
def reset_password(id: int, data: NewPasswordRequest, admin=Depends(require_admin), db: Session = Depends(get_db)):
    admin_users.change_user(db, admin.id, id, 'reset_user_password', data.new_password)
    return Response(status_code=204)


@router.delete('/{id}', response_model=AdminUserResponse)
def delete_user(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return admin_users.change_user(db, admin.id, id, 'delete_user')
