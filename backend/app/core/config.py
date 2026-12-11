import os


class Settings:
    """Application configuration loaded from environment variables."""

    def __init__(self) -> None:
        self.app_name: str = os.getenv("APP_NAME", "Eventis")
        self.environment: str = os.getenv("ENVIRONMENT", "development")
        self.database_url: str = os.getenv("DATABASE_URL", "sqlite:///./eventis.db")


settings = Settings()
