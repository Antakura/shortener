from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse
from app.services.cache import get_url, set_url

from app.config import encryptor
from app.database import RedisDep, SessionDep, create_tables, get_redis_connection
from app.models import Url, UrlCreate, UrlPublic


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_tables()
    redis_client = get_redis_connection()
    await redis_client.ping()
    _app.state.redis = redis_client
    try:
        yield
    finally:
        await redis_client.aclose()


app = FastAPI(lifespan=lifespan)


@app.post("/urls/", response_model=UrlPublic, status_code=status.HTTP_201_CREATED)
def create_url(url: UrlCreate, session: SessionDep):
    db_url = Url.model_validate(url)
    session.add(db_url)
    session.commit()
    session.refresh(db_url)
    return db_url


@app.get(
    "/url/{short_url}",
    status_code=status.HTTP_302_FOUND,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Invalid short url or URL not found"}
    },
)
async def fetch_full_url(short_url: str, session: SessionDep, redis: RedisDep):

    cached_url = await get_url(short_url, redis)
    if cached_url:
        return RedirectResponse(url=cached_url, status_code=status.HTTP_302_FOUND)

    decoded = encryptor.decode(short_url)
    if not decoded:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Invalid short url"
        )

    url_id = decoded[0]
    url = await run_in_threadpool(session.get, Url, url_id)
    if not url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="URL not found"
        )

    await set_url(url.full_url, short_url, redis)
    return RedirectResponse(url=url.full_url, status_code=status.HTTP_302_FOUND)
