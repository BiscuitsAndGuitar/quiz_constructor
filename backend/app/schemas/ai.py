from pydantic import BaseModel, Field, StrictBool, StrictInt, field_validator
from pydantic_core import PydanticCustomError


class GenerateFormRequest(BaseModel):
    prompt: str
    is_test: StrictBool
    question_count: StrictInt = Field(default=8, ge=3, le=20)

    @field_validator("prompt")
    @classmethod
    def check_prompt(cls, value):
        value = value.strip()
        if not 10 <= len(value) <= 2000:
            raise PydanticCustomError("form", "Описание должно содержать от 10 до 2000 символов")
        return value


class AiLimitsResponse(BaseModel):
    enabled: bool
    daily_limit: int
    used: int
    remaining: int


class GeneratedFormResponse(BaseModel):
    form_id: int
    title: str
    questions_count: int
    warnings: list[str]
