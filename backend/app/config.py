from __future__ import annotations

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_SECRET = "change_this_to_a_random_secret_key_in_production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # PostgreSQL
    postgres_user: str = "bitliscepde"
    postgres_password: str = "bitliscepte_pass"
    postgres_db: str = "bitliscepte_db"
    postgres_host: str = "db"
    postgres_port: int = 5432

    # Redis
    redis_host: str = "redis"
    redis_port: int = 6379

    # JWT
    secret_key: str = _DEFAULT_SECRET
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # App
    environment: str = "development"

    # ---------------------------------------------------------------------------
    # Google Sign-In  (OAuth 2.0 / Identity Services)
    # ---------------------------------------------------------------------------
    # Comma-separated list of OAuth 2.0 client IDs that are allowed to issue
    # ID tokens for this app. Empty → the /auth/google endpoint is disabled.
    # Web, iOS and Android clients may each have their own ID; list them all
    # here so a token from any of our first-party apps is accepted.
    google_client_ids: str = ""

    # ---------------------------------------------------------------------------
    # Google Cloud Translation  (REST v2)
    # ---------------------------------------------------------------------------
    # API key (https://console.cloud.google.com → Credentials). When empty the
    # /translate endpoint falls back to identity (returns the source text
    # unchanged) so the app keeps working — the user just sees Turkish.
    google_translate_api_key: str = ""
    # Soft cap so a buggy client can't drain our quota. 80 strings per call
    # is enough for a full screen.
    translate_max_batch: int = 80
    # Cache TTL for translated strings (30 days — UI strings are stable).
    translate_cache_ttl_seconds: int = 60 * 60 * 24 * 30

    # ---------------------------------------------------------------------------
    # Rate limiting  (all values configurable via env vars)
    # ---------------------------------------------------------------------------

    # POST /auth/login  — general request rate (per IP)
    rate_limit_login_max: int = 10
    rate_limit_login_window: int = 60        # seconds

    # POST /auth/register  — tighter to prevent mass account creation
    rate_limit_register_max: int = 5
    rate_limit_register_window: int = 300    # 5 minutes

    # POST /auth/refresh
    rate_limit_refresh_max: int = 20
    rate_limit_refresh_window: int = 60      # seconds

    # ---------------------------------------------------------------------------
    # Brute-force protection  (failed login counter, separate from rate limit)
    # ---------------------------------------------------------------------------

    login_max_failures: int = 5              # failures before IP lockout
    login_lockout_seconds: int = 900         # 15 minutes

    # ---------------------------------------------------------------------------
    # Request limits
    # ---------------------------------------------------------------------------

    max_request_body_bytes: int = 1_048_576  # 1 MB default for JSON endpoints

    # ---------------------------------------------------------------------------
    # Media uploads (admin-only)
    # ---------------------------------------------------------------------------

    # Upload endpoints under /admin/uploads/* may legitimately exceed the
    # small JSON body limit. Default 8 MB — enough for hi-res announcement
    # covers but low enough to discourage accidental raw-camera dumps.
    upload_max_bytes: int = 8 * 1024 * 1024

    # Where uploaded files end up on disk. Inside Docker this is bind-mounted
    # to a host volume so contents survive container restarts (see
    # docker-compose.yml). Local dev defaults to an in-repo `media/` dir.
    media_dir: str = "/app/media"

    # ---------------------------------------------------------------------------
    # Email / SMTP  (all optional — if smtp_host is empty, email is disabled)
    # ---------------------------------------------------------------------------
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True          # True = STARTTLS (port 587), False = SSL (port 465)
    smtp_from_email: str = "noreply@bitliscepte.com"
    smtp_from_name: str = "BitlisCepte"

    # ---------------------------------------------------------------------------
    # Startup validation
    # ---------------------------------------------------------------------------

    @model_validator(mode="after")
    def _validate_security(self) -> "Settings":
        if self.environment == "production":
            if self.secret_key == _DEFAULT_SECRET:
                raise ValueError(
                    "SECRET_KEY must be changed from the default value in production. "
                    "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
                )
            if len(self.secret_key) < 32:
                raise ValueError(
                    "SECRET_KEY must be at least 32 characters long in production."
                )
        return self

    @property
    def google_client_id_set(self) -> set[str]:
        """Parsed, stripped set of accepted Google OAuth client IDs."""
        return {s.strip() for s in self.google_client_ids.split(",") if s.strip()}

    @property
    def database_url(self) -> str:
        """Async database URL for SQLAlchemy (asyncpg)."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def sync_database_url(self) -> str:
        """Sync database URL for Alembic migrations (psycopg2)."""
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        """Redis connection URL."""
        return f"redis://{self.redis_host}:{self.redis_port}/0"


settings = Settings()
