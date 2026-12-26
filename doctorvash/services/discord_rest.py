from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import httpx

from doctorvash.services.cache import CacheBus

DISCORD_API_BASE = "https://discord.com/api/v10"

DEMO_CHANNELS = [
    {"id": "200000000000000001", "name": "serambi-sambutan", "type": 0},
    {"id": "200000000000000002", "name": "aula-utama", "type": 0},
    {"id": "200000000000000003", "name": "catatan-penjaga", "type": 0},
    {"id": "200000000000000004", "name": "ruang-lencana", "type": 0},
    {"id": "200000000000000005", "name": "papan-bintang", "type": 0},
]

DEMO_ROLES = [
    {"id": "300000000000000001", "name": "Tamu Kehormatan", "color": 0xE5E5E5},
    {"id": "300000000000000002", "name": "Bangsawan Royal", "color": 0xF5F5F0},
    {"id": "300000000000000003", "name": "Penjaga Malam", "color": 0x8E8E93},
    {"id": "300000000000000004", "name": "Pelayan Otomatis", "color": 0x4A4A4F},
]


class DiscordRestClient:
    """Async httpx wrapper for Discord OAuth2 and Bot REST endpoints."""

    def __init__(
        self,
        *,
        bot_token: str,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        cache_bus: CacheBus | None = None,
    ) -> None:
        self.bot_token = bot_token.strip()
        self.client_id = client_id.strip()
        self.client_secret = client_secret.strip()
        self.redirect_uri = redirect_uri.strip()
        self.cache_bus = cache_bus

    def build_oauth_authorize_url(self, state: str) -> str:
        params = urlencode(
            {
                "client_id": self.client_id,
                "redirect_uri": self.redirect_uri,
                "response_type": "code",
                "scope": "identify guilds",
                "state": state,
            }
        )
        return f"https://discord.com/oauth2/authorize?{params}"

    async def exchange_code(self, code: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                f"{DISCORD_API_BASE}/oauth2/token",
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": self.redirect_uri,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            resp.raise_for_status()
            return resp.json()

    async def get_oauth_user(self, access_token: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(
                f"{DISCORD_API_BASE}/users/@me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.json()

    async def get_oauth_guilds(self, access_token: str) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(
                f"{DISCORD_API_BASE}/users/@me/guilds",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.json()

    async def is_bot_in_guild(self, guild_id: str) -> bool:
        cache_key = f"bot_in_guild:{guild_id}"
        if self.cache_bus is not None:
            cached = await self.cache_bus.get_json(cache_key)
            if isinstance(cached, bool):
                return cached
        if not self.bot_token:
            return False
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    f"{DISCORD_API_BASE}/guilds/{guild_id}",
                    headers={"Authorization": f"Bot {self.bot_token}"},
                )
                present = resp.status_code == 200
                if self.cache_bus is not None:
                    await self.cache_bus.set_json(cache_key, present, ttl=60)
                return present
        except Exception:
            return False

    async def get_guild_channels(self, guild_id: str) -> list[dict[str, Any]]:
        cache_key = f"guild_channels:{guild_id}"
        if self.cache_bus is not None:
            cached = await self.cache_bus.get_json(cache_key)
            if isinstance(cached, list):
                return cached
        if not self.bot_token or str(guild_id).startswith("10000000000000000"):
            return DEMO_CHANNELS
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{DISCORD_API_BASE}/guilds/{guild_id}/channels",
                    headers={"Authorization": f"Bot {self.bot_token}"},
                )
                if resp.status_code != 200:
                    return DEMO_CHANNELS
                raw = resp.json()
                text_channels = [
                    {"id": str(c["id"]), "name": c["name"], "type": c.get("type", 0)}
                    for c in raw
                    if c.get("type") in {0, 5}
                ]
                if self.cache_bus is not None:
                    await self.cache_bus.set_json(cache_key, text_channels, ttl=60)
                return text_channels
        except Exception:
            return DEMO_CHANNELS

    async def get_guild_roles(self, guild_id: str) -> list[dict[str, Any]]:
        cache_key = f"guild_roles:{guild_id}"
        if self.cache_bus is not None:
            cached = await self.cache_bus.get_json(cache_key)
            if isinstance(cached, list):
                return cached
        if not self.bot_token or str(guild_id).startswith("10000000000000000"):
            return DEMO_ROLES
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{DISCORD_API_BASE}/guilds/{guild_id}/roles",
                    headers={"Authorization": f"Bot {self.bot_token}"},
                )
                if resp.status_code != 200:
                    return DEMO_ROLES
                raw = resp.json()
                roles = [
                    {
                        "id": str(r["id"]),
                        "name": r["name"],
                        "color": r.get("color", 0),
                    }
                    for r in raw
                    if r.get("name") != "@everyone" and not r.get("managed", False)
                ]
                if self.cache_bus is not None:
                    await self.cache_bus.set_json(cache_key, roles, ttl=60)
                return roles
        except Exception:
            return DEMO_ROLES

    async def send_channel_message(
        self,
        channel_id: str,
        *,
        content: str | None = None,
        embed: dict[str, Any] | None = None,
        components: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        if not self.bot_token:
            return None
        payload: dict[str, Any] = {}
        if content:
            payload["content"] = content
        if embed:
            payload["embeds"] = [embed]
        if components:
            payload["components"] = components
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{DISCORD_API_BASE}/channels/{channel_id}/messages",
                json=payload,
                headers={"Authorization": f"Bot {self.bot_token}"},
            )
            resp.raise_for_status()
            return resp.json()

    async def send_dm(
        self,
        user_id: str,
        *,
        content: str | None = None,
        embed: dict[str, Any] | None = None,
        components: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        if not self.bot_token:
            return None
        async with httpx.AsyncClient(timeout=10.0) as client:
            ch_resp = await client.post(
                f"{DISCORD_API_BASE}/users/@me/channels",
                json={"recipient_id": str(user_id)},
                headers={"Authorization": f"Bot {self.bot_token}"},
            )
            ch_resp.raise_for_status()
            dm_channel_id = ch_resp.json()["id"]
            payload: dict[str, Any] = {}
            if content:
                payload["content"] = content
            if embed:
                payload["embeds"] = [embed]
            if components:
                payload["components"] = components
            msg_resp = await client.post(
                f"{DISCORD_API_BASE}/channels/{dm_channel_id}/messages",
                json=payload,
                headers={"Authorization": f"Bot {self.bot_token}"},
            )
            msg_resp.raise_for_status()
            return msg_resp.json()
