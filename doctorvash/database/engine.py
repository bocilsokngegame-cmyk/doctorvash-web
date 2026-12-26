from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from doctorvash.database.models import Base, GuildConfig

DEMO_GUILD_ID = "100000000000000001"
DEMO_STANDARD_GUILD_ID = "100000000000000002"


def normalize_database_url(raw_url: str) -> tuple[str, dict[str, Any]]:
    """Normalize SQLite and cloud PostgreSQL (Neon/Supabase/Railway/Vercel) URLs for async drivers."""
    url = raw_url.strip()
    if url.startswith("sqlite"):
        return url, {"check_same_thread": False}

    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    connect_args: dict[str, Any] = {}
    if url.startswith("postgresql+asyncpg://"):
        parts = urlsplit(url)
        kept_params: list[tuple[str, str]] = []
        ssl_mode: str | None = None
        for k, v in parse_qsl(parts.query, keep_blank_values=True):
            kl = k.lower()
            if kl == "sslmode":
                ssl_mode = v.lower()
                continue
            if kl in {"channel_binding", "pgbouncer", "options"}:
                continue
            kept_params.append((k, v))
        if ssl_mode and ssl_mode != "disable":
            connect_args["ssl"] = "require"
        # PgBouncer / Supabase / Neon transaction pooler compatibility
        connect_args["statement_cache_size"] = 0
        url = urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(kept_params), parts.fragment)
        )

    return url, connect_args


class DatabaseManager:
    """Manages async SQLAlchemy engine, sessions, pragmas, and schema initialization."""

    def __init__(self, database_url: str, *, echo: bool = False) -> None:
        normalized_url, connect_args = normalize_database_url(database_url)
        self.database_url = normalized_url
        self._initialized = False
        self._ensure_sqlite_dir(normalized_url)

        engine_kwargs: dict[str, Any] = {
            "echo": echo,
            "future": True,
            "connect_args": connect_args,
        }
        if normalized_url.startswith("postgresql"):
            engine_kwargs["pool_pre_ping"] = True
            if os.getenv("VERCEL"):
                engine_kwargs["poolclass"] = NullPool

        self.engine: AsyncEngine = create_async_engine(normalized_url, **engine_kwargs)
        if normalized_url.startswith("sqlite"):
            @event.listens_for(self.engine.sync_engine, "connect")
            def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA journal_mode=WAL;")
                cursor.execute("PRAGMA foreign_keys=ON;")
                cursor.close()

        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
            class_=AsyncSession,
        )

    @property
    def dialect_name(self) -> str:
        return self.engine.dialect.name

    @staticmethod
    def _ensure_sqlite_dir(database_url: str) -> None:
        if database_url.startswith("sqlite") and ":///" in database_url:
            path_part = database_url.split(":///", 1)[1].split("?", 1)[0]
            if path_part and path_part != ":memory:":
                try:
                    Path(path_part).resolve().parent.mkdir(parents=True, exist_ok=True)
                except OSError:
                    pass

    async def init_db(self, *, seed_demo: bool = False) -> None:
        if self._initialized:
            return
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        if seed_demo:
            await self.seed_demo_guilds()
        self._initialized = True

    async def seed_demo_guilds(self) -> None:
        async with self.session() as db:
            res = await db.execute(select(GuildConfig).where(GuildConfig.id == DEMO_GUILD_ID))
            if res.scalar_one_or_none() is None:
                db.add(
                    GuildConfig(
                        id=DEMO_GUILD_ID,
                        name="Istana Agung Doctorvash",
                        welcome_enabled=True,
                        welcome_channel_id="200000000000000001",
                        welcome_use_card=True,
                        welcome_use_embed=True,
                        auto_role_enabled=True,
                        auto_role_human_ids='["300000000000000001"]',
                        sticky_roles_enabled=True,
                        leveling_enabled=True,
                        economy_enabled=True,
                    )
                )
            res2 = await db.execute(select(GuildConfig).where(GuildConfig.id == DEMO_STANDARD_GUILD_ID))
            if res2.scalar_one_or_none() is None:
                db.add(
                    GuildConfig(
                        id=DEMO_STANDARD_GUILD_ID,
                        name="Kediaman Noir Pratinjau",
                        welcome_enabled=True,
                        welcome_channel_id="200000000000000001",
                    )
                )
            await db.commit()

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.session_factory() as db:
            yield db

    async def close(self) -> None:
        await self.engine.dispose()
        self._initialized = False
