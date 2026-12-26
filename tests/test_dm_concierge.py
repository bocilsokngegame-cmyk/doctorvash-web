from __future__ import annotations

import pytest
from sqlalchemy import select

from doctorvash.database.models import DMAuditLog
from doctorvash.services.dm_concierge import (
    DMOptOutError,
    DMRateLimitError,
    SlidingWindowDMRateLimiter,
    dispatch_concierge_dm,
    set_user_opt_out,
)
from doctorvash.services.redeem_service import generate_redeem_code, redeem_code_atomic
from doctorvash.services.tier_guard import TierLimitError


@pytest.mark.asyncio
async def test_dm_concierge_tier_rate_limit_optout_and_audit(db_manager):
    guild_id = "444000000000000001"
    limiter = SlidingWindowDMRateLimiter(guild_limit=5, guild_window_sec=60, user_cooldown_sec=120)

    # 1. Blocked when guild is Standard
    async with db_manager.session() as session:
        code, _ = await generate_redeem_code(session, created_by_user_id="owner", duration_days=30)
        from doctorvash.database.repositories import get_or_create_guild_config

        std_cfg = await get_or_create_guild_config(session, guild_id, name="Aula Tes")
        await session.commit()
        with pytest.raises(TierLimitError):
            await dispatch_concierge_dm(
                session,
                guild_cfg=std_cfg,
                sender_id="100",
                sender_tag="Admin",
                recipient_id="200",
                content="Pesan Resmi",
                rate_limiter=limiter,
            )

    # 2. Unlock Royal Suite -> send succeeds & records audit log
    async with db_manager.session() as session:
        cfg, _ = await redeem_code_atomic(session, raw_code=code, guild_id=guild_id, user_id="100")
        log = await dispatch_concierge_dm(
            session,
            guild_cfg=cfg,
            sender_id="100",
            sender_tag="Admin",
            recipient_id="200",
            content="Undangan Resmi Jamuan Malam",
            rate_limiter=limiter,
        )
        assert log.status == "SENT"

        # 3. Same recipient hit rate-limiter immediately
        with pytest.raises(DMRateLimitError):
            await dispatch_concierge_dm(
                session,
                guild_cfg=cfg,
                sender_id="100",
                sender_tag="Admin",
                recipient_id="200",
                content="Pesan Kedua Terlalu Cepat",
                rate_limiter=limiter,
            )

        # 4. User opts out -> blocked & logged as BLOCKED_OPTOUT
        await set_user_opt_out(session, "201", guild_id, opt_out=True)
        with pytest.raises(DMOptOutError):
            await dispatch_concierge_dm(
                session,
                guild_cfg=cfg,
                sender_id="100",
                sender_tag="Admin",
                recipient_id="201",
                content="Surat ke tamu opt-out",
                rate_limiter=limiter,
            )

        logs = (
            await session.execute(select(DMAuditLog).where(DMAuditLog.guild_id == guild_id))
        ).scalars().all()
        statuses = {entry.status for entry in logs}
        assert "SENT" in statuses
        assert "RATE_LIMITED" in statuses
        assert "BLOCKED_OPTOUT" in statuses
