from __future__ import annotations

from typing import Any

from doctorvash.utils.security import parse_hex_color

# Classic Noir Concierge palette & allowed emojis (Brand Bible 2.5 - 2.6)
NOIR_OBSIDIAN = "#0A0A0A"
NOIR_CHARCOAL = "#141414"
NOIR_GRAPHITE = "#1F1F1F"
NOIR_BORDER = "#2A2A2A"
NOIR_IVORY = "#F5F5F0"
NOIR_SILVER = "#8E8E93"
NOIR_WHITE = "#FFFFFF"
NOIR_PLATINUM = "#E5E5E5"

ALLOWED_CLASSIC_EMOJIS = ("⚜️", "🕯️", "🗝️", "✉️", "🎩")

DEFAULT_WELCOME_MESSAGE = (
    "Selamat datang di aula megah **{server}**, Tuan/Nyonya **{user}**. "
    "Tirai telah disingkap dan lentera telah dinyalakan demi kehadiran Anda. "
    "Kini sebanyak **{membercount}** jiwa terhormat bernaung di bawah atap ini."
)

DEFAULT_GOODBYE_MESSAGE = (
    "Tirai perpisahan telah berlabuh bagi Tuan/Nyonya **{user}**. "
    "Lentera di serambi **{server}** akan selalu mengenang jejak langkah Anda. "
    "Kini tersisa **{membercount}** jiwa terhormat di kediaman ini."
)

DEFAULT_WELCOME_DM_MESSAGE = (
    "Salam takzim, Tuan/Nyonya **{user}**. Hamba, **Vash**, menyambut kehadiran Anda di kediaman **{server}**. "
    "Sudilah kiranya menelaah tata tertib aula utama agar kenyamanan seluruh tamu kehormatan senantiasa terjaga."
)

DEFAULT_LEVELUP_MESSAGE = (
    "Sebuah kehormatan, Tuan/Nyonya {mention}. Untaian kata Anda telah menyalakan lentera baru—"
    "martabat Anda kini naik menuju **Derajat Level {level}**."
)

ROYAL_SUITE_ACTIVATED_MESSAGE = (
    "🗝️ Kunci Emas telah diputar. Layanan **Royal Suite** untuk **{server}** kini resmi menyala. "
    "Seluruh pilihan huruf, aksen warna, dan keistimewaan penuh kini berada di ujung jari Tuan dan Nyonya."
)

PREMIUM_LOCKED_COPY = (
    "Keistimewaan ini dikhususkan bagi pemegang kunci Royal Suite. "
    "Tukarkan kode Anda atau hubungi pemilik melalui Discord."
)


def hex_to_int_color(hex_color: str | None, fallback: str = NOIR_BORDER) -> int:
    clean = parse_hex_color(hex_color or fallback, fallback=fallback)
    return int(clean.lstrip("#"), 16)


def vash_embed_dict(
    title: str,
    description: str,
    *,
    color_hex: str | None = None,
    is_premium: bool = False,
    footer: str | None = None,
    thumbnail_url: str | None = None,
    image_url: str | None = None,
) -> dict[str, Any]:
    """Create a Discord REST API embed dictionary in Noir Concierge style."""
    default_hex = NOIR_PLATINUM if is_premium else NOIR_BORDER
    embed: dict[str, Any] = {
        "title": title,
        "description": description,
        "color": hex_to_int_color(color_hex or default_hex, fallback=default_hex),
        "footer": {
            "text": footer
            or ("⚜️ doctorvash • Royal Suite Concierge" if is_premium else "🕯️ doctorvash • Pelayan Kediaman")
        },
    }
    if thumbnail_url:
        embed["thumbnail"] = {"url": thumbnail_url}
    if image_url:
        embed["image"] = {"url": image_url}
    return embed
