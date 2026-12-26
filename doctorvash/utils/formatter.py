from __future__ import annotations

import re

_TOKEN_PATTERN = re.compile(r"\{([a-zA-Z0-9_]+)\}")


def render_template(
    template: str,
    *,
    user: str = "Tamu Kehormatan",
    mention: str = "@Tamu",
    server: str = "Kediaman Agung",
    membercount: int = 1,
    inviter: str = "Pintu Utama",
    level: int | None = None,
    role: str | None = None,
    reason: str | None = None,
    extra: dict[str, str] | None = None,
) -> str:
    """Safely substitute dynamic variables without crashing on arbitrary braces."""
    mapping: dict[str, str] = {
        "user": str(user),
        "username": str(user),
        "mention": str(mention),
        "server": str(server),
        "membercount": str(membercount),
        "memberCount": str(membercount),
        "inviter": str(inviter),
    }
    if level is not None:
        mapping["level"] = str(level)
    if role is not None:
        mapping["role"] = str(role)
    if reason is not None:
        mapping["reason"] = str(reason)
    if extra:
        for key, value in extra.items():
            mapping[key] = str(value)

    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key in mapping:
            return mapping[key]
        lowered = key.lower()
        for map_key, map_val in mapping.items():
            if map_key.lower() == lowered:
                return map_val
        return match.group(0)

    return _TOKEN_PATTERN.sub(_replace, template or "")
