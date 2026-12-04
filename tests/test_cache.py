from fastapi import status
from redis.asyncio import Redis
from sqlmodel import Session

from app.config import get_settings
from app.models import Url
from app.services.cache import get_url, set_url


class TestCacheSetUrl:
    async def test_set_url_stores_value_in_redis(self, fake_redis: Redis):
        short_code = "abc123"
        original_url = "https://example.com/very/long/path?query=1"

        await set_url(original_url, short_code, fake_redis)

        stored = await fake_redis.get(f"url:{short_code}")
        assert stored == original_url

    async def test_set_url_applies_ttl_from_settings(self, fake_redis: Redis):
        short_code = "def456"
        original_url = "https://example.com/page"

        await set_url(original_url, short_code, fake_redis)

        ttl = await fake_redis.ttl(f"url:{short_code}")
        expected_ttl = get_settings().CACHE_TTL_SECONDS
        assert 0 < ttl <= expected_ttl

    async def test_set_url_overwrites_existing_value(self, fake_redis: Redis):
        short_code = "ghi789"
        url_v1 = "https://example.com/v1"
        url_v2 = "https://example.com/v2"

        await set_url(url_v1, short_code, fake_redis)
        await set_url(url_v2, short_code, fake_redis)

        stored = await fake_redis.get(f"url:{short_code}")
        assert stored == url_v2


class TestCacheGetUrl:
    async def test_get_url_returns_none_for_missing_key(self, fake_redis: Redis):
        result = await get_url("nonexistent", fake_redis)
        assert result is None

    async def test_get_url_returns_cached_value(self, fake_redis: Redis):
        short_code = "jkl012"
        original_url = "https://example.com/cached/page"

        await set_url(original_url, short_code, fake_redis)

        result = await get_url(short_code, fake_redis)
        assert result == original_url


class TestCacheTTLExpiration:
    async def test_cache_miss_after_ttl_expires(self, fake_redis: Redis):
        short_code = "mno345"
        original_url = "https://example.com/expiring"

        await set_url(original_url, short_code, fake_redis)

        assert await fake_redis.exists(f"url:{short_code}") == 1
        initial_ttl = await fake_redis.ttl(f"url:{short_code}")
        assert initial_ttl > 0

        expired = await fake_redis.expire(f"url:{short_code}", 0)
        assert expired is True

        result = await get_url(short_code, fake_redis)
        assert result is None

    async def test_set_url_resets_ttl_on_overwrite(self, fake_redis: Redis):
        short_code = "pqr678"
        url_v1 = "https://example.com/old"
        url_v2 = "https://example.com/new"

        await set_url(url_v1, short_code, fake_redis)

        await fake_redis.expire(f"url:{short_code}", 10)

        await set_url(url_v2, short_code, fake_redis)
        ttl_after_second = await fake_redis.ttl(f"url:{short_code}")

        assert ttl_after_second > 10


class TestCacheKeyIsolation:
    async def test_different_short_codes_have_separate_keys(self, fake_redis: Redis):
        code_a = "aaa111"
        code_b = "bbb222"
        url_a = "https://example.com/a"
        url_b = "https://example.com/b"

        await set_url(url_a, code_a, fake_redis)
        await set_url(url_b, code_b, fake_redis)

        val_a = await get_url(code_a, fake_redis)
        val_b = await get_url(code_b, fake_redis)

        assert val_a == url_a
        assert val_b == url_b
        assert val_a != val_b


class TestCacheEdgeCases:
    async def test_set_url_with_special_characters_in_url(self, fake_redis: Redis):
        short_code = "special"
        original_url = (
            "https://example.com/path?key=value&foo=bar#section&encoded=%2F%3D%26"
        )

        await set_url(original_url, short_code, fake_redis)

        stored = await get_url(short_code, fake_redis)
        assert stored == original_url


class TestCacheIntegration:
    async def test_redirect_uses_cache_hit_without_db_query(self, client, db_engine):
        created = client.post(
            "/urls/", json={"full_url": "https://example.com/int"}
        ).json()
        short_code = created["short_code"]
        url_id = created["id"]

        response_1 = client.get(f"/url/{short_code}", follow_redirects=False)
        assert response_1.status_code == status.HTTP_302_FOUND
        assert response_1.headers["location"] == "https://example.com/int"

        with Session(db_engine) as session:
            url_record = session.get(Url, url_id)
            if url_record:
                session.delete(url_record)
                session.commit()

        response_2 = client.get(f"/url/{short_code}", follow_redirects=False)
        assert response_2.status_code == status.HTTP_302_FOUND
        assert response_2.headers["location"] == "https://example.com/int"

    async def test_cache_key_exists_after_first_request(
        self, client, fake_redis: Redis
    ):
        created = client.post(
            "/urls/", json={"full_url": "https://example.com/keycheck"}
        ).json()
        short_code = created["short_code"]

        client.get(f"/url/{short_code}", follow_redirects=False)

        assert await fake_redis.exists(f"url:{short_code}") == 1


class TestCacheEnvIsolation:
    async def test_cache_ttl_is_read_from_test_env_not_user_dotenv(
        self, fake_redis: Redis
    ):
        expected = 60
        actual = get_settings().CACHE_TTL_SECONDS
        assert actual == expected
