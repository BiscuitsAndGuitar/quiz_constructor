from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_visible_form, get_author_attempt, get_current_user
from app.schemas.statistics import AttemptListItem, AttemptDetails, FormStatistics
from app.services.statistics_data import list_form_attempts, form_statistics, logged_attempt_details

router = APIRouter(tags=['Статистика'])


@router.get('/forms/{id}/attempts', response_model=list[AttemptListItem])
def attempts(form=Depends(get_visible_form), db: Session = Depends(get_db)):
    return list_form_attempts(db, form)


@router.get('/attempts/{id}/details', response_model=AttemptDetails)
def details(attempt=Depends(get_author_attempt), user=Depends(get_current_user), db: Session = Depends(get_db)):
    return logged_attempt_details(db, attempt, user.id if user.is_admin else None)


@router.get('/forms/{id}/stats', response_model=FormStatistics, response_model_exclude_unset=True)
def statistics(form=Depends(get_visible_form), db: Session = Depends(get_db),
               utc_offset_minutes: int = Query(default=0, ge=-720, le=840)):
    return form_statistics(db, form, utc_offset_minutes)
