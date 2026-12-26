from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, Request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from doctorvash.utils.security import has_manage_guild

SESSION_COOKIE_NAME = "vash_session"
SESSION_MAX_AGE = 60 * 60 * 24 * 7


@dataclass(slots=True)
class UserSession:
    user_id: str
    username: str
    avatar_url: str | None
    guilds: list[dict[str, Any]]
    is_demo: bool = False


def get_serializer(request: Request) -> URLSafeTimedSerializer:
    secret = request.app.state.settings.session_secret
    return URLSafeTimedSerializer(secret_key=secret, salt="doctorvash-session-v1")


def encode_session_cookie(request: Request, payload: dict[str, Any]) -> str:
    return get_serializer(request).dumps(payload)


def decode_session_cookie(request: Request, token: str | None) -> UserSession | None:
    if not token:
        return None
    try:
        data = get_serializer(request).loads(token, max_age=SESSION_MAX_AGE)
        return UserSession(
            user_id=str(data["user_id"]),
            username=str(data.get("username", "Tamu Terhormat")),
            avatar_url=data.get("avatar_url"),
            guilds=list(data.get("guilds", [])),
            is_demo=bool(data.get("is_demo", False)),
        )
    except (BadSignature, SignatureExpired, KeyError, TypeError):
        return None


def get_optional_session(request: Request) -> UserSession | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    return decode_session_cookie(request, token)


def require_session(request: Request) -> UserSession:
    sess = get_optional_session(request)
    if sess is None:
        raise HTTPException(
            status_code=401,
            detail="Mohon maaf, Tuan/Nyonya. Silakan masuk terlebih dahulu melalui Meja Resepsionis Discord.",
        )
    return sess


def user_can_manage_guild(sess: UserSession, guild_id: str) -> dict[str, Any] | None:
    for g in sess.guilds:
        if str(g.get("id")) == str(guild_id) and (
            g.get("owner") or has_manage_guild(g.get("permissions", 0))
        ):
            return g
    return None


def require_guild_admin(request: Request, guild_id: str) -> tuple[UserSession, dict[str, Any]]:
    sess = require_session(request)
    guild_entry = user_can_manage_guild(sess, guild_id)
    if guild_entry is None:
        raise HTTPException(
            status_code=403,
            detail="Mohon maaf sebesar-besarnya, Tuan/Nyonya. Anda memerlukan izin Manage Server pada kediaman ini.",
        )
    return sess, guild_entry


def is_owner_session(request: Request, sess: UserSession | None) -> bool:
    if sess is None:
        return False
    owner_id = request.app.state.settings.owner_discord_id
    if owner_id and sess.user_id == owner_id:
        return True
    if sess.is_demo and request.app.state.settings.demo_mode and not owner_id:
        return True
    return False


def require_owner(request: Request) -> UserSession:
    sess = require_session(request)
    if not is_owner_session(request, sess):
        raise HTTPException(
            status_code=403,
            detail="Mohon maaf, Tuan/Nyonya. Ruang brankas kunci hanya diperuntukkan bagi Pemilik Utama doctorvash.",
        )
    return sess
