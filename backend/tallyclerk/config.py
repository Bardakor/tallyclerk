from functools import cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "sqlite:///tallyclerk.sqlite"
    # Runs one address may open in an hour. Each one copies the customer's data.
    runs_per_hour: int = 30
    # Vercel sets VERCEL=1. Only there can its header with the visitor's address be trusted.
    vercel: bool = False
    hai_api_key: SecretStr | None = None


@cache
def settings() -> Settings:
    return Settings()
