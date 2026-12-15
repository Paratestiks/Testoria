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

    max_image_size_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=20 * 1024 * 1024)

    s3_endpoint_url: str = Field(min_length=1)
    s3_region: str = Field(default="us-east-1", min_length=1)
    s3_bucket: str = Field(min_length=1)
    s3_access_key_id: str = Field(min_length=1)
    s3_secret_access_key: str = Field(min_length=1)
    s3_key_prefix: str = "media"

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        weak_values = {"secret", "changeme", "change_me", "password", "dev-secret"}
        if value.strip().lower() in weak_values:
            raise ValueError("JWT_SECRET_KEY слишком слабый или используется значение по умолчанию")
        return value


settings = Settings()
settings: Settings = Settings()