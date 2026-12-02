from typing import Annotated

import redis.asyncio as redis
from fastapi import Depends
from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings

engine = create_engine(f"sqlite:///{get_settings().DATABASE_NAME}")


def create_tables():
    SQLModel.metadata.create_all(engine)


def get_redis_connection() -> redis.Redis:
    settings = get_settings()
    return redis.Redis(
        host=settings.REDIS_URL, port=settings.REDIS_PORT, decode_responses=True
    )


def get_session() -> Session:
    with Session(engine) as session:
        yield session


def get_redis() -> redis.Redis:
    return get_redis_connection()


SessionDep = Annotated[Session, Depends(get_session)]
RedisDep = Annotated[redis.Redis, Depends(get_redis)]
