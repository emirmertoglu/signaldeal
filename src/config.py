from typing import Annotated, Literal
from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from .target_price import normalize_currency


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
    extra_notify_ids: Annotated[list[int], NoDecode] = []

    language: Literal["en", "tr"] = "en"
    default_currency: str = "TL"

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

    @field_validator("default_currency", mode="before")
    @classmethod
    def normalize_default_currency(cls, value: object) -> str:
        if isinstance(value, str):
            return normalize_currency(value, default="TL")
        return "TL"


    @field_validator("extra_notify_ids", mode="before")
    @classmethod
    def parse_extra_notify_ids(cls, value: object) -> list[int]:
        if value is None or value == "":
            return []
        if isinstance(value, int):
            return [value]
        if isinstance(value, str):
            return [int(item.strip()) for item in value.split(",") if item.strip()]
        if isinstance(value, list):
            return [int(item) for item in value]
        return []

    @property
    def notify_user_ids(self) -> list[int]:
        """Return deduplicated list of user IDs that should receive deal alerts."""
        seen: set[int] = set()
        result: list[int] = []
        for uid in (self.allowed_user_id, *self.extra_notify_ids):
            if uid not in seen:
                seen.add(uid)
                result.append(uid)
        return result


def load_settings() -> Settings:
    return Settings()


try:
    settings = load_settings()
except Exception:
    # Allows importing submodules in unit tests without a .env file
    settings = None  # type: ignore[assignment]
