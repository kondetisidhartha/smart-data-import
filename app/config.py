"""Settings. Each one can be changed in .env or in the settings of the hosting service."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Works with every service that has an OpenAI-compatible API. The default is Ollama.
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: SecretStr = SecretStr("not-needed-for-ollama")
    # Several models can be named with commas. The next one is used if one reaches its limit.
    llm_model: str = "llama3.2:3b"
    llm_timeout_seconds: float = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
