from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(..., alias="DATABASE_URL")
    redis_url: str = Field(..., alias="REDIS_URL")
    celery_broker_url: str = Field(..., alias="CELERY_BROKER_URL")
    celery_result_backend: str = Field(..., alias="CELERY_RESULT_BACKEND")

    jwt_private_key_path: str = Field(..., alias="JWT_PRIVATE_KEY_PATH")
    jwt_public_key_path: str = Field(..., alias="JWT_PUBLIC_KEY_PATH")
    jwt_issuer: str = Field(..., alias="JWT_ISSUER")
    jwt_audience: str = Field(..., alias="JWT_AUDIENCE")

    google_client_id: str = Field(..., alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(..., alias="GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = Field(..., alias="GOOGLE_REDIRECT_URI")

    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    huggingface_api_token: str = Field(default="", alias="HUGGINGFACE_API_TOKEN")
    langfuse_public_key: str = Field(default="", alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str = Field(default="", alias="LANGFUSE_SECRET_KEY")
    langfuse_host: str = Field(default="https://cloud.langfuse.com", alias="LANGFUSE_HOST")

    cors_origins: str = Field(..., alias="CORS_ORIGINS")
    upload_base_dir: str = Field(..., alias="UPLOAD_BASE_DIR")
    frontend_url: str = Field(..., alias="FRONTEND_URL")
    api_public_url: str = Field(default="http://localhost:8000", alias="API_PUBLIC_URL")
    environment: str = Field(default="development", alias="ENVIRONMENT")

    @field_validator("cors_origins")
    @classmethod
    def split_origins(cls, v: str) -> str:
        return v.strip()

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
