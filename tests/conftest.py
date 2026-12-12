import pytest
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app.database import RedisDep, get_redis, get_session
from app.main import app
from app.services.rate_limiter import RateLimiter, rate_limit

_TEST_ENV = {
    "SECRET_KEY": "test-secret-key",
    "BASE_URL": "http://127.0.0.1:8000",
    "DATABASE_NAME": "db.sqlite3",
    "REDIS_URL": "redis://127.0.0.1:6379/15",
    "CACHE_TTL_SECONDS": "60",
}


@pytest.fixture(autouse=True)
def _clean_test_env(monkeypatch: pytest.MonkeyPatch):
    from app.config import get_settings

    for key, value in _TEST_ENV.items():
        monkeypatch.setenv(key, value)

    get_settings.cache_clear()


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def fake_redis_server():
    server = FakeServer()
    yield server


@pytest.fixture()
def client(db_engine, fake_redis_server):

    def override_get_session():
        with Session(db_engine) as session:
            yield session

    async def override_get_redis_client():
        client = FakeRedis(server=fake_redis_server, decode_responses=True)
        try:
            yield client
        finally:
            await client.aclose()

    def override_get_limiter(redis_client: RedisDep):
        return RateLimiter(redis=redis_client)

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_redis] = override_get_redis_client
    app.dependency_overrides[rate_limit] = override_get_limiter
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
async def fake_redis(fake_redis_server):
    client = FakeRedis(server=fake_redis_server, decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()
