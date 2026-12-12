import os
import secrets

# Generated once per process when JWT_SECRET_KEY is unset in non-production
# environments. Existing JWTs become invalid after an application restart
# unless JWT_SECRET_KEY is explicitly configured in the environment.
_EPHEMERAL_DEV_JWT_SECRET = secrets.token_urlsafe(32)
ALLOWED_JWT_ALGORITHMS = {"HS256", "HS384", "HS512"}


class Settings:
    """Application configuration loaded from environment variables.

    In production (ENVIRONMENT=production), JWT_SECRET_KEY must be explicitly
    configured and non-empty. In non-production environments, an omitted
    JWT_SECRET_KEY falls back to a process-local random secret, meaning tokens
    issued before a server restart will no longer verify afterward.
    """

    def __init__(self) -> None:
        self.app_name: str = os.getenv("APP_NAME", "Eventis")
        self.environment: str = os.getenv("ENVIRONMENT", "development")
        self.database_url: str = os.getenv("DATABASE_URL", "sqlite:///./eventis.db")

        secret_key = (os.getenv("JWT_SECRET_KEY") or "").strip()
        if not secret_key:
            if self.environment.lower() == "production":
                raise RuntimeError("JWT_SECRET_KEY must be set in production")
            secret_key = _EPHEMERAL_DEV_JWT_SECRET

        self.jwt_secret_key: str = secret_key
        self.jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256").strip()
        if self.jwt_algorithm not in ALLOWED_JWT_ALGORITHMS:
            raise ValueError(
                f"JWT_ALGORITHM must be one of {sorted(ALLOWED_JWT_ALGORITHMS)}"
            )
        self.access_token_expire_minutes: int = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
        )
        if self.access_token_expire_minutes <= 0:
            raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES must be positive")


settings = Settings()
