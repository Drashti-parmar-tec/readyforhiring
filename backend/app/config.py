
from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    GROQ_API_KEY: SecretStr

    GROQ_MODEL_CHAT: str = ""
    GROQ_MODEL_FAST: str = ""
    GROQ_MODEL_STT: str = ""

    DATABASE_URL: str = ""
    FRONTEND_URL: str = "http://localhost:5173"

    JWT_SECRET_KEY: SecretStr
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=120, gt=0)

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()

        if len(secret) < 32:
            raise ValueError(
                "JWT_SECRET_KEY must contain at least 32 characters."
            )

        placeholders = {
            "secret",
            "your-secret-key",
            "change-me",
            "changeme",
            "password",
            "development-secret",
        }

        if secret.strip().lower() in placeholders:
            raise ValueError(
                "JWT_SECRET_KEY must not use a placeholder value."
            )

        return value

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
