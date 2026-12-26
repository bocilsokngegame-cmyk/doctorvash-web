from __future__ import annotations

import importlib
import io
import sys
from pathlib import Path

import httpx
import pytest
from PIL import Image

from doctorvash.config import load_settings
from doctorvash.database.engine import DEMO_GUILD_ID, normalize_database_url
from doctorvash.services.image_engine import render_welcome_card_async


def test_web_repo_has_no_discord_py_dependency():
    assert importlib.util.find_spec("discord") is None or "doctorvash.bot" not in sys.modules
    assert importlib.util.find_spec("doctorvash.bot") is None


def test_normalize_cloud_postgres_urls():
    neon_url = (
        "postgres://neondb_owner:secret@ep-cool-hall.us-east-2.aws.neon.tech/"
        "neondb?sslmode=require&channel_binding=require"
    )
    norm, connect_args = normalize_database_url(neon_url)
    assert norm.startswith("postgresql+asyncpg://")
    assert "sslmode" not in norm
    assert connect_args["ssl"] == "require"
    assert connect_args["statement_cache_size"] == 0


def test_vercel_serverless_settings_use_tmp_and_auto_urls(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "doctorvash-web.vercel.app")
    monkeypatch.delenv("PUBLIC_WEB_URL", raising=False)
    monkeypatch.delenv("DISCORD_REDIRECT_URI", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    s = load_settings()
    assert s.public_web_url == "https://doctorvash-web.vercel.app"
    assert s.discord_redirect_uri == "https://doctorvash-web.vercel.app/auth/callback"
    assert s.data_dir.is_dir()


@pytest.mark.asyncio
async def test_vercel_api_index_entrypoint(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{(tmp_path / 'vercel.db').as_posix()}")
    monkeypatch.setenv("DEMO_MODE", "true")

    if "api.index" in sys.modules:
        del sys.modules["api.index"]
    api_mod = importlib.import_module("api.index")

    transport = httpx.ASGITransport(app=api_mod.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://vercel.test") as client:
        card = await client.get("/api/guilds/demo/preview/welcome.png?force_tier=royal")
        assert card.status_code == 200
        assert card.headers["content-type"].startswith("image/png")
        assert card.content.startswith(b"\x89PNG\r\n\x1a\n")

        health = await client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["ok"] is True

        home = await client.get("/")
        assert home.status_code == 200
        assert "doctorvash" in home.text


@pytest.mark.asyncio
async def test_upload_bg_stores_base64_webp_and_renders(web_client):
    await web_client.get("/auth/demo", follow_redirects=False)

    img = Image.new("RGB", (320, 180), color=(42, 42, 46))
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    res = await web_client.post(
        f"/api/guilds/{DEMO_GUILD_ID}/upload-bg?target=welcome",
        files={"file": ("bg.png", buf.getvalue(), "image/png")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["url"].startswith("data:image/webp;base64,")

    rendered = await render_welcome_card_async(
        username="Tamu Vercel",
        server_name="Istana Cloud",
        member_count=10,
        bg_url=data["url"],
    )
    assert rendered.startswith(b"\x89PNG\r\n\x1a\n")
