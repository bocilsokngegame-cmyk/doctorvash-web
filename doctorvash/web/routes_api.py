from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import selectinload

from doctorvash.database.models import (
    CustomCommand,
    DMAuditLog,
    RolePanel,
    RolePanelItem,
    RoleReward,
    ShopItem,
    SocialSubscription,
)
from doctorvash.database.repositories import dump_json_list, get_or_create_guild_config
from doctorvash.persona import ROYAL_SUITE_ACTIVATED_MESSAGE, vash_embed_dict
from doctorvash.services.dm_concierge import (
    DMOptOutError,
    DMRateLimitError,
    dispatch_concierge_dm,
)
from doctorvash.services.image_engine import render_rank_card_async, render_welcome_card_async
from doctorvash.services.redeem_service import (
    RedeemError,
    generate_redeem_code,
    redeem_code_atomic,
)
from doctorvash.services.tier_guard import (
    MAX_CUSTOM_COMMANDS_STANDARD,
    MAX_SOCIAL_FEEDS_PREMIUM,
    MAX_SOCIAL_FEEDS_STANDARD,
    TierLimitError,
    check_limit_or_raise,
    is_guild_premium,
    sanitize_guild_config_for_tier,
    validate_panel_creation_for_tier,
)
from doctorvash.utils.security import validate_external_image_url
from doctorvash.web.deps import require_guild_admin, require_owner, require_session, user_can_manage_guild

router = APIRouter(prefix="/api")

_ALLOWED_UPLOAD_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
_MAX_UPLOAD_BYTES = 5 * 1024 * 1024

_UPDATABLE_GUILD_FIELDS = {
    "prefix",
    "welcome_enabled",
    "welcome_channel_id",
    "welcome_message",
    "welcome_use_embed",
    "welcome_use_card",
    "welcome_bg_url",
    "welcome_card_title",
    "welcome_card_subtitle",
    "welcome_font_family",
    "welcome_text_color",
    "welcome_frame_color",
    "embed_accent_color",
    "message_accent_color",
    "goodbye_enabled",
    "goodbye_channel_id",
    "goodbye_message",
    "goodbye_use_embed",
    "goodbye_use_card",
    "goodbye_bg_url",
    "auto_role_enabled",
    "auto_role_human_ids",
    "auto_role_bot_ids",
    "auto_role_delay_sec",
    "sticky_roles_enabled",
    "welcome_dm_enabled",
    "welcome_dm_title",
    "welcome_dm_content",
    "welcome_dm_use_embed",
    "mod_dm_enabled",
    "reward_dm_enabled",
    "automod_enabled",
    "anti_spam",
    "spam_threshold",
    "anti_link",
    "anti_invite",
    "anti_caps",
    "caps_threshold",
    "anti_mass_mention",
    "mention_limit",
    "bad_words_json",
    "automod_regex_json",
    "anti_raid_enabled",
    "warn_threshold",
    "warn_action",
    "warn_timeout_minutes",
    "logging_enabled",
    "msg_log_channel_id",
    "member_log_channel_id",
    "mod_log_channel_id",
    "role_log_channel_id",
    "channel_log_channel_id",
    "voice_log_channel_id",
    "leveling_enabled",
    "voice_xp_enabled",
    "levelup_channel_id",
    "levelup_message",
    "xp_min",
    "xp_max",
    "xp_cooldown_sec",
    "xp_multiplier",
    "rank_bg_url",
    "rank_font_family",
    "rank_accent_color",
    "economy_enabled",
    "economy_mode",
    "currency_name",
    "currency_emoji",
    "daily_amount",
    "starboard_enabled",
    "starboard_channel_id",
    "starboard_threshold",
}


class PanelItemIn(BaseModel):
    role_id: str
    role_name: str = "Lencana"
    label: str
    emoji: str | None = None
    button_style: str = "secondary"
    description: str | None = None


class PanelCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    description: str = "Pilih lencana kehormatan Anda di bawah ini."
    channel_id: str | None = None
    ui_type: str = "BUTTON"
    mode: str = "NORMAL"
    items: list[PanelItemIn] = Field(min_length=1, max_length=25)


class DMSendIn(BaseModel):
    recipient_id: str = Field(min_length=1, max_length=32)
    recipient_tag: str = "Tamu Kehormatan"
    title: str = "Surat Resmi Concierge"
    content: str = Field(min_length=1, max_length=2000)
    use_embed: bool = True


class CustomCmdIn(BaseModel):
    trigger: str = Field(min_length=1, max_length=64)
    response: str = Field(min_length=1, max_length=2000)
    use_embed: bool = False


class SocialFeedIn(BaseModel):
    platform: str = Field(pattern="^(YOUTUBE|TWITCH|REDDIT)$")
    target_handle: str = Field(min_length=1, max_length=128)
    discord_channel_id: str = Field(min_length=1, max_length=32)
    custom_message: str | None = None


class RoleRewardIn(BaseModel):
    level: int = Field(ge=1, le=500)
    role_id: str
    role_name: str = "Lencana"


class ShopItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    price: int = Field(ge=1, le=10_000_000)
    description: str = "Bingkisan eksklusif dari lemari besi hotel."
    role_id: str | None = None


class RedeemIn(BaseModel):
    guild_id: str = Field(min_length=1, max_length=32)
    code: str = Field(min_length=4, max_length=64)


class GenKeyIn(BaseModel):
    duration_days: int = Field(ge=0, le=3650)
    note: str | None = None


class RevokeGuildIn(BaseModel):
    guild_id: str


@router.patch("/guilds/{guild_id}/config")
async def update_guild_config(request: Request, guild_id: str, payload: dict[str, Any]):
    _, guild_entry = require_guild_admin(request, guild_id)

    raw_updates: dict[str, Any] = {}
    for key, val in payload.items():
        if key not in _UPDATABLE_GUILD_FIELDS:
            continue
        if key in {"auto_role_human_ids", "auto_role_bot_ids"} and isinstance(val, list):
            raw_updates[key] = dump_json_list(val)
        elif key == "bad_words_csv" and isinstance(val, str):
            raw_updates["bad_words_json"] = dump_json_list([w.strip().lower() for w in val.split(",")])
        elif key in {"welcome_bg_url", "goodbye_bg_url", "rank_bg_url"} and val:
            sval = str(val).strip()
            if not (
                sval.startswith("/uploads/")
                or sval.startswith("data:image/")
                or validate_external_image_url(sval)
            ):
                raise HTTPException(status_code=400, detail="URL gambar latar belakang tidak sah.")
            raw_updates[key] = sval
        else:
            raw_updates[key] = val

    # Convenience aliases for comma/newline forms
    if "bad_words_csv" in payload and isinstance(payload["bad_words_csv"], str):
        raw_updates["bad_words_json"] = dump_json_list(
            [w.strip().lower() for w in payload["bad_words_csv"].split(",")]
        )
    if "regex_lines" in payload and isinstance(payload["regex_lines"], str):
        raw_updates["automod_regex_json"] = dump_json_list(
            [line.strip() for line in payload["regex_lines"].splitlines()]
        )

    async with request.app.state.db.session() as db:
        cfg = await get_or_create_guild_config(db, guild_id, name=guild_entry.get("name"))
        sanitized = sanitize_guild_config_for_tier(cfg, raw_updates)
        for field_name, field_val in sanitized.items():
            setattr(cfg, field_name, field_val)
        await db.commit()
        await db.refresh(cfg)

    await request.app.state.cache_bus.invalidate_guild(guild_id)
    return {
        "ok": True,
        "message": "Titah telah dilaksanakan. Pengaturan baru kini berlaku di kediaman Anda.",
        "is_premium": is_guild_premium(cfg),
        "welcome_font_family": cfg.welcome_font_family,
        "welcome_text_color": cfg.welcome_text_color,
        "welcome_frame_color": cfg.welcome_frame_color,
    }


@router.post("/guilds/{guild_id}/upload-bg")
async def upload_background(
    request: Request,
    guild_id: str,
    target: str = Query(default="welcome", pattern="^(welcome|goodbye|rank)$"),
    file: UploadFile = File(...),
):
    require_guild_admin(request, guild_id)
    ext = Path(file.filename or "").suffix.lower()
    if ext not in _ALLOWED_UPLOAD_EXTS:
        raise HTTPException(status_code=400, detail="Hanya format gambar PNG, JPG, atau WEBP yang diizinkan.")
    content = await file.read()
    if len(content) > _MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Ukuran berkas maksimal 5 MB.")

    try:
        img = Image.open(io.BytesIO(content)).convert("RGB")
        target_dims = (920, 300) if target == "rank" else (960, 420)
        fitted = ImageOps.fit(img, target_dims, method=Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        fitted.save(buf, format="WEBP", quality=84)
        b64_str = base64.b64encode(buf.getvalue()).decode("ascii")
        data_uri = f"data:image/webp;base64,{b64_str}"
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Berkas gambar tidak valid atau rusak.") from exc

    async with request.app.state.db.session() as db:
        cfg = await get_or_create_guild_config(db, guild_id)
        if target == "welcome":
            cfg.welcome_bg_url = data_uri
        elif target == "goodbye":
            cfg.goodbye_bg_url = data_uri
        elif target == "rank" and is_guild_premium(cfg):
            cfg.rank_bg_url = data_uri
        await db.commit()

    await request.app.state.cache_bus.invalidate_guild(guild_id)
    return {"ok": True, "url": data_uri}


@router.get("/guilds/{guild_id}/preview/welcome.png")
async def preview_welcome_card(
    request: Request,
    guild_id: str,
    username: str = "Tamu Terhormat",
    title: str | None = None,
    subtitle: str | None = None,
    font: str | None = None,
    text_color: str | None = None,
    frame_color: str | None = None,
    bg_url: str | None = None,
    force_tier: str | None = None,
):
    async with request.app.state.db.session() as db:
        cfg = await get_or_create_guild_config(db, guild_id)
    premium = is_guild_premium(cfg)
    if force_tier == "royal" and guild_id == "demo":
        premium = True
    elif force_tier == "standard":
        premium = False

    png = await render_welcome_card_async(
        username=username,
        server_name=cfg.name or "Istana Agung Doctorvash",
        member_count=128,
        title_template=title if title is not None else cfg.welcome_card_title,
        subtitle_template=subtitle if subtitle is not None else cfg.welcome_card_subtitle,
        font_family=font or cfg.welcome_font_family,
        text_color=text_color or cfg.welcome_text_color,
        frame_color=frame_color or cfg.welcome_frame_color,
        is_premium=premium,
        bg_url=bg_url if bg_url is not None else cfg.welcome_bg_url,
    )
    return Response(content=png, media_type="image/png")


@router.get("/guilds/{guild_id}/preview/rank.png")
async def preview_rank_card(
    request: Request,
    guild_id: str,
    username: str = "Tamu Terhormat",
    font: str | None = None,
    accent_color: str | None = None,
):
    async with request.app.state.db.session() as db:
        cfg = await get_or_create_guild_config(db, guild_id)
    premium = is_guild_premium(cfg)
    png = await render_rank_card_async(
        username=username,
        level=12,
        rank=3,
        current_xp=680,
        needed_xp=1250,
        total_xp=9480,
        font_family=font or cfg.rank_font_family,
        accent_color=accent_color or cfg.rank_accent_color,
        is_premium=premium,
        bg_url=cfg.rank_bg_url,
    )
    return Response(content=png, media_type="image/png")


@router.post("/guilds/{guild_id}/panels")
async def create_role_panel(request: Request, guild_id: str, body: PanelCreateIn):
    _, guild_entry = require_guild_admin(request, guild_id)
    async with request.app.state.db.session() as db:
        cfg = await get_or_create_guild_config(db, guild_id, name=guild_entry.get("name"))
        premium = is_guild_premium(cfg)
        existing_count = (
            await db.execute(select(func.count(RolePanel.id)).where(RolePanel.guild_id == guild_id))
        ).scalar_one()
        try:
            validate_panel_creation_for_tier(
                premium,
                existing_panel_count=existing_count,
                item_count=len(body.items),
                mode=body.mode,
            )
        except TierLimitError as exc:
            raise HTTPException(status_code=403, detail=exc.message) from exc

        panel = RolePanel(
            guild_id=guild_id,
            channel_id=body.channel_id,
            title=body.title,
            description=body.description,
            ui_type=body.ui_type.upper(),
            mode=body.mode.upper(),
        )
        for it in body.items:
            panel.items.append(
                RolePanelItem(
                    role_id=it.role_id,
                    role_name=it.role_name,
                    label=it.label[:80],
                    emoji=it.emoji,
                    button_style=it.button_style,
                    description=it.description,
                )
            )
        db.add(panel)
        await db.commit()
        await db.refresh(panel, attribute_names=["items"])

    return {
        "ok": True,
        "panel": {
            "id": panel.id,
            "title": panel.title,
            "ui_type": panel.ui_type,
            "mode": panel.mode,
            "items": len(panel.items),
        },
    }


@router.post("/guilds/{guild_id}/panels/{panel_id}/publish")
async def publish_role_panel(request: Request, guild_id: str, panel_id: int):
    require_guild_admin(request, guild_id)
    async with request.app.state.db.session() as db:
        panel = (
            await db.execute(
                select(RolePanel)
                .options(selectinload(RolePanel.items))
                .where(RolePanel.id == panel_id, RolePanel.guild_id == guild_id)
            )
        ).scalar_one_or_none()
        if panel is None:
            raise HTTPException(status_code=404, detail="Panel lencana tidak ditemukan.")
        if not panel.channel_id or not panel.channel_id.isdigit():
            raise HTTPException(status_code=400, detail="Pilih saluran tujuan terlebih dahulu.")

        rest = request.app.state.discord_rest
        if rest.bot_token and panel.items:
            cfg = await get_or_create_guild_config(db, guild_id)
            premium = is_guild_premium(cfg)
            emb = vash_embed_dict(
                f"🎩 {panel.title}",
                f"{panel.description}\n\n*Mode Lencana: `{panel.mode}`*",
                color_hex=cfg.embed_accent_color if premium else None,
                is_premium=premium,
            )
            components: list[dict[str, Any]] = []
            ui_type = panel.ui_type.upper()
            if ui_type == "DROPDOWN":
                options = [
                    {
                        "label": item.label[:100],
                        "value": str(item.role_id),
                        **({"description": item.description[:100]} if item.description else {}),
                        **({"emoji": {"name": item.emoji}} if item.emoji else {}),
                    }
                    for item in panel.items[:25]
                ]
                components.append(
                    {
                        "type": 1,
                        "components": [
                            {
                                "type": 3,
                                "custom_id": f"vash:rsel:{panel.id}",
                                "placeholder": "Pilih lencana kehormatan Anda…",
                                "min_values": 1,
                                "max_values": 1 if panel.mode.upper() == "UNIQUE" else len(options),
                                "options": options,
                            }
                        ],
                    }
                )
            elif ui_type == "BUTTON":
                style_map = {"primary": 1, "secondary": 2, "success": 3, "danger": 4}
                buttons = [
                    {
                        "type": 2,
                        "style": style_map.get((item.button_style or "secondary").lower(), 2),
                        "label": item.label[:80],
                        "custom_id": f"vash:rbtn:{panel.id}:{item.role_id}",
                        **({"emoji": {"name": item.emoji}} if item.emoji else {}),
                    }
                    for item in panel.items[:25]
                ]
                for i in range(0, len(buttons), 5):
                    components.append({"type": 1, "components": buttons[i : i + 5]})

            sent = await rest.send_channel_message(
                panel.channel_id,
                embed=emb,
                components=components or None,
            )
            if sent and sent.get("id"):
                panel.message_id = str(sent["id"])
                await db.commit()
                return {"ok": True, "message_id": panel.message_id}

    return {
        "ok": True,
        "message": "Panel tersimpan. Gunakan `/rolepanel publish` di Discord jika bot token belum diatur di web.",
    }


@router.delete("/guilds/{guild_id}/panels/{panel_id}")
async def delete_role_panel(request: Request, guild_id: str, panel_id: int):
    require_guild_admin(request, guild_id)
    async with request.app.state.db.session() as db:
        panel = (
            await db.execute(
                select(RolePanel).where(RolePanel.id == panel_id, RolePanel.guild_id == guild_id)
            )
        ).scalar_one_or_none()
        if panel is None:
            raise HTTPException(status_code=404, detail="Panel tidak ditemukan.")
        await db.delete(panel)
        await db.commit()
    return {"ok": True}


@router.post("/guilds/{guild_id}/dm/send")
async def send_web_concierge_dm(request: Request, guild_id: str, body: DMSendIn):
    sess, guild_entry = require_guild_admin(request, guild_id)
    async with request.app.state.db.session() as db:
        cfg = await get_or_create_guild_config(db, guild_id, name=guild_entry.get("name"))
        try:
            log = await dispatch_concierge_dm(
                db,
                guild_cfg=cfg,
                sender_id=sess.user_id,
                sender_tag=sess.username,
                recipient_id=body.recipient_id.strip(),
                recipient_tag=body.recipient_tag.strip(),
                title=body.title.strip(),
                content=body.content.strip(),
                use_embed=body.use_embed,
                source="WEB_PANEL",
                rate_limiter=request.app.state.dm_rate_limiter,
                rest_client=request.app.state.discord_rest,
                require_premium=True,
            )
        except TierLimitError as exc:
            raise HTTPException(status_code=403, detail=exc.message) from exc
        except DMOptOutError as exc:
            raise HTTPException(status_code=409, detail=exc.message) from exc
        except DMRateLimitError as exc:
            raise HTTPException(status_code=429, detail=exc.message) from exc

    return {
        "ok": True,
        "log": {
            "id": log.id,
            "status": log.status,
            "recipient_id": log.recipient_id,
            "error_detail": log.error_detail,
        },
    }


@router.get("/guilds/{guild_id}/dm/logs")
async def get_web_dm_logs(request: Request, guild_id: str):
    require_guild_admin(request, guild_id)
    async with request.app.state.db.session() as db:
        rows = (
            await db.execute(
                select(DMAuditLog)
                .where(DMAuditLog.guild_id == guild_id)
                .order_by(desc(DMAuditLog.created_at))
                .limit(30)
            )
        ).scalars().all()
    return {
        "logs": [
            {
                "id": r.id,
                "sender_tag": r.sender_tag,
                "recipient_id": r.recipient_id,
                "recipient_tag": r.recipient_tag,
                "title": r.content[:60],
                "status": r.status,
                "source": r.source,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/guilds/{guild_id}/custom-commands")
async def create_custom_command(request: Request, guild_id: str, body: CustomCmdIn):
    sess, guild_entry = require_guild_admin(request, guild_id)
    trigger = body.trigger.lstrip("!").strip().lower()
    async with request.app.state.db.session() as db:
        cfg = await get_or_create_guild_config(db, guild_id, name=guild_entry.get("name"))
        premium = is_guild_premium(cfg)
        existing = (
            await db.execute(
                select(CustomCommand).where(
                    CustomCommand.guild_id == guild_id, CustomCommand.trigger == trigger
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            count = (
                await db.execute(
                    select(func.count(CustomCommand.id)).where(CustomCommand.guild_id == guild_id)
                )
            ).scalar_one()
            try:
                check_limit_or_raise(
                    premium,
                    count,
                    MAX_CUSTOM_COMMANDS_STANDARD,
                    feature_name="Custom Commands",
                )
            except TierLimitError as exc:
                raise HTTPException(status_code=403, detail=exc.message) from exc
            cmd = CustomCommand(
                guild_id=guild_id,
                trigger=trigger,
                response=body.response,
                use_embed=body.use_embed,
                created_by=sess.user_id,
            )
            db.add(cmd)
        else:
            existing.response = body.response
            existing.use_embed = body.use_embed
            cmd = existing
        await db.commit()
        await db.refresh(cmd)
    return {"ok": True, "id": cmd.id, "trigger": cmd.trigger}


@router.delete("/guilds/{guild_id}/custom-commands/{cmd_id}")
async def delete_custom_command(request: Request, guild_id: str, cmd_id: int):
    require_guild_admin(request, guild_id)
    async with request.app.state.db.session() as db:
        row = (
            await db.execute(
                select(CustomCommand).where(
                    CustomCommand.id == cmd_id, CustomCommand.guild_id == guild_id
                )
            )
        ).scalar_one_or_none()
        if row:
            await db.delete(row)
            await db.commit()
    return {"ok": True}


@router.post("/guilds/{guild_id}/feeds")
async def create_social_feed(request: Request, guild_id: str, body: SocialFeedIn):
    _, guild_entry = require_guild_admin(request, guild_id)
    async with request.app.state.db.session() as db:
        cfg = await get_or_create_guild_config(db, guild_id, name=guild_entry.get("name"))
        premium = is_guild_premium(cfg)
        count = (
            await db.execute(
                select(func.count(SocialSubscription.id)).where(
                    SocialSubscription.guild_id == guild_id
                )
            )
        ).scalar_one()
        try:
            check_limit_or_raise(
                premium,
                count,
                MAX_SOCIAL_FEEDS_STANDARD,
                premium_limit=MAX_SOCIAL_FEEDS_PREMIUM,
                feature_name="Notifikasi Media Sosial",
            )
        except TierLimitError as exc:
            raise HTTPException(status_code=403, detail=exc.message) from exc

        sub = SocialSubscription(
            guild_id=guild_id,
            platform=body.platform.upper(),
            target_handle=body.target_handle.strip(),
            discord_channel_id=body.discord_channel_id.strip(),
            custom_message=body.custom_message,
        )
        db.add(sub)
        await db.commit()
        await db.refresh(sub)
    return {"ok": True, "id": sub.id}


@router.delete("/guilds/{guild_id}/feeds/{feed_id}")
async def delete_social_feed(request: Request, guild_id: str, feed_id: int):
    require_guild_admin(request, guild_id)
    async with request.app.state.db.session() as db:
        row = (
            await db.execute(
                select(SocialSubscription).where(
                    SocialSubscription.id == feed_id, SocialSubscription.guild_id == guild_id
                )
            )
        ).scalar_one_or_none()
        if row:
            await db.delete(row)
            await db.commit()
    return {"ok": True}


@router.post("/guilds/{guild_id}/role-rewards")
async def create_role_reward(request: Request, guild_id: str, body: RoleRewardIn):
    require_guild_admin(request, guild_id)
    async with request.app.state.db.session() as db:
        await get_or_create_guild_config(db, guild_id)
        existing = (
            await db.execute(
                select(RoleReward).where(
                    RoleReward.guild_id == guild_id, RoleReward.level == body.level
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            db.add(
                RoleReward(
                    guild_id=guild_id,
                    level=body.level,
                    role_id=body.role_id,
                    role_name=body.role_name,
                )
            )
        else:
            existing.role_id = body.role_id
            existing.role_name = body.role_name
        await db.commit()
    return {"ok": True}


@router.post("/guilds/{guild_id}/shop-items")
async def create_shop_item(request: Request, guild_id: str, body: ShopItemIn):
    require_guild_admin(request, guild_id)
    async with request.app.state.db.session() as db:
        await get_or_create_guild_config(db, guild_id)
        item = ShopItem(
            guild_id=guild_id,
            name=body.name,
            price=body.price,
            description=body.description,
            role_id=body.role_id or None,
        )
        db.add(item)
        await db.commit()
        await db.refresh(item)
    return {"ok": True, "id": item.id}


@router.post("/redeem")
async def redeem_key_endpoint(request: Request, body: RedeemIn):
    sess = require_session(request)
    guild_entry = user_can_manage_guild(sess, body.guild_id)
    if guild_entry is None:
        raise HTTPException(
            status_code=403,
            detail="Mohon maaf, Tuan/Nyonya. Anda hanya dapat mengaktifkan Royal Suite pada server yang Anda kelola.",
        )

    async with request.app.state.db.session() as db:
        try:
            cfg, claimed = await redeem_code_atomic(
                db,
                raw_code=body.code,
                guild_id=body.guild_id,
                user_id=sess.user_id,
                guild_name=guild_entry.get("name"),
                cache_bus=request.app.state.cache_bus,
            )
        except RedeemError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "detail": exc.message})

    rest = request.app.state.discord_rest
    if rest.bot_token and not request.app.state.settings.redis_url and sess.user_id.isdigit():
        try:
            await rest.send_dm(
                sess.user_id,
                embed=vash_embed_dict(
                    "⚜️ Aktivasi Royal Suite Berhasil",
                    f"{ROYAL_SUITE_ACTIVATED_MESSAGE.format(server=cfg.name or body.guild_id)}\n\n"
                    f"**Paket:** {claimed.package_label}\n**Kunci:** `{claimed.code_hint}`",
                    is_premium=True,
                ),
            )
        except Exception:
            pass

    return {
        "ok": True,
        "message": ROYAL_SUITE_ACTIVATED_MESSAGE.format(server=cfg.name or body.guild_id),
        "package_label": claimed.package_label,
        "tier": cfg.premium_tier,
        "expires_at": cfg.premium_expires_at.isoformat() if cfg.premium_expires_at else None,
    }


@router.post("/admin/keys")
async def admin_generate_key(request: Request, body: GenKeyIn):
    sess = require_owner(request)
    async with request.app.state.db.session() as db:
        plaintext, record = await generate_redeem_code(
            db,
            created_by_user_id=sess.user_id,
            duration_days=body.duration_days,
            note=body.note,
        )
    return {
        "ok": True,
        "code": plaintext,
        "code_hint": record.code_hint,
        "package_label": record.package_label,
    }


@router.post("/admin/keys/revoke")
async def admin_revoke_guild(request: Request, body: RevokeGuildIn):
    require_owner(request)
    async with request.app.state.db.session() as db:
        cfg = await get_or_create_guild_config(db, body.guild_id)
        cfg.is_premium = False
        cfg.premium_tier = "STANDARD"
        cfg.premium_expires_at = None
        cfg.xp_multiplier = 1.0
        await db.commit()
    await request.app.state.cache_bus.invalidate_guild(body.guild_id)
    return {"ok": True}
