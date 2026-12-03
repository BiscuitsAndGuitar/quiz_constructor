from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import require_admin
from app.schemas.admin_overview import AdminSummary, ActionList, ActionType
from app.services.admin_overview import summary, list_actions, action_types

router = APIRouter(prefix='/admin', tags=['Администратор: сводка и журнал'])


@router.get('/summary', response_model=AdminSummary)
def get_summary(admin=Depends(require_admin), db: Session = Depends(get_db)):
    return summary(db)


@router.get('/actions', response_model=ActionList)
def actions(action: str | None = None, admin_id: int | None = None, target_user_id: int | None = None,
            target_form_id: int | None = None, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
            admin=Depends(require_admin), db: Session = Depends(get_db)):
    return list_actions(db, action=action, admin_id=admin_id, target_user_id=target_user_id,
                        target_form_id=target_form_id, limit=limit, offset=offset)


@router.get('/action-types', response_model=list[ActionType])
def types(admin=Depends(require_admin), db: Session = Depends(get_db)):
    return action_types(db)
