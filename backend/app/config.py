"""All settings come from environment variables (or backend/.env in development)."""
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    environment: str = "development"
    database_url: str
    secret_key: str
    access_token_minutes: int = 480
    frontend_origins: str = "http://localhost:5173"
    cookie_secure: bool = False

    # Placeholders for later integrations. Only "is it set?" ever leaves the server.
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_business_account_id: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_webhook_verify_token: str = ""
    ai_api_key: str = ""

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.frontend_origins.split(",") if o.strip()]

    @model_validator(mode="after")
    def check_safety(self):
        if len(self.secret_key) < 32 or self.secret_key == "CHANGE_ME":
            raise ValueError("SECRET_KEY must be a random value of at least 32 characters")
        if "*" in self.origins:
            raise ValueError("FRONTEND_ORIGINS cannot be '*' because cookies are used")
        if self.is_production:
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production")
            if any(not o.startswith("https://") for o in self.origins):
                raise ValueError("FRONTEND_ORIGINS must use https:// in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
