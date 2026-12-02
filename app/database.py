from typing import Annotated

import redis.asyncio as redis
from fastapi import Depends, Request
from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings

engine = create_engine(f"sqlite:///{get_settings().DATABASE_NAME}")


def create_tables():
    SQLModel.metadata.create_all(engine)


def get_session() -> Session:
    with Session(engine) as session:
        yield session


def get_redis(request: Request) -> redis.Redis:
    return request.app.state.redis


SessionDep = Annotated[Session, Depends(get_session)]
RedisDep = Annotated[redis.Redis, Depends(get_redis)]
