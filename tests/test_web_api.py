from __future__ import annotations

import pytest

from doctorvash.database.engine import DEMO_GUILD_ID
from doctorvash.services.redeem_service import generate_redeem_code


@pytest.mark.asyncio
async def test_public_pages_and_demo_dashboard_flow(web_client, db_manager):
    # 1. Landing Page & Redeem Page
    res_home = await web_client.get("/")
    assert res_home.status_code == 200
    assert "Noir Concierge" in res_home.text
    assert "Masuk ke Meja Resepsionis" in res_home.text

    res_redeem = await web_client.get("/redeem")
    assert res_redeem.status_code == 200
    assert "Aktifkan Royal Suite" in res_redeem.text

    # 2. Authenticate via Demo Mode (/auth/demo)
    res_auth = await web_client.get("/auth/demo", follow_redirects=False)
    assert res_auth.status_code == 302
    assert res_auth.headers["location"] == "/servers"

    # 3. Servers selector & Dashboard page
    res_servers = await web_client.get("/servers")
    assert res_servers.status_code == 200
    assert "Istana Agung Doctorvash" in res_servers.text

    res_dash = await web_client.get(f"/dashboard/{DEMO_GUILD_ID}")
    assert res_dash.status_code == 200
    assert "Editor Sambutan" in res_dash.text

    # 4. Unauthorized guild returns 403
    res_forbidden = await web_client.patch(
        "/api/guilds/999999999999999999/config",
        json={"prefix": "?"},
    )
    assert res_forbidden.status_code == 403

    # 5. Live PNG Previews return valid PNGs
    png_welcome = await web_client.get(f"/api/guilds/{DEMO_GUILD_ID}/preview/welcome.png")
    assert png_welcome.status_code == 200
    assert png_welcome.headers["content-type"] == "image/png"
    assert png_welcome.content.startswith(b"\x89PNG\r\n\x1a\n")

    png_rank = await web_client.get(f"/api/guilds/{DEMO_GUILD_ID}/preview/rank.png")
    assert png_rank.status_code == 200
    assert png_rank.content.startswith(b"\x89PNG\r\n\x1a\n")

    # 6. Standard guild clamps Royal Suite font, then Redeem unlocks it
    patch_std = await web_client.patch(
        f"/api/guilds/{DEMO_GUILD_ID}/config",
        json={"welcome_font_family": "calligraphy", "prefix": "v!"},
    )
    assert patch_std.status_code == 200
    assert patch_std.json()["is_premium"] is False
    assert patch_std.json()["welcome_font_family"] == "serif"

    # Generate key via DB and redeem via HTTP POST /api/redeem
    async with db_manager.session() as session:
        code, _ = await generate_redeem_code(
            session, created_by_user_id="900000000000000001", duration_days=30
        )

    res_redeem_api = await web_client.post(
        "/api/redeem",
        json={"guild_id": DEMO_GUILD_ID, "code": code},
    )
    assert res_redeem_api.status_code == 200
    assert res_redeem_api.json()["ok"] is True

    # Now calligraphy font persists!
    patch_royal = await web_client.patch(
        f"/api/guilds/{DEMO_GUILD_ID}/config",
        json={"welcome_font_family": "calligraphy"},
    )
    assert patch_royal.status_code == 200
    assert patch_royal.json()["is_premium"] is True
    assert patch_royal.json()["welcome_font_family"] == "calligraphy"

    # Double-redeem via HTTP fails cleanly
    res_reuse = await web_client.post(
        "/api/redeem",
        json={"guild_id": DEMO_GUILD_ID, "code": code},
    )
    assert res_reuse.status_code == 400
