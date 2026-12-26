from __future__ import annotations

from doctorvash.config import load_settings
from doctorvash.database.engine import DatabaseManager
from doctorvash.services.cache import CacheBus
from doctorvash.services.dm_concierge import SlidingWindowDMRateLimiter
from doctorvash.web.app import create_web_app

_settings = load_settings()
_db = DatabaseManager(_settings.database_url)
_cache_bus = CacheBus(_settings.redis_url)
_dm_limiter = SlidingWindowDMRateLimiter()

app = create_web_app(
    settings=_settings,
    db=_db,
    cache_bus=_cache_bus,
    dm_rate_limiter=_dm_limiter,
)
