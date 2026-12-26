from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import TYPE_CHECKING, Any

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from doctorvash.database.models import DMAuditLog, DMOptOut, GuildConfig
from doctorvash.persona import PREMIUM_LOCKED_COPY, vash_embed_dict
from doctorvash.services.tier_guard import TierLimitError, is_guild_premium

if TYPE_CHECKING:
    from doctorvash.services.discord_rest import DiscordRestClient


class DMRateLimitError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class DMOptOutError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class SlidingWindowDMRateLimiter:
    """Anti-spam rate limiter for custom Concierge DM dispatches."""

    def __init__(self, *, guild_limit: int = 5, guild_window_sec: float = 60.0, user_cooldown_sec: float = 120.0) -> None:
        self.guild_limit = guild_limit
        self.guild_window_sec = guild_window_sec
        self.user_cooldown_sec = user_cooldown_sec
        self._guild_hits: dict[str, deque[float]] = defaultdict(deque)
        self._pair_last_sent: dict[tuple[str, str], float] = {}

    def check_and_record(self, guild_id: str, recipient_id: str) -> tuple[bool, str | None]:
        now = time.monotonic()
        pair_key = (str(guild_id), str(recipient_id))
        last_sent = self._pair_last_sent.get(pair_key)
        if last_sent is not None and (now - last_sent) < self.user_cooldown_sec:
            remaining = int(self.user_cooldown_sec - (now - last_sent)) + 1
            return (
                False,
                f"Demi etika anti-spam Discord, surat pribadi kepada tamu ini baru dapat dikirim kembali dalam {remaining} detik.",
            )

        q = self._guild_hits[str(guild_id)]
        cutoff = now - self.guild_window_sec
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= self.guild_limit:
            return (
                False,
                f"Batas pengiriman surat concierge kediaman ({self.guild_limit} DM per {int(self.guild_window_sec)} detik) telah tercapai.",
            )

        q.append(now)
        self._pair_last_sent[pair_key] = now
        return True, None


async def is_user_opted_out(session: AsyncSession, user_id: str, guild_id: str) -> bool:
    stmt = select(DMOptOut).where(
        DMOptOut.user_id == str(user_id),
        or_(DMOptOut.guild_id == "*", DMOptOut.guild_id == str(guild_id)),
    )
    res = await session.execute(stmt)
    return res.scalar_one_or_none() is not None


async def set_user_opt_out(
    session: AsyncSession, user_id: str, guild_id: str, *, opt_out: bool
) -> None:
    uid = str(user_id)
    gid = str(guild_id)
    if opt_out:
        existing = (
            await session.execute(
                select(DMOptOut).where(DMOptOut.user_id == uid, DMOptOut.guild_id == gid)
            )
        ).scalar_one_or_none()
        if existing is None:
            session.add(DMOptOut(user_id=uid, guild_id=gid))
            await session.commit()
    else:
        await session.execute(
            delete(DMOptOut).where(DMOptOut.user_id == uid, DMOptOut.guild_id == gid)
        )
        await session.commit()


async def dispatch_concierge_dm(
    session: AsyncSession,
    *,
    guild_cfg: GuildConfig,
    sender_id: str,
    sender_tag: str,
    recipient_id: str,
    recipient_tag: str = "Tamu Kehormatan",
    title: str = "Surat Resmi Concierge",
    content: str,
    use_embed: bool = True,
    source: str = "WEB_PANEL",
    rate_limiter: SlidingWindowDMRateLimiter | None = None,
    rest_client: DiscordRestClient | None = None,
    require_premium: bool = True,
) -> DMAuditLog:
    """Send an official Concierge DM via Discord REST API with tier, opt-out, rate-limiter, and audit logging."""
    premium = is_guild_premium(guild_cfg)
    if require_premium and not premium:
        raise TierLimitError(
            f"Pengiriman surat resmi Custom Concierge DM adalah keistimewaan Royal Suite. {PREMIUM_LOCKED_COPY}"
        )

    guild_id = str(guild_cfg.id)
    rec_id = str(recipient_id)

    if await is_user_opted_out(session, rec_id, guild_id):
        log = DMAuditLog(
            guild_id=guild_id,
            sender_id=str(sender_id),
            sender_tag=sender_tag,
            recipient_id=rec_id,
            recipient_tag=recipient_tag,
            content=content,
            use_embed=use_embed,
            source=source,
            status="BLOCKED_OPTOUT",
            error_detail="Tamu memilih opt-out dari layanan surat kediaman.",
        )
        session.add(log)
        await session.commit()
        await session.refresh(log)
        raise DMOptOutError(
            "Mohon maaf, Tuan/Nyonya. Tamu yang dituju telah memilih untuk menutup penerimaan surat concierge (Opt-Out)."
        )

    if rate_limiter is not None:
        allowed, err_msg = rate_limiter.check_and_record(guild_id, rec_id)
        if not allowed:
            log = DMAuditLog(
                guild_id=guild_id,
                sender_id=str(sender_id),
                sender_tag=sender_tag,
                recipient_id=rec_id,
                recipient_tag=recipient_tag,
                content=content,
                use_embed=use_embed,
                source=source,
                status="RATE_LIMITED",
                error_detail=err_msg,
            )
            session.add(log)
            await session.commit()
            await session.refresh(log)
            raise DMRateLimitError(err_msg or "Batas pengiriman DM tercapai.")

    delivery_status = "SENT"
    error_detail: str | None = None
    try:
        if rest_client is not None and rest_client.bot_token:
            embed_dict: dict[str, Any] | None = None
            if use_embed:
                embed_dict = vash_embed_dict(
                    f"✉️ {title}",
                    content,
                    color_hex=guild_cfg.embed_accent_color if premium else None,
                    is_premium=premium,
                    footer=f"Dikirim atas titah pengurus {guild_cfg.name or guild_id}",
                )
            components = [
                {
                    "type": 1,
                    "components": [
                        {
                            "type": 2,
                            "style": 2,
                            "label": "Hentikan Surat Kediaman Ini (Opt-Out)",
                            "custom_id": f"vash:dm_optout:{guild_id}",
                            "emoji": {"name": "🗝️"},
                        }
                    ],
                }
            ]
            await rest_client.send_dm(
                rec_id,
                content=None if use_embed else f"**{title}**\n{content}",
                embed=embed_dict,
                components=components,
            )
        else:
            error_detail = "Tercatat dalam mode pratinjau lokal (DISCORD_TOKEN belum dihubungkan)."
    except Exception as exc:
        delivery_status = "FAILED"
        error_detail = str(exc)[:240]

    log = DMAuditLog(
        guild_id=guild_id,
        sender_id=str(sender_id),
        sender_tag=sender_tag,
        recipient_id=rec_id,
        recipient_tag=recipient_tag,
        content=content,
        use_embed=use_embed,
        source=source,
        status=delivery_status,
        error_detail=error_detail,
    )
    session.add(log)
    await session.commit()
    await session.refresh(log)
    return log
