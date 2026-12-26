from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from doctorvash.database.models import GuildConfig, RedeemCode
from doctorvash.database.repositories import get_or_create_guild_config

if TYPE_CHECKING:
    from doctorvash.services.cache import CacheBus

_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class RedeemError(Exception):
    """Raised when a redeem code is invalid, already used, revoked, or expired."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def normalize_code(raw_code: str) -> str:
    return raw_code.strip().upper()


def hash_code(normalized_code: str) -> str:
    return hashlib.sha256(normalized_code.encode("utf-8")).hexdigest()


def package_label_for_days(duration_days: int) -> str:
    if duration_days <= 0:
        return "Royal Suite Lifetime"
    if duration_days == 30:
        return "Royal Suite (1 Bulan)"
    if duration_days == 90:
        return "Royal Suite (3 Bulan)"
    if duration_days == 365:
        return "Royal Suite (1 Tahun)"
    return f"Royal Suite ({duration_days} Hari)"


def _generate_plain_code() -> str:
    groups = ["".join(secrets.choice(_ALPHABET) for _ in range(4)) for _ in range(3)]
    return f"VASH-{groups[0]}-{groups[1]}-{groups[2]}"


def _build_hint(code: str) -> str:
    parts = code.split("-")
    if len(parts) == 4:
        return f"{parts[0]}-{parts[1]}-****-{parts[3]}"
    return "VASH-****"


def _ensure_aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


async def generate_redeem_code(
    session: AsyncSession,
    *,
    created_by_user_id: str,
    duration_days: int = 30,
    note: str | None = None,
    expires_in_days: int | None = None,
) -> tuple[str, RedeemCode]:
    """Generate a single-use Royal Suite redeem key; stores only SHA-256 hash in DB."""
    plaintext = _generate_plain_code()
    code_digest = hash_code(plaintext)
    now = datetime.now(UTC)
    expires_at = (
        now + timedelta(days=expires_in_days)
        if expires_in_days is not None and expires_in_days > 0
        else None
    )
    record = RedeemCode(
        code_hash=code_digest,
        code_hint=_build_hint(plaintext),
        duration_days=max(0, int(duration_days)),
        package_label=package_label_for_days(max(0, int(duration_days))),
        status="unused",
        created_by_user_id=str(created_by_user_id),
        expires_at=expires_at,
        note=note.strip() if note else None,
    )
    session.add(record)
    await session.commit()
    await session.refresh(record)
    return plaintext, record


async def redeem_code_atomic(
    session: AsyncSession,
    *,
    raw_code: str,
    guild_id: str,
    user_id: str,
    guild_name: str | None = None,
    cache_bus: CacheBus | None = None,
) -> tuple[GuildConfig, RedeemCode]:
    """Atomically claim a single-use redeem key and activate Royal Suite on a guild."""
    normalized = normalize_code(raw_code)
    if not normalized or len(normalized) < 8:
        raise RedeemError(
            "Mohon maaf, Tuan/Nyonya. Format kunci Royal Suite belum tepat (contoh: `VASH-XXXX-XXXX-XXXX`)."
        )

    code_digest = hash_code(normalized)
    now = datetime.now(UTC)

    claim_stmt = (
        update(RedeemCode)
        .where(
            RedeemCode.code_hash == code_digest,
            RedeemCode.status == "unused",
            or_(RedeemCode.expires_at.is_(None), RedeemCode.expires_at > now),
        )
        .values(
            status="used",
            redeemed_by_user_id=str(user_id),
            redeemed_guild_id=str(guild_id),
            redeemed_at=now,
        )
    )
    res = await session.execute(claim_stmt)
    if res.rowcount != 1:
        await session.rollback()
        existing = (
            await session.execute(select(RedeemCode).where(RedeemCode.code_hash == code_digest))
        ).scalar_one_or_none()
        if existing is None:
            raise RedeemError(
                "Mohon maaf, Tuan/Nyonya. Kunci Emas tersebut tidak tercatat dalam buku tamu kami."
            )
        if existing.status == "used":
            raise RedeemError(
                "Mohon maaf, Tuan/Nyonya. Kunci Emas tersebut telah digunakan sebelumnya dan bersifat sekali pakai."
            )
        if existing.status == "revoked":
            raise RedeemError(
                "Mohon maaf, Tuan/Nyonya. Kunci Emas tersebut telah dicabut oleh Pemilik kediaman."
            )
        raise RedeemError(
            "Mohon maaf, Tuan/Nyonya. Masa berlaku penukaran Kunci Emas tersebut telah usai."
        )

    claimed_key = (
        await session.execute(select(RedeemCode).where(RedeemCode.code_hash == code_digest))
    ).scalar_one()

    cfg = await get_or_create_guild_config(session, str(guild_id), name=guild_name)
    cfg.is_premium = True
    if claimed_key.duration_days == 0:
        cfg.premium_tier = "ROYAL_LIFETIME"
        cfg.premium_expires_at = None
    else:
        cfg.premium_tier = "ROYAL_SUITE"
        current_exp = _ensure_aware(cfg.premium_expires_at)
        base_dt = current_exp if (current_exp is not None and current_exp > now) else now
        cfg.premium_expires_at = base_dt + timedelta(days=claimed_key.duration_days)
    cfg.xp_multiplier = max(cfg.xp_multiplier, 2.0)

    await session.commit()
    await session.refresh(cfg)
    await session.refresh(claimed_key)

    if cache_bus is not None:
        await cache_bus.invalidate_guild(str(guild_id))
        await cache_bus.publish(
            "premium_activated",
            {
                "guild_id": str(guild_id),
                "guild_name": cfg.name or str(guild_id),
                "user_id": str(user_id),
                "package_label": claimed_key.package_label,
                "duration_days": claimed_key.duration_days,
                "code_hint": claimed_key.code_hint,
                "expires_at": cfg.premium_expires_at.isoformat() if cfg.premium_expires_at else None,
            },
        )

    return cfg, claimed_key
