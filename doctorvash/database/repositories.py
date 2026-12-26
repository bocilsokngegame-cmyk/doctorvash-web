from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from doctorvash.database.models import GuildConfig


async def get_or_create_guild_config(
    session: AsyncSession,
    guild_id: str,
    *,
    name: str | None = None,
    icon_url: str | None = None,
) -> GuildConfig:
    result = await session.execute(select(GuildConfig).where(GuildConfig.id == str(guild_id)))
    cfg = result.scalar_one_or_none()
    if cfg is None:
        cfg = GuildConfig(id=str(guild_id), name=name, icon_url=icon_url)
        session.add(cfg)
        await session.flush()
    else:
        changed = False
        if name and cfg.name != name:
            cfg.name = name
            changed = True
        if icon_url is not None and cfg.icon_url != icon_url:
            cfg.icon_url = icon_url
            changed = True
        if changed:
            await session.flush()
    return cfg


def parse_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(item) for item in parsed if str(item).strip()]
    except (json.JSONDecodeError, TypeError):
        pass
    return []


def dump_json_list(items: list[Any] | tuple[Any, ...]) -> str:
    cleaned = [str(item).strip() for item in items if str(item).strip()]
    return json.dumps(cleaned, ensure_ascii=False)
