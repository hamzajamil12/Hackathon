from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """App configuration — resolved from environment / .env at import time."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # GCP / Vertex AI
    gcp_project: str = Field(..., description="GCP project ID")
    gcp_location: str = Field("us-central1", description="GCP region")
    google_application_credentials: str | None = Field(None, description="Path to GCP service-account key JSON")
    agent_platform: str | None = Field(None, description="AI Studio API Key (AGENT_PLATFORM)", alias="AGENT_PLATFORM")
    vertex_ai_agent_engine_id: str | None = Field(None, description="Deployed ADK engine resource name")

    # Database
    db_url: str = Field(..., description="postgresql+asyncpg://user:pass@host/db")

    # Redis
    redis_url: str = Field("redis://localhost:6379/0")

    # API security
    api_secret_key: str = Field(..., description="JWT signing secret — min 32 chars")
    debug: bool = Field(False)

    # External APIs
    OPENMETEO_API_URL: str = Field("https://api.open-meteo.com/v1/forecast", description="Open-Meteo API URL")

    @field_validator("api_secret_key")
    @classmethod
    def secret_must_be_long(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("api_secret_key must be at least 32 characters")
        return v

settings = Settings()
