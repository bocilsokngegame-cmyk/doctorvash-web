from __future__ import annotations

import pytest

from doctorvash.database.repositories import get_or_create_guild_config
from doctorvash.services.redeem_service import generate_redeem_code, redeem_code_atomic
from doctorvash.services.tier_guard import (
    MAX_CUSTOM_COMMANDS_STANDARD,
    MAX_PANELS_STANDARD,
    MAX_ROLES_PER_PANEL_STANDARD,
    MAX_SOCIAL_FEEDS_STANDARD,
    TierLimitError,
    check_limit_or_raise,
    sanitize_guild_config_for_tier,
    validate_panel_creation_for_tier,
)


@pytest.mark.asyncio
async def test_standard_tier_limits_and_sanitization(db_manager):
    guild_id = "888000000000000001"
    async with db_manager.session() as session:
        cfg = await get_or_create_guild_config(session, guild_id, name="Standard Hall")

        # Standard clamps Royal Suite fonts, colors, regex, anti-raid
        sanitized = sanitize_guild_config_for_tier(
            cfg,
            {
                "welcome_font_family": "calligraphy",
                "welcome_text_color": "#FF0000",
                "welcome_frame_color": "#00FF00",
                "welcome_dm_use_embed": True,
                "anti_raid_enabled": True,
                "automod_regex_json": '["bad.*"]',
            },
        )
        assert sanitized["welcome_font_family"] == "serif"
        assert sanitized["welcome_text_color"] == "#F5F5F0"
        assert sanitized["welcome_frame_color"] == "#E5E5E5"
        assert sanitized["welcome_dm_use_embed"] is False
        assert sanitized["anti_raid_enabled"] is False
        assert sanitized["automod_regex_json"] == "[]"

    # Standard caps: 5 panels, 10 roles/panel, UNIQUE & DROP blocked
    with pytest.raises(TierLimitError):
        validate_panel_creation_for_tier(
            False, existing_panel_count=MAX_PANELS_STANDARD, item_count=1, mode="NORMAL"
        )
    with pytest.raises(TierLimitError):
        validate_panel_creation_for_tier(
            False, existing_panel_count=0, item_count=MAX_ROLES_PER_PANEL_STANDARD + 1, mode="NORMAL"
        )
    with pytest.raises(TierLimitError):
        validate_panel_creation_for_tier(
            False, existing_panel_count=0, item_count=1, mode="UNIQUE"
        )
    with pytest.raises(TierLimitError):
        validate_panel_creation_for_tier(
            False, existing_panel_count=0, item_count=1, mode="DROP"
        )
    with pytest.raises(TierLimitError):
        check_limit_or_raise(False, MAX_CUSTOM_COMMANDS_STANDARD, MAX_CUSTOM_COMMANDS_STANDARD)
    with pytest.raises(TierLimitError):
        check_limit_or_raise(False, MAX_SOCIAL_FEEDS_STANDARD, MAX_SOCIAL_FEEDS_STANDARD, premium_limit=25)


@pytest.mark.asyncio
async def test_royal_suite_unlocks_customization_and_capacities(db_manager):
    guild_id = "888000000000000002"
    async with db_manager.session() as session:
        code, _ = await generate_redeem_code(session, created_by_user_id="owner", duration_days=30)
        cfg, _ = await redeem_code_atomic(session, raw_code=code, guild_id=guild_id, user_id="u1")

        sanitized = sanitize_guild_config_for_tier(
            cfg,
            {
                "welcome_font_family": "calligraphy",
                "welcome_text_color": "#D4AF37",
                "welcome_frame_color": "#FFFFFF",
                "welcome_dm_use_embed": True,
                "anti_raid_enabled": True,
            },
        )
        assert sanitized["welcome_font_family"] == "calligraphy"
        assert sanitized["welcome_text_color"] == "#D4AF37"
        assert sanitized["welcome_dm_use_embed"] is True
        assert sanitized["anti_raid_enabled"] is True

    # Unlimited panels, >10 roles, UNIQUE/DROP allowed
    validate_panel_creation_for_tier(True, existing_panel_count=20, item_count=15, mode="UNIQUE")
    validate_panel_creation_for_tier(True, existing_panel_count=20, item_count=15, mode="DROP")
    check_limit_or_raise(True, 20, MAX_CUSTOM_COMMANDS_STANDARD)
    check_limit_or_raise(True, 24, MAX_SOCIAL_FEEDS_STANDARD, premium_limit=25)
