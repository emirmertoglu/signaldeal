from typing import Literal
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str
    tg_api_id: int
    tg_api_hash: str
    tg_session_name: str = "data/signaldeal_session"
    allowed_user_id: int

    language: Literal["en", "tr"] = "en"

    ai_model: str = "gemini/gemini-3.5-flash-lite"
    ai_api_key: str = ""
    ai_api_base: str | None = None
    ai_max_concurrency: int = 3

    db_path: str = "data/signaldeal.db"

    @field_validator("language", mode="before")
    @classmethod
    def normalize_language(cls, value: str) -> str:
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in ("en", "tr"):
                return lowered
        return "en"


def load_settings() -> Settings:
    return Settings()


try:
    settings = load_settings()
except Exception:
    # Allows importing submodules in unit tests without a .env file
    settings = None  # type: ignore[assignment]
