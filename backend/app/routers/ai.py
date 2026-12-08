from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.dependencies import require_author
from app.schemas.ai import GenerateFormRequest, GeneratedFormResponse, AiLimitsResponse
from app.services.ai_client import get_ai_client, AiUnavailableError
from app.services.ai_limits import ai_limits, AiLimitError
from app.services.ai_forms import generate_form, AiFormatError

router = APIRouter(prefix="/ai", tags=["ИИ"])


@router.get("/limits", response_model=AiLimitsResponse)
def limits(author=Depends(require_author), db: Session = Depends(get_db)):
    return ai_limits(db, author.id, settings)


@router.post("/generate-form", status_code=201, response_model=GeneratedFormResponse)
def generate(data: GenerateFormRequest, author=Depends(require_author),
             db: Session = Depends(get_db), client=Depends(get_ai_client)):
    try:
        return generate_form(db, author.id, data, client, settings)
    except AiLimitError as error:
        db.rollback()
        return JSONResponse(status_code=429, content=error.body)
    except AiUnavailableError as error:
        return JSONResponse(status_code=503, content={"detail": str(error)})
    except AiFormatError as error:
        return JSONResponse(status_code=502, content={"detail": str(error)})
