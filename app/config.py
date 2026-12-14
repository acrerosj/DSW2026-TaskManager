from functools import lru_cache
from pathlib import Path as FilePath
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded and validated from environment variables (.env)."""

    app_name: str = Field(default="TaskFlow RESTful API", min_length=3)
    api_version: str = Field(default="1.0.0")
    environment: str = Field(default="development")
    debug: bool = Field(default=False)

    # Parámetros de subida de documentos PDF validados automáticamente
    upload_dir: FilePath = Field(default=FilePath("uploads/pdfs"))
    max_upload_size_mb: int = Field(default=5, ge=1, le=50)

    # Parámetros de base de datos
    database_url: str = Field(default="sqlite:///./taskflow.db")

    @property
    def max_upload_size_bytes(self) -> int:
        """Convert configured megabytes to exact bytes."""
        return self.max_upload_size_mb * 1024 * 1024

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached singleton instance of application Settings."""
    settings = Settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    return settings
