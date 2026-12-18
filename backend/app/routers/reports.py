from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import owned_attempt
from app.schemas.reports import ReportCreated, ReportReasonResponse, ReportRequest
from app.services import reports

router = APIRouter(tags=['Жалобы'])


@router.get('/report-reasons', response_model=list[ReportReasonResponse])
def reasons(db: Session = Depends(get_db)):
    return reports.report_reasons(db)


@router.post('/attempts/{id}/report', status_code=201, response_model=ReportCreated)
def report(data: ReportRequest, attempt=Depends(owned_attempt), db: Session = Depends(get_db)):
    return reports.create_report(db, attempt, data)
