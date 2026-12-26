from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

import redis.asyncio as aioredis

logger = logging.getLogger("doctorvash.cache")

EventCallback = Callable[[str, dict[str, Any]], Awaitable[None]]


class CacheBus:
    """Dual-mode cache & pub/sub event bus (Redis when available, in-memory TTL fallback)."""

    def __init__(self, redis_url: str = "") -> None:
        self.redis_url = redis_url.strip()
        self._redis: aioredis.Redis | None = None
        self._memory: dict[str, tuple[float, str]] = {}
        self._subscribers: list[EventCallback] = []
        self._listener_task: asyncio.Task[None] | None = None
        self._started: bool = False

    async def start(self) -> None:
        if self._started:
            return
        self._started = True
        if not self.redis_url:
            logger.info("CacheBus berjalan dalam mode memori lokal (tanpa Redis).")
            return
        try:
            client = aioredis.from_url(self.redis_url, decode_responses=True)
            await client.ping()
            self._redis = client
            self._listener_task = asyncio.create_task(self._redis_pubsub_loop())
            logger.info("CacheBus terhubung ke Redis dengan sukses.")
        except Exception as exc:
            logger.warning("Redis tidak dapat dijangkau (%s); beralih ke cache memori lokal.", exc)
            self._redis = None

    async def close(self) -> None:
        self._started = False
        if self._listener_task:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
        if self._redis:
            await self._redis.aclose()
            self._redis = None

    async def _redis_pubsub_loop(self) -> None:
        if not self._redis:
            return
        pubsub = self._redis.pubsub()
        await pubsub.subscribe("doctorvash:events")
        try:
            async for message in pubsub.listen():
                if message.get("type") != "message":
                    continue
                try:
                    envelope = json.loads(message["data"])
                    await self._dispatch_local(
                        envelope.get("event", ""), envelope.get("payload", {})
                    )
                except Exception as exc:
                    logger.exception("Gagal memproses pesan Redis pubsub: %s", exc)
        finally:
            await pubsub.unsubscribe("doctorvash:events")
            await pubsub.aclose()

    def subscribe(self, callback: EventCallback) -> None:
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    async def _dispatch_local(self, event_type: str, payload: dict[str, Any]) -> None:
        for callback in list(self._subscribers):
            try:
                await callback(event_type, payload)
            except Exception as exc:
                logger.exception("Subscriber gagal menangani event %s: %s", event_type, exc)

    async def get_json(self, key: str) -> Any | None:
        if self._redis:
            raw = await self._redis.get(key)
            return json.loads(raw) if raw is not None else None
        entry = self._memory.get(key)
        if not entry:
            return None
        expires_at, raw = entry
        if time.monotonic() > expires_at:
            self._memory.pop(key, None)
            return None
        return json.loads(raw)

    async def set_json(self, key: str, value: Any, ttl: int = 120) -> None:
        raw = json.dumps(value, ensure_ascii=False, default=str)
        if self._redis:
            await self._redis.set(key, raw, ex=ttl)
            return
        self._memory[key] = (time.monotonic() + ttl, raw)

    async def delete(self, key: str) -> None:
        if self._redis:
            await self._redis.delete(key)
        self._memory.pop(key, None)

    async def invalidate_guild(self, guild_id: str) -> None:
        for prefix in ("guild_cfg:", "guild_channels:", "guild_roles:"):
            await self.delete(f"{prefix}{guild_id}")

    async def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        if self._redis:
            await self._redis.publish(
                "doctorvash:events",
                json.dumps({"event": event_type, "payload": payload}, ensure_ascii=False, default=str),
            )
            return
        await self._dispatch_local(event_type, payload)
