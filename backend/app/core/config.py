from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    # Application
    app_name: str = "MissionHub"
    app_version: str = "0.1.0"
    app_env: Literal["development", "testing", "production"] = "development"
    app_debug: bool = False

    # AWS Configuration
    aws_region: str = "us-east-1"

    # DynamoDB Configuration
    dynamodb_endpoint_url: str | None = None
    dynamodb_missions_table: str = "missionhub-missions"
    dynamodb_robots_table: str = "missionhub-robots"

    # S3 Configuration
    s3_results_bucket: str | None = None

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
