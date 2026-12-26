from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from doctorvash.database.models import GuildConfig
from doctorvash.persona import NOIR_BORDER, NOIR_IVORY, NOIR_PLATINUM, PREMIUM_LOCKED_COPY
from doctorvash.utils.security import parse_hex_color

MAX_PANELS_STANDARD = 5
MAX_ROLES_PER_PANEL_STANDARD = 10
MAX_CUSTOM_COMMANDS_STANDARD = 5
MAX_SOCIAL_FEEDS_STANDARD = 2
MAX_SOCIAL_FEEDS_PREMIUM = 25
EXCLUSIVE_PANEL_MODES = {"UNIQUE", "DROP"}
ALLOWED_FONTS = {"serif", "calligraphy", "modern"}


class TierLimitError(Exception):
    """Raised when a Standard guild requests a Royal Suite feature or exceeds limits."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def is_guild_premium(cfg: GuildConfig | None) -> bool:
    """Return True only when Royal Suite is active and not expired."""
    if cfg is None or not cfg.is_premium:
        return False
    if cfg.premium_expires_at is None:
        return True
    return _ensure_aware(cfg.premium_expires_at) > datetime.now(UTC)


def check_limit_or_raise(
    is_premium: bool,
    current_count: int,
    standard_limit: int,
    *,
    premium_limit: int | None = None,
    feature_name: str = "fitur ini",
) -> None:
    if not is_premium and current_count >= standard_limit:
        raise TierLimitError(
            f"Mohon maaf, Tuan/Nyonya. Batas paket Standard untuk {feature_name} ({standard_limit}) "
            f"telah tercapai. {PREMIUM_LOCKED_COPY}"
        )
    if is_premium and premium_limit is not None and current_count >= premium_limit:
        raise TierLimitError(
            f"Mohon maaf, Tuan/Nyonya. Batas maksimal Royal Suite untuk {feature_name} ({premium_limit}) telah tercapai."
        )


def validate_panel_creation_for_tier(
    is_premium: bool,
    *,
    existing_panel_count: int,
    item_count: int,
    mode: str,
) -> None:
    check_limit_or_raise(
        is_premium,
        existing_panel_count,
        MAX_PANELS_STANDARD,
        feature_name="panel lencana",
    )
    if not is_premium and item_count > MAX_ROLES_PER_PANEL_STANDARD:
        raise TierLimitError(
            f"Mohon maaf, Tuan/Nyonya. Paket Standard membatasi maksimal {MAX_ROLES_PER_PANEL_STANDARD} lencana per panel. "
            f"{PREMIUM_LOCKED_COPY}"
        )
    if not is_premium and mode.upper() in EXCLUSIVE_PANEL_MODES:
        raise TierLimitError(
            f"Mode panel **{mode.upper()}** adalah keistimewaan Royal Suite. {PREMIUM_LOCKED_COPY}"
        )


def sanitize_guild_config_for_tier(cfg: GuildConfig, updates: dict[str, Any]) -> dict[str, Any]:
    """Clamp or strip Royal Suite fields if the guild is currently on Standard tier."""
    premium = is_guild_premium(cfg)
    cleaned: dict[str, Any] = dict(updates)

    # Validate font names & hex colors unconditionally
    if "welcome_font_family" in cleaned:
        font = str(cleaned["welcome_font_family"]).lower()
        cleaned["welcome_font_family"] = font if font in ALLOWED_FONTS else "serif"
    if "rank_font_family" in cleaned:
        font = str(cleaned["rank_font_family"]).lower()
        cleaned["rank_font_family"] = font if font in ALLOWED_FONTS else "serif"

    for color_field, default_hex in (
        ("welcome_text_color", NOIR_IVORY),
        ("welcome_frame_color", NOIR_PLATINUM),
        ("embed_accent_color", NOIR_BORDER),
        ("message_accent_color", NOIR_PLATINUM),
        ("rank_accent_color", NOIR_PLATINUM),
    ):
        if color_field in cleaned:
            cleaned[color_field] = parse_hex_color(cleaned[color_field], fallback=default_hex)

    if not premium:
        # Standard tier restrictions per Blueprint Matrix 1.5
        if "welcome_font_family" in cleaned:
            cleaned["welcome_font_family"] = "serif"
        if "rank_font_family" in cleaned:
            cleaned["rank_font_family"] = "serif"
        if "welcome_text_color" in cleaned:
            cleaned["welcome_text_color"] = NOIR_IVORY
        if "welcome_frame_color" in cleaned:
            cleaned["welcome_frame_color"] = NOIR_PLATINUM
        if "embed_accent_color" in cleaned:
            cleaned["embed_accent_color"] = NOIR_BORDER
        if "message_accent_color" in cleaned:
            cleaned["message_accent_color"] = NOIR_PLATINUM
        if "rank_accent_color" in cleaned:
            cleaned["rank_accent_color"] = NOIR_PLATINUM
        if "rank_bg_url" in cleaned:
            cleaned["rank_bg_url"] = None
        if "welcome_dm_use_embed" in cleaned:
            cleaned["welcome_dm_use_embed"] = False
        if "automod_regex_json" in cleaned:
            cleaned["automod_regex_json"] = "[]"
        if "anti_raid_enabled" in cleaned:
            cleaned["anti_raid_enabled"] = False
        if "xp_multiplier" in cleaned:
            cleaned["xp_multiplier"] = 1.0

    return cleaned
