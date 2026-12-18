from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin
from app.schemas.reports import ReportDetail, ReportList, ReportsDismissed
from app.services import reports

router = APIRouter(prefix='/admin', tags=['Администратор: жалобы'])


@router.get('/reports', response_model=ReportList)
def list_reports(include_reviewed: bool = False, limit: int = Query(50, ge=1, le=200),
                 offset: int = Query(0, ge=0), admin=Depends(require_admin), db: Session = Depends(get_db)):
    return reports.list_reports(db, include_reviewed=include_reviewed, limit=limit, offset=offset)


@router.get('/forms/{id}/reports', response_model=list[ReportDetail])
def form_reports(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return reports.form_reports(db, id)


@router.post('/forms/{id}/reports/dismiss', response_model=ReportsDismissed)
def dismiss(id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    return reports.dismiss_reports(db, id, admin.id)
