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

    ai_model: str = "gemini/gemini-2.5-flash"
    ai_api_key: str = ""
    ai_api_base: str | None = None

    db_path: str = "data/signaldeal.db"


settings = Settings()
