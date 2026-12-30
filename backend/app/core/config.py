from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Chat API"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"

    llm_base_url: str = "http://127.0.0.1:11434/v1/"
    llm_api_key: str = "ollama"
    llm_model: str
    web_search_max_results: int = 5
    llm_max_tool_calls: int = 3

    # Topes de coste por petición al LLM
    llm_timeout_seconds: float = Field(default=120, gt=0)
    llm_max_output_tokens: int = Field(default=8192, gt=0)
    # Nombre del parámetro que limita la salida: los modelos de razonamiento de
    # OpenAI/Azure rechazan max_tokens y exigen max_completion_tokens
    llm_max_tokens_param: Literal["max_tokens", "max_completion_tokens"] = "max_tokens"
    llm_max_history_chars: int = Field(default=60000, gt=0)

    # Cuotas de uso (ventanas móviles de un minuto y de 24 horas)
    llm_max_requests_per_minute: int = Field(default=10, gt=0)
    llm_max_requests_per_day: int = Field(default=200, gt=0)
    llm_max_concurrent_requests: int = Field(default=2, gt=0)
    web_search_max_per_minute: int = Field(default=20, gt=0)
    web_search_max_per_day: int = Field(default=200, gt=0)

    db_user: str
    db_password: str
    db_host: str
    db_name: str
    # Exige TLS y valida el certificado del servidor (PostgreSQL gestionado)
    db_ssl_verify: bool = False

    github_client_id: str | None = None
    github_client_secret: str | None = None
    github_callback_url: str = "http://localhost:8000/api/auth/github/callback"
    github_authorized_user_id: int | None = None
    frontend_url: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    auth_session_cookie_name: str = "ai_chat_session"
    auth_session_max_age_seconds: int = Field(default=604800, gt=0)
    auth_cookie_secure: bool | None = None
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def csrf_origin_list(self) -> list[str]:
        origins = self.cors_origin_list
        callback = urlsplit(self.github_callback_url)
        callback_origin = (
            f"{callback.scheme}://{callback.netloc}"
            if callback.scheme and callback.netloc
            else None
        )
        if callback_origin and callback_origin not in origins:
            origins.append(callback_origin)
        return origins

    @property
    def docs_enabled(self) -> bool:
        """Swagger y el esquema OpenAPI solo se publican en desarrollo."""
        return self.environment.lower() == "development"

    @property
    def secure_cookies(self) -> bool:
        if self.auth_cookie_secure is not None:
            return self.auth_cookie_secure
        return self.environment.lower() != "development"

    @model_validator(mode="after")
    def validate_cookie_policy(self) -> "Settings":
        if self.auth_cookie_samesite == "none" and not self.secure_cookies:
            raise ValueError("SameSite=None requires secure authentication cookies.")
        return self


@lru_cache
def get_settings() -> Settings:
    """
    Store instance of `Settings` in a cache to avoid reloading it on each request.
    """
    return Settings()
