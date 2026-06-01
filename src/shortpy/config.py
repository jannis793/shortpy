from functools import lru_cache

from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    base_url: AnyHttpUrl = Field(default="http://localhost:8000", alias="SHORTPY_BASE_URL")
    database_url: str = Field(default="sqlite:///./shortpy.db", alias="SHORTPY_DATABASE_URL")
    env: str = Field(default="development", alias="SHORTPY_ENV")
    rate_limit: str = Field(default="30/minute", alias="SHORTPY_RATE_LIMIT")
    code_length: int = Field(default=7, ge=4, le=16, alias="SHORTPY_CODE_LENGTH")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()

