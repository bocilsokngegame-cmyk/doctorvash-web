from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _pick_data_dir() -> Path:
    if os.getenv("VERCEL"):
        return Path(tempfile.gettempdir()) / "doctorvash"
    candidate = BASE_DIR / "data"
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        probe = candidate / ".write_probe"
        probe.write_bytes(b"ok")
        probe.unlink(missing_ok=True)
        return candidate
    except OSError:
        return Path(tempfile.gettempdir()) / "doctorvash"


@dataclass(slots=True)
class Settings:
    discord_token: str = ""
    discord_client_id: str = ""
    discord_client_secret: str = ""
    discord_redirect_uri: str = "http://localhost:8000/auth/callback"
    public_web_url: str = "http://localhost:8000"
    run_mode: str = "all"
    owner_discord_id: str = ""
    support_server_url: str = "https://discord.gg/doctorvash"
    owner_contact_url: str = "https://discord.com"
    session_secret: str = "doctorvash-dev-noir-concierge-secret-key"
    database_url: str = "sqlite+aiosqlite:///./data/doctorvash.db"
    redis_url: str = ""
    web_host: str = "0.0.0.0"
    web_port: int = 8000
    demo_mode: bool = True
    ai_api_base: str = ""
    ai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"
    twitch_client_id: str = ""
    twitch_client_secret: str = ""
    data_dir: Path = field(default_factory=_pick_data_dir)
    uploads_dir: Path = field(default_factory=lambda: _pick_data_dir() / "uploads")
    prompts_dir: Path = field(default_factory=lambda: BASE_DIR / "prompts")

    def ensure_dirs(self) -> None:
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            self.uploads_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            fallback = Path(tempfile.gettempdir()) / "doctorvash"
            self.data_dir = fallback
            self.uploads_dir = fallback / "uploads"
            self.data_dir.mkdir(parents=True, exist_ok=True)
            self.uploads_dir.mkdir(parents=True, exist_ok=True)

    @property
    def oauth_configured(self) -> bool:
        return bool(self.discord_client_id.strip() and self.discord_client_secret.strip())

    @property
    def bot_invite_url(self) -> str:
        cid = self.discord_client_id.strip() or "000000000000000000"
        return (
            f"https://discord.com/api/oauth2/authorize?client_id={cid}"
            "&permissions=8&scope=bot%20applications.commands"
        )


def load_settings(env_path: Path | None = None) -> Settings:
    load_dotenv(dotenv_path=env_path or (BASE_DIR / ".env"), override=False)
    web_port = int(os.getenv("WEB_PORT", "8000"))
    data_dir = _pick_data_dir()
    uploads_dir = data_dir / "uploads"

    vercel_host = (
        os.getenv("VERCEL_PROJECT_PRODUCTION_URL", "").strip()
        or os.getenv("VERCEL_URL", "").strip()
    )
    raw_public_url = os.getenv("PUBLIC_WEB_URL", "").strip()
    if raw_public_url:
        public_web_url = raw_public_url.rstrip("/")
    elif vercel_host:
        host_clean = vercel_host.removeprefix("https://").removeprefix("http://").rstrip("/")
        public_web_url = f"https://{host_clean}"
    else:
        public_web_url = f"http://localhost:{web_port}"

    raw_redirect = os.getenv("DISCORD_REDIRECT_URI", "").strip()
    discord_redirect_uri = raw_redirect or f"{public_web_url}/auth/callback"

    default_db_url = f"sqlite+aiosqlite:///{(data_dir / 'doctorvash.db').as_posix()}"

    settings = Settings(
        discord_token=os.getenv("DISCORD_TOKEN", "").strip(),
        discord_client_id=os.getenv("DISCORD_CLIENT_ID", "").strip(),
        discord_client_secret=os.getenv("DISCORD_CLIENT_SECRET", "").strip(),
        discord_redirect_uri=discord_redirect_uri,
        public_web_url=public_web_url,
        run_mode=os.getenv("RUN_MODE", "all").strip().lower() or "all",
        owner_discord_id=os.getenv("OWNER_DISCORD_ID", "").strip(),
        support_server_url=os.getenv("SUPPORT_SERVER_URL", "https://discord.gg/doctorvash").strip(),
        owner_contact_url=os.getenv("OWNER_CONTACT_URL", "https://discord.com").strip(),
        session_secret=os.getenv(
            "SESSION_SECRET", "doctorvash-dev-noir-concierge-secret-key"
        ).strip(),
        database_url=os.getenv("DATABASE_URL", default_db_url).strip() or default_db_url,
        redis_url=os.getenv("REDIS_URL", "").strip(),
        web_host=os.getenv("WEB_HOST", "0.0.0.0").strip(),
        web_port=web_port,
        demo_mode=_parse_bool(os.getenv("DEMO_MODE"), default=True),
        ai_api_base=os.getenv("AI_API_BASE", "").strip(),
        ai_api_key=os.getenv("AI_API_KEY", "").strip(),
        ai_model=os.getenv("AI_MODEL", "gpt-4o-mini").strip(),
        twitch_client_id=os.getenv("TWITCH_CLIENT_ID", "").strip(),
        twitch_client_secret=os.getenv("TWITCH_CLIENT_SECRET", "").strip(),
        data_dir=data_dir,
        uploads_dir=uploads_dir,
    )
    settings.ensure_dirs()
    return settings
