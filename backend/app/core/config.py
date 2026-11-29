from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    app_name: str = "STU Smart Campus API"
    app_env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_prefix: str = "/api/v1"
    database_url: str = "mysql+pymysql://campus_app:replace_me@127.0.0.1:3306/smart_campus_db"
    frontend_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    jwt_secret_key: str = "development-only-change-this-secret-before-use"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    otp_pepper: str = "development-only-otp-pepper-change-this"
    otp_expiry_minutes: int = 10
    otp_resend_cooldown_seconds: int = 60
    otp_max_attempts: int = 5
    otp_verification_enabled: bool = False
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_app_password: str = ""
    smtp_from_email: str = ""
    hubtel_client_id: str = ""
    hubtel_client_secret: str = ""
    hubtel_sender_id: str = ""
    hubtel_sms_url: str = "https://sms.hubtel.com/v1/messages/send"
    document_storage_dir: Path = REPO_ENV_FILE.parent / "backend" / "storage" / "documents"
    document_max_upload_bytes: int = 20 * 1024 * 1024
    ai_api_base_url: str = "https://api.openai.com/v1"
    ai_api_key: str = ""
    ai_embedding_model: str = ""
    ai_chat_model: str = ""
    ai_chunk_chars: int = 1200
    ai_chunk_overlap: int = 160
    ai_retrieval_top_k: int = 5
    log_level: str = "INFO"

    model_config = SettingsConfigDict(env_file=REPO_ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    @field_validator("jwt_secret_key")
    @classmethod
    def require_long_secret_outside_dev(cls, value: str, info):
        env = info.data.get("app_env", "development")
        if env != "development" and (len(value) < 32 or value.startswith("development-only")):
            raise ValueError("JWT_SECRET_KEY must be a unique secret of at least 32 characters outside development")
        return value

    @field_validator("otp_pepper")
    @classmethod
    def require_long_otp_pepper_outside_dev(cls, value: str, info):
        env = info.data.get("app_env", "development")
        if env != "development" and (len(value) < 32 or value.startswith("development-only")):
            raise ValueError("OTP_PEPPER must be a unique secret of at least 32 characters outside development")
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
