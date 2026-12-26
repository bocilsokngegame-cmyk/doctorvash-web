from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import pytest_asyncio

from doctorvash.config import Settings
from doctorvash.database.engine import DatabaseManager
from doctorvash.services.cache import CacheBus
from doctorvash.services.dm_concierge import SlidingWindowDMRateLimiter
from doctorvash.web.app import create_web_app


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    data_dir = tmp_path / "data"
    uploads_dir = data_dir / "uploads"
    data_dir.mkdir(parents=True, exist_ok=True)
    uploads_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        discord_token="",
        discord_client_id="",
        discord_client_secret="",
        owner_discord_id="900000000000000001",
        session_secret="test-secret-noir-concierge-1234567890",
        database_url=f"sqlite+aiosqlite:///{(data_dir / 'test_vash.db').as_posix()}",
        redis_url="",
        demo_mode=True,
        data_dir=data_dir,
        uploads_dir=uploads_dir,
    )


@pytest_asyncio.fixture
async def db_manager(test_settings: Settings):
    db = DatabaseManager(test_settings.database_url)
    await db.init_db(seed_demo=True)
    yield db
    await db.close()


@pytest_asyncio.fixture
async def cache_bus():
    bus = CacheBus("")
    await bus.start()
    yield bus
    await bus.close()


@pytest_asyncio.fixture
async def web_client(test_settings: Settings, db_manager: DatabaseManager, cache_bus: CacheBus):
    app = create_web_app(
        settings=test_settings,
        db=db_manager,
        cache_bus=cache_bus,
        dm_rate_limiter=SlidingWindowDMRateLimiter(),
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
