from __future__ import annotations

import asyncio
import re

import pytest
from sqlalchemy import select

from doctorvash.database.models import GuildConfig, RedeemCode
from doctorvash.services.cache import CacheBus
from doctorvash.services.redeem_service import (
    RedeemError,
    generate_redeem_code,
    redeem_code_atomic,
)
from doctorvash.services.tier_guard import is_guild_premium


@pytest.mark.asyncio
async def test_generate_stores_only_hash(db_manager):
    async with db_manager.session() as session:
        plaintext, record = await generate_redeem_code(
            session, created_by_user_id="900000000000000001", duration_days=30, note="VIP"
        )
    assert re.match(r"^VASH-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$", plaintext)
    assert record.code_hash != plaintext
    assert len(record.code_hash) == 64
    assert "****" in record.code_hint


@pytest.mark.asyncio
async def test_atomic_concurrent_redemption_prevents_double_spend(db_manager, cache_bus: CacheBus):
    async with db_manager.session() as session:
        plaintext, _ = await generate_redeem_code(
            session, created_by_user_id="900000000000000001", duration_days=30
        )

    async def attempt(idx: int) -> bool:
        async with db_manager.session() as sess:
            try:
                await redeem_code_atomic(
                    sess,
                    raw_code=plaintext,
                    guild_id=f"5000000000000000{idx:02d}",
                    user_id=f"6000000000000000{idx:02d}",
                    cache_bus=cache_bus,
                )
                return True
            except RedeemError:
                return False

    results = await asyncio.gather(*(attempt(i) for i in range(20)))
    assert sum(1 for r in results if r) == 1
    assert sum(1 for r in results if not r) == 19

    async with db_manager.session() as session:
        code_row = (await session.execute(select(RedeemCode))).scalar_one()
        assert code_row.status == "used"


@pytest.mark.asyncio
async def test_duration_stacking_and_lifetime(db_manager):
    async with db_manager.session() as session:
        code_30, _ = await generate_redeem_code(session, created_by_user_id="owner", duration_days=30)
        code_90, _ = await generate_redeem_code(session, created_by_user_id="owner", duration_days=90)
        code_life, _ = await generate_redeem_code(session, created_by_user_id="owner", duration_days=0)

    guild_id = "777000000000000001"
    async with db_manager.session() as session:
        cfg, _ = await redeem_code_atomic(session, raw_code=code_30, guild_id=guild_id, user_id="u1")
        first_exp = cfg.premium_expires_at
        assert is_guild_premium(cfg)
        assert cfg.premium_tier == "ROYAL_SUITE"

    async with db_manager.session() as session:
        cfg2, _ = await redeem_code_atomic(session, raw_code=code_90, guild_id=guild_id, user_id="u1")
        assert cfg2.premium_expires_at is not None and first_exp is not None
        assert (cfg2.premium_expires_at - first_exp).days >= 89

    async with db_manager.session() as session:
        cfg3, _ = await redeem_code_atomic(session, raw_code=code_life, guild_id=guild_id, user_id="u1")
        assert cfg3.premium_tier == "ROYAL_LIFETIME"
        assert cfg3.premium_expires_at is None
        assert is_guild_premium(cfg3)

        db_cfg = (
            await session.execute(select(GuildConfig).where(GuildConfig.id == guild_id))
        ).scalar_one()
        assert db_cfg.is_premium is True
