from math import ceil
from pathlib import Path
from time import time
from uuid import uuid4

from fastapi import HTTPException, Request, status
from redis.asyncio import Redis

from app.config import get_settings

LUA_SCRIPT_PATH = Path(__file__).parent / "lua" / "rate_limiter.lua"
LUA_SCRIPT_CODE = LUA_SCRIPT_PATH.read_text(encoding="utf-8")
RATE_LIMIT_RESPONSE = {
    status.HTTP_429_TOO_MANY_REQUESTS: {
        "description": "Too many requests",
        "headers": {
            "Retry-After": {
                "description": "Seconds to wait before making a new request",
                "schema": {"type": "integer"},
            }
        },
    }
}


class RateLimiter:
    def __init__(self, redis: Redis) -> None:
        self._script = redis.register_script(LUA_SCRIPT_CODE)
        self._window = get_settings().WINDOW_LIFETIME_SECONDS * 1000
        self._limit = get_settings().REQUESTS_PER_WINDOW

    async def acquire(self, key: str) -> None:
        now_ms = int(time() * 1000)
        allowed, *rest = await self._script(
            keys=[f"ratelimit:{key}"],
            args=[now_ms, self._window, self._limit, f"{now_ms}-{uuid4().hex}"],
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests",
                headers={"Retry-After": str(ceil(rest[0] / 1000))},
            )


def get_limiter(request: Request):
    return request.app.state.limiter


async def rate_limit(request: Request) -> None:
    client_host = request.client.host if request.client else "unknown"
    await get_limiter(request).acquire(client_host)
