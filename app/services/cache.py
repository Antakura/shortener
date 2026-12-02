from redis.asyncio import Redis

from app.config import get_settings


async def set_url(url: str, short_url: str, redis: Redis):
    await redis.set(f"url:{short_url}", url, ex=get_settings().CACHE_TTL_SECONDS)


async def get_url(short_url: str, redis: Redis) -> str | None:
    return await redis.get(f"url:{short_url}")
