from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse
from redis.asyncio import from_url

from app.config import encryptor, get_settings
from app.database import RedisDep, SessionDep, create_tables
from app.models import Url, UrlCreate, UrlPublic
from app.services.cache import get_url, set_url
from app.services.rate_limiter import RATE_LIMIT_RESPONSE, RateLimiter, rate_limit


@asynccontextmanager
async def lifespan(_app: FastAPI):

    create_tables()

    redis_client = from_url(url=get_settings().REDIS_URL, decode_responses=True)
    await redis_client.ping()
    _app.state.redis = redis_client

    _app.state.limiter = RateLimiter(redis=redis_client)

    try:
        yield
    finally:
        await redis_client.aclose()


app = FastAPI(lifespan=lifespan)


@app.post(
    "/",
    response_model=UrlPublic,
    status_code=status.HTTP_201_CREATED,
    responses={
        **RATE_LIMIT_RESPONSE,
    },
    dependencies=[Depends(rate_limit)],
)
def create_url(url: UrlCreate, session: SessionDep):
    db_url = Url.model_validate(url)
    session.add(db_url)
    session.commit()
    session.refresh(db_url)
    return db_url


@app.get(
    "/{short_url}",
    status_code=status.HTTP_302_FOUND,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "description": "Invalid short url or URL not found"
        },
        **RATE_LIMIT_RESPONSE,
    },
    dependencies=[Depends(rate_limit)],
)
async def fetch_full_url(short_url: str, session: SessionDep, redis: RedisDep):
    decoded = encryptor.decode(short_url)
    if not decoded:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Invalid short url"
        )

    cached_url = await get_url(short_url, redis)
    if cached_url is not None:
        return RedirectResponse(url=cached_url, status_code=status.HTTP_302_FOUND)

    url_id = decoded[0]
    url = await run_in_threadpool(session.get, Url, url_id)
    if not url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="URL not found"
        )

    await set_url(url.full_url, short_url, redis)
    return RedirectResponse(url=url.full_url, status_code=status.HTTP_302_FOUND)
