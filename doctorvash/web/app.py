from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from doctorvash.config import Settings
from doctorvash.database.engine import DatabaseManager
from doctorvash.services.cache import CacheBus
from doctorvash.services.discord_rest import DiscordRestClient
from doctorvash.services.dm_concierge import SlidingWindowDMRateLimiter
from doctorvash.web.routes_api import router as api_router
from doctorvash.web.routes_pages import router as pages_router

WEB_DIR = Path(__file__).resolve().parent


def create_web_app(
    *,
    settings: Settings,
    db: DatabaseManager,
    cache_bus: CacheBus,
    dm_rate_limiter: SlidingWindowDMRateLimiter | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await db.init_db(seed_demo=settings.demo_mode)
        await cache_bus.start()
        yield

    app = FastAPI(
        title="doctorvash — Noir Concierge Web Dashboard",
        version="1.0.0",
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def _ensure_serverless_db_ready(request, call_next):
        if not db._initialized:
            await db.init_db(seed_demo=settings.demo_mode)
        return await call_next(request)

    settings.ensure_dirs()

    app.state.settings = settings
    app.state.db = db
    app.state.cache_bus = cache_bus
    app.state.dm_rate_limiter = dm_rate_limiter or SlidingWindowDMRateLimiter()
    app.state.discord_rest = DiscordRestClient(
        bot_token=settings.discord_token,
        client_id=settings.discord_client_id,
        client_secret=settings.discord_client_secret,
        redirect_uri=settings.discord_redirect_uri,
        cache_bus=cache_bus,
    )
    app.state.templates = Jinja2Templates(directory=str(WEB_DIR / "templates"))

    app.mount("/static", StaticFiles(directory=str(WEB_DIR / "static")), name="static")
    if settings.uploads_dir.is_dir():
        app.mount("/uploads", StaticFiles(directory=str(settings.uploads_dir)), name="uploads")

    @app.get("/api/health")
    async def health_check():
        await db.init_db(seed_demo=settings.demo_mode)
        return {
            "ok": True,
            "service": "doctorvash-web",
            "database": db.dialect_name,
            "oauth_configured": settings.oauth_configured,
            "public_web_url": settings.public_web_url,
        }

    app.include_router(pages_router)
    app.include_router(api_router)
    return app
