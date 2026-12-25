from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Agentic LMS"
    secret_key: str = "development-only-secret-change-before-production"
    database_url: str = f"sqlite:///{(Path(__file__).resolve().parents[2] / 'lms.db').as_posix()}"
    access_token_expire_minutes: int = 60
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    gemini_timeout_seconds: int = Field(default=30, ge=1, le=300)
    gemini_max_retries: int = Field(default=2, ge=0, le=5)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_bytes: int = 10 * 1024 * 1024

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
