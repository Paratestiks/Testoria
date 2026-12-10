from pathlib import Path

from pydantic import Field, PostgresDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: PostgresDsn
    db_echo: bool = False

    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=15, ge=1, le=1440)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)

    media_root: Path = Field(default=Path("storage/question_images"))
    media_url_prefix: str = "/api/v1/tests/media"
    max_image_size_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        weak_values = {"secret", "changeme", "change_me", "password", "dev-secret"}
        if value.strip().lower() in weak_values:
            raise ValueError("JWT_SECRET_KEY слишком слабый или используется значение по умолчанию")
        return value


settings = Settings()