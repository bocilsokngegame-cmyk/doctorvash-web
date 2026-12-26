from __future__ import annotations

import secrets
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import selectinload

from doctorvash.database.engine import DEMO_GUILD_ID, DEMO_STANDARD_GUILD_ID
from doctorvash.database.models import (
    CustomCommand,
    DMAuditLog,
    GuildConfig,
    RedeemCode,
    RolePanel,
    RoleReward,
    ShopItem,
    SocialSubscription,
)
from doctorvash.database.repositories import get_or_create_guild_config, parse_json_list
from doctorvash.services.tier_guard import is_guild_premium
from doctorvash.utils.security import has_manage_guild
from doctorvash.web.deps import (
    SESSION_COOKIE_NAME,
    encode_session_cookie,
    get_optional_session,
    is_owner_session,
    require_guild_admin,
    require_owner,
)

router = APIRouter()


def _render_ctx(request: Request, **extra: Any) -> dict[str, Any]:
    sess = get_optional_session(request)
    settings = request.app.state.settings
    ctx: dict[str, Any] = {
        "request": request,
        "session": sess,
        "settings": settings,
        "is_owner": is_owner_session(request, sess),
        "bot_invite_url": settings.bot_invite_url,
        "oauth_configured": settings.oauth_configured,
    }
    ctx.update(extra)
    return ctx


@router.get("/", response_class=HTMLResponse)
async def landing_page(request: Request):
    templates = request.app.state.templates
    return templates.TemplateResponse(request, "landing.html", _render_ctx(request, page_title="The Grand Lobby"))


@router.get("/auth/login")
async def auth_login(request: Request):
    settings = request.app.state.settings
    if not settings.oauth_configured:
        if settings.demo_mode:
            return RedirectResponse(url="/auth/demo", status_code=302)
        raise HTTPException(
            status_code=503,
            detail="Discord OAuth2 belum dikonfigurasi pada .env (DISCORD_CLIENT_ID & DISCORD_CLIENT_SECRET).",
        )
    state = secrets.token_urlsafe(24)
    url = request.app.state.discord_rest.build_oauth_authorize_url(state)
    resp = RedirectResponse(url=url, status_code=302)
    resp.set_cookie("vash_oauth_state", state, max_age=300, httponly=True, samesite="lax")
    return resp


@router.get("/auth/demo")
async def auth_demo(request: Request):
    settings = request.app.state.settings
    if not settings.demo_mode:
        raise HTTPException(status_code=403, detail="Mode pratinjau lokal dinonaktifkan.")
    demo_payload = {
        "user_id": settings.owner_discord_id or "900000000000000001",
        "username": "Tuan Bangsawan (Pratinjau)",
        "avatar_url": None,
        "is_demo": True,
        "guilds": [
            {
                "id": DEMO_GUILD_ID,
                "name": "Istana Agung Doctorvash",
                "icon": None,
                "owner": True,
                "permissions": str(0x8 | 0x20),
            },
            {
                "id": DEMO_STANDARD_GUILD_ID,
                "name": "Kediaman Noir Pratinjau",
                "icon": None,
                "owner": True,
                "permissions": str(0x20),
            },
        ],
    }
    resp = RedirectResponse(url="/servers", status_code=302)
    resp.set_cookie(
        SESSION_COOKIE_NAME,
        encode_session_cookie(request, demo_payload),
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24,
    )
    return resp


@router.get("/auth/callback")
async def auth_callback(request: Request, code: str | None = None, state: str | None = None):
    if not code:
        return RedirectResponse(url="/", status_code=302)
    cookie_state = request.cookies.get("vash_oauth_state")
    if cookie_state and state != cookie_state:
        raise HTTPException(status_code=400, detail="OAuth state tidak sepadan.")

    rest = request.app.state.discord_rest
    token_data = await rest.exchange_code(code)
    access_token = token_data["access_token"]
    user = await rest.get_oauth_user(access_token)
    guilds = await rest.get_oauth_guilds(access_token)

    manageable = [
        {
            "id": str(g["id"]),
            "name": g["name"],
            "icon": g.get("icon"),
            "owner": bool(g.get("owner", False)),
            "permissions": str(g.get("permissions", "0")),
        }
        for g in guilds
        if g.get("owner") or has_manage_guild(g.get("permissions", 0))
    ]
    avatar_hash = user.get("avatar")
    avatar_url = (
        f"https://cdn.discordapp.com/avatars/{user['id']}/{avatar_hash}.png?size=256"
        if avatar_hash
        else None
    )
    session_payload = {
        "user_id": str(user["id"]),
        "username": user.get("global_name") or user.get("username") or "Tamu",
        "avatar_url": avatar_url,
        "guilds": manageable,
        "is_demo": False,
    }
    resp = RedirectResponse(url="/servers", status_code=302)
    resp.delete_cookie("vash_oauth_state")
    resp.set_cookie(
        SESSION_COOKIE_NAME,
        encode_session_cookie(request, session_payload),
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
    )
    return resp


@router.get("/auth/logout")
async def auth_logout():
    resp = RedirectResponse(url="/", status_code=302)
    resp.delete_cookie(SESSION_COOKIE_NAME)
    return resp


@router.get("/servers", response_class=HTMLResponse)
async def servers_page(request: Request):
    sess = get_optional_session(request)
    if sess is None:
        return RedirectResponse(url="/auth/login", status_code=302)

    guild_ids = [str(g["id"]) for g in sess.guilds]
    cfg_map: dict[str, GuildConfig] = {}
    if guild_ids:
        async with request.app.state.db.session() as db:
            rows = (
                await db.execute(select(GuildConfig).where(GuildConfig.id.in_(guild_ids)))
            ).scalars().all()
            cfg_map = {r.id: r for r in rows}

    rest = request.app.state.discord_rest
    cards = []
    for g in sess.guilds:
        gid = str(g["id"])
        cfg = cfg_map.get(gid)
        bot_present = (
            gid.startswith("10000000000000000")
            or cfg is not None
            or await rest.is_bot_in_guild(gid)
        )
        icon_hash = g.get("icon")
        icon_url = (
            f"https://cdn.discordapp.com/icons/{gid}/{icon_hash}.png?size=128"
            if icon_hash
            else None
        )
        cards.append(
            {
                "id": gid,
                "name": g["name"],
                "icon_url": icon_url,
                "is_premium": is_guild_premium(cfg),
                "bot_present": bot_present,
            }
        )

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "servers.html",
        _render_ctx(request, page_title="Pilih Kediaman", servers=cards),
    )


@router.get("/dashboard/{guild_id}", response_class=HTMLResponse)
async def dashboard_page(request: Request, guild_id: str, tab: str = "overview"):
    sess = get_optional_session(request)
    if sess is None:
        return RedirectResponse(url="/auth/login", status_code=302)
    _, guild_entry = require_guild_admin(request, guild_id)

    async with request.app.state.db.session() as db:
        cfg = await get_or_create_guild_config(db, guild_id, name=guild_entry.get("name"))
        panels = (
            await db.execute(
                select(RolePanel)
                .options(selectinload(RolePanel.items))
                .where(RolePanel.guild_id == guild_id)
                .order_by(desc(RolePanel.id))
            )
        ).scalars().all()
        dm_logs = (
            await db.execute(
                select(DMAuditLog)
                .where(DMAuditLog.guild_id == guild_id)
                .order_by(desc(DMAuditLog.created_at))
                .limit(20)
            )
        ).scalars().all()
        custom_cmds = (
            await db.execute(
                select(CustomCommand).where(CustomCommand.guild_id == guild_id).order_by(CustomCommand.trigger)
            )
        ).scalars().all()
        feeds = (
            await db.execute(
                select(SocialSubscription).where(SocialSubscription.guild_id == guild_id)
            )
        ).scalars().all()
        rewards = (
            await db.execute(
                select(RoleReward).where(RoleReward.guild_id == guild_id).order_by(RoleReward.level)
            )
        ).scalars().all()
        shop_items = (
            await db.execute(select(ShopItem).where(ShopItem.guild_id == guild_id))
        ).scalars().all()
        await db.commit()

    rest = request.app.state.discord_rest
    channels = await rest.get_guild_channels(guild_id)
    roles = await rest.get_guild_roles(guild_id)

    premium = is_guild_premium(cfg)
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        _render_ctx(
            request,
            page_title=f"Dashboard — {cfg.name or guild_entry['name']}",
            guild=guild_entry,
            cfg=cfg,
            is_premium=premium,
            active_tab=tab,
            channels=channels,
            roles=roles,
            panels=panels,
            dm_logs=dm_logs,
            custom_cmds=custom_cmds,
            feeds=feeds,
            rewards=rewards,
            shop_items=shop_items,
            human_autoroles=parse_json_list(cfg.auto_role_human_ids),
            bot_autoroles=parse_json_list(cfg.auto_role_bot_ids),
            bad_words_csv=", ".join(parse_json_list(cfg.bad_words_json)),
            regex_lines="\n".join(parse_json_list(cfg.automod_regex_json)),
        ),
    )


@router.get("/redeem", response_class=HTMLResponse)
async def redeem_page(request: Request):
    sess = get_optional_session(request)
    manageable = sess.guilds if sess else []
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "redeem.html",
        _render_ctx(
            request,
            page_title="Penukaran Kunci Royal Suite",
            manageable_guilds=manageable,
        ),
    )


@router.get("/admin/keys", response_class=HTMLResponse)
async def admin_keys_page(request: Request):
    sess = get_optional_session(request)
    if sess is None:
        return RedirectResponse(url="/auth/login", status_code=302)
    require_owner(request)

    async with request.app.state.db.session() as db:
        keys = (
            await db.execute(select(RedeemCode).order_by(desc(RedeemCode.created_at)).limit(50))
        ).scalars().all()
        prem_guilds = (
            await db.execute(select(GuildConfig).where(GuildConfig.is_premium.is_(True)))
        ).scalars().all()

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "admin_keys.html",
        _render_ctx(
            request,
            page_title="Brankas Kunci Emas (Owner)",
            keys=keys,
            prem_guilds=prem_guilds,
        ),
    )
