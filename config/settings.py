"""Typed configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the API service."""

    app_name: str = "Eco-Loop Building Agent"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    allowed_origins: list[str] = ["http://localhost:8501", "http://localhost:3000"]
    simulation_mode: str = "development"
    energyplus_home: str | None = None
    energyplus_idf_path: str | None = None
    energyplus_weather_path: str | None = None
    energyplus_zone_name: str = "THERMAL ZONE 1"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b-instruct"
    allow_rule_based_fallback: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="ECO_LOOP_",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return one cached settings instance per process."""

    return Settings()
