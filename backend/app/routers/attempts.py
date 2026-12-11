from fastapi.responses import JSONResponse
from app.config import settings
from app.dependencies import owned_review_attempt
from app.schemas.attempts import AiReviewResponse
from app.services.ai_client import get_ai_client, AiUnavailableError
from app.services.ai_json import AiFormatError
from app.services.ai_limits import AiLimitError
from app.services.ai_review import create_review
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import attempt_participant, owned_attempt, require_participant
from app.schemas.attempts import AttemptFinish, AttemptStart, SurveyResult, TestResult, HistoryItem
from app.services.attempts import start_attempt, finish_attempt
from app.services.attempt_results import attempt_history, build_result

router = APIRouter(tags=["Прохождение"])


@router.post("/forms/{id}/attempts", status_code=201, response_model=AttemptStart)
def start(id: int, user=Depends(attempt_participant), db: Session = Depends(get_db)):
    return start_attempt(db, id, user)


@router.post("/attempts/{id}/finish", response_model=SurveyResult | TestResult, response_model_exclude_unset=True)
def finish(data: AttemptFinish, attempt=Depends(owned_attempt), db: Session = Depends(get_db)):
    return finish_attempt(db, attempt, [answer.model_dump(exclude_unset=True) for answer in data.answers])


@router.get("/attempts/{id}/result", response_model=SurveyResult | TestResult, response_model_exclude_unset=True)
def result(attempt=Depends(owned_attempt), db: Session = Depends(get_db)):
    return build_result(db, attempt, include_answers=True)


@router.get("/my/attempts", response_model=list[HistoryItem])
def history(user=Depends(require_participant), db: Session = Depends(get_db)):
    return attempt_history(db, user.id)


@router.post("/attempts/{id}/ai-review", response_model=AiReviewResponse)
def ai_review(attempt=Depends(owned_review_attempt), db: Session = Depends(get_db), client=Depends(get_ai_client)):
    try:
        return create_review(db, attempt, client, settings)
    except AiLimitError as error:
        return JSONResponse(status_code=429, content=error.body)
    except AiUnavailableError as error:
        return JSONResponse(status_code=503, content={"detail": str(error)})
    except AiFormatError:
        return JSONResponse(status_code=502, content={"detail": "ИИ вернул неподходящий разбор. Попробуйте ещё раз"})
