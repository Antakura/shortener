from functools import lru_cache

from hashids import Hashids
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    SECRET_KEY: str
    BASE_URL: str
    DATABASE_NAME: str
    REDIS_URL: str
    CACHE_TTL_SECONDS: int = Field(default=60)
    WINDOW_LIFETIME_SECONDS: int = Field(default=10, gt=0)
    REQUESTS_PER_WINDOW: int = Field(default=5, gt=0)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="UTF-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()


encryptor = Hashids(salt=get_settings().SECRET_KEY, min_length=6)
