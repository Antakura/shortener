from app.database import RedisDep
from app.config import get_settings

settings = get_settings()

async def set_url(url: str, short_url: str, redis: RedisDep):
    await redis.set(f"url:{short_url}", url, ex=settings.CACHE_TTL_SECONDS)

async def get_url(short_url: str, redis: RedisDep) -> str:
    return await redis.get(f"url:{short_url}")