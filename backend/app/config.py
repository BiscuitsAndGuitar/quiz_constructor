from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8"
    )

    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: Literal["HS256", "HS384", "HS512"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    AI_ENABLED: bool = False
    AI_BASE_URL: str = ""
    AI_API_KEY: SecretStr = SecretStr("")
    AI_MODEL: str = ""
    AI_TIMEOUT_SECONDS: int = Field(default=60, gt=0)
    AI_DAILY_LIMIT: int = Field(default=20, ge=0)

    @property
    def ai_enabled(self) -> bool:
        return bool(self.AI_ENABLED and self.AI_BASE_URL.strip()
                    and self.AI_API_KEY.get_secret_value().strip() and self.AI_MODEL.strip())

    UPLOADS_DIR: Path = BACKEND_DIR / "uploads"


settings = Settings()
