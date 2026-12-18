from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[4] / ".env", extra="ignore"
    )
    supabase_url: str
    supabase_publishable_key: str
    supabase_secret_key: str
    app_env: str = "development"
    ai_mode: Literal["demo", "live"] = "demo"
    allow_external_ai: bool = False
    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4.1-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    @property
    def live(self):
        return (
            self.ai_mode == "live"
            and self.allow_external_ai
            and bool(self.openai_api_key)
        )


settings = Settings()
