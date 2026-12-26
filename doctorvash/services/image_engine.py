from __future__ import annotations

import asyncio
import base64
import io
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from doctorvash.config import BASE_DIR
from doctorvash.utils.formatter import render_template
from doctorvash.utils.security import parse_hex_color, validate_external_image_url

_MAX_IMAGE_BYTES = 5 * 1024 * 1024
_ASSETS_FONTS_DIR = BASE_DIR / "assets" / "fonts"


class FontResolver:
    """Resolve serif, calligraphy, modern, and mono TrueType fonts cross-platform."""

    CANDIDATES: dict[str, list[str]] = {
        "serif": [
            str(_ASSETS_FONTS_DIR / "CormorantGaramond-SemiBold.ttf"),
            "C:/Windows/Fonts/GARABD.TTF",
            "C:/Windows/Fonts/GARA.TTF",
            "C:/Windows/Fonts/georgiab.ttf",
            "C:/Windows/Fonts/georgia.ttf",
            "C:/Windows/Fonts/timesbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        ],
        "calligraphy": [
            str(_ASSETS_FONTS_DIR / "PlayfairDisplay-Italic.ttf"),
            "C:/Windows/Fonts/segoescb.ttf",
            "C:/Windows/Fonts/segoesc.ttf",
            "C:/Windows/Fonts/GARAIT.TTF",
            "C:/Windows/Fonts/georgiai.ttf",
            "C:/Windows/Fonts/segoepr.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
        ],
        "modern": [
            str(_ASSETS_FONTS_DIR / "PlusJakartaSans-SemiBold.ttf"),
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ],
        "mono": [
            str(_ASSETS_FONTS_DIR / "JetBrainsMono-Regular.ttf"),
            "C:/Windows/Fonts/consola.ttf",
            "C:/Windows/Fonts/consolab.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        ],
    }

    @classmethod
    def get_font(cls, family: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        key = family.lower().strip() if family else "serif"
        if key not in cls.CANDIDATES:
            key = "serif"
        for candidate in cls.CANDIDATES[key]:
            path = Path(candidate)
            if path.is_file():
                try:
                    return ImageFont.truetype(str(path), size=size)
                except OSError:
                    continue
        try:
            return ImageFont.load_default(size=size)
        except TypeError:
            return ImageFont.load_default()


def _hex_to_rgb(hex_color: str, fallback: str = "#F5F5F0") -> tuple[int, int, int]:
    clean = parse_hex_color(hex_color, fallback=fallback).lstrip("#")
    return (int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))


async def _fetch_remote_bytes(url: str) -> bytes | None:
    if not validate_external_image_url(url):
        return None
    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return None
            if len(resp.content) > _MAX_IMAGE_BYTES:
                return None
            return resp.content
    except Exception:
        return None


def _load_local_bg(bg_path_or_url: str | None) -> Image.Image | None:
    if not bg_path_or_url:
        return None
    candidate = bg_path_or_url.strip()
    if candidate.startswith("data:image/") and ";base64," in candidate:
        try:
            b64_part = candidate.split(";base64,", 1)[1]
            raw = base64.b64decode(b64_part)
            if len(raw) <= _MAX_IMAGE_BYTES:
                return Image.open(io.BytesIO(raw)).convert("RGBA")
        except Exception:
            return None
    if candidate.startswith("/uploads/"):
        file_path = (BASE_DIR / "data" / candidate.lstrip("/")).resolve()
        uploads_root = (BASE_DIR / "data" / "uploads").resolve()
        if uploads_root in file_path.parents and file_path.is_file():
            try:
                return Image.open(file_path).convert("RGBA")
            except Exception:
                return None
    p = Path(candidate)
    if p.is_file() and p.stat().st_size <= _MAX_IMAGE_BYTES:
        try:
            return Image.open(p).convert("RGBA")
        except Exception:
            return None
    return None


def _load_bytes_image(raw: bytes | None) -> Image.Image | None:
    if not raw:
        return None
    try:
        return Image.open(io.BytesIO(raw)).convert("RGBA")
    except Exception:
        return None


def _create_noir_backdrop(width: int, height: int) -> Image.Image:
    """Create a deep Obsidian-to-Charcoal architectural gradient canvas."""
    base = Image.new("RGBA", (width, height), (10, 10, 10, 255))
    draw = ImageDraw.Draw(base)
    for y in range(height):
        ratio = y / max(1, height - 1)
        shade = int(10 + 12 * (1.0 - abs(ratio - 0.5) * 1.8))
        shade = max(10, min(24, shade))
        draw.line([(0, y), (width, y)], fill=(shade, shade, shade, 255))

    # Subtle architectural diagonal spotlight sheen
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.ellipse(
        [width // 2 - 340, -180, width // 2 + 340, height + 120],
        fill=(255, 255, 255, 9),
    )
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=38))
    return Image.alpha_composite(base, overlay)


def _draw_hairline_frame(
    canvas: Image.Image,
    *,
    frame_rgb: tuple[int, int, int],
    is_premium: bool,
) -> None:
    width, height = canvas.size
    draw = ImageDraw.Draw(canvas)
    draw.rectangle(
        [(18, 18), (width - 19, height - 19)],
        outline=(*frame_rgb, 145 if is_premium else 90),
        width=1,
    )
    if is_premium:
        draw.rectangle(
            [(25, 25), (width - 26, height - 26)],
            outline=(*frame_rgb, 80),
            width=1,
        )
    # Corner architectural ticks
    for cx, cy, dx, dy in (
        (18, 18, 14, 14),
        (width - 19, 18, -14, 14),
        (18, height - 19, 14, -14),
        (width - 19, height - 19, -14, -14),
    ):
        draw.line([(cx, cy), (cx + dx, cy)], fill=(*frame_rgb, 210), width=2)
        draw.line([(cx, cy), (cx, cy + dy)], fill=(*frame_rgb, 210), width=2)


def _draw_circular_avatar(
    canvas: Image.Image,
    avatar_img: Image.Image | None,
    *,
    center: tuple[int, int],
    diameter: int,
    ring_rgb: tuple[int, int, int],
    initials: str,
) -> None:
    cx, cy = center
    radius = diameter // 2
    scale = 2
    hi_d = diameter * scale

    if avatar_img is None:
        # Elegant Noir monogram avatar fallback
        hi_av = Image.new("RGBA", (hi_d, hi_d), (24, 24, 24, 255))
        adraw = ImageDraw.Draw(hi_av)
        font = FontResolver.get_font("serif", int(hi_d * 0.42))
        bbox = adraw.textbbox((0, 0), initials[:2].upper(), font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        adraw.text(
            ((hi_d - tw) / 2, (hi_d - th) / 2 - bbox[1]),
            initials[:2].upper(),
            font=font,
            fill=(245, 245, 240, 255),
        )
    else:
        hi_av = ImageOps.fit(avatar_img, (hi_d, hi_d), method=Image.Resampling.LANCZOS)

    mask = Image.new("L", (hi_d, hi_d), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, hi_d - 1, hi_d - 1), fill=255)
    hi_av.putalpha(mask)
    av_final = hi_av.resize((diameter, diameter), Image.Resampling.LANCZOS)

    # Outer accent ring
    draw = ImageDraw.Draw(canvas)
    pad = 5
    draw.ellipse(
        (cx - radius - pad, cy - radius - pad, cx + radius + pad, cy + radius + pad),
        outline=(*ring_rgb, 230),
        width=2,
    )
    canvas.paste(av_final, (cx - radius, cy - radius), av_final)


def _fit_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_family: str,
    start_size: int,
    max_width: int,
    min_size: int = 16,
) -> tuple[str, ImageFont.FreeTypeFont | ImageFont.ImageFont]:
    size = start_size
    while size >= min_size:
        font = FontResolver.get_font(font_family, size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            return text, font
        size -= 2
    font = FontResolver.get_font(font_family, min_size)
    trimmed = text
    while len(trimmed) > 4:
        bbox = draw.textbbox((0, 0), trimmed + "…", font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            return trimmed + "…", font
        trimmed = trimmed[:-1]
    return trimmed, font


def render_welcome_card_sync(
    *,
    username: str,
    server_name: str,
    member_count: int,
    title_template: str = "SELAMAT DATANG",
    subtitle_template: str = "Tamu kehormatan telah tiba di {server}",
    font_family: str = "serif",
    text_color: str = "#F5F5F0",
    frame_color: str = "#E5E5E5",
    is_premium: bool = False,
    is_goodbye: bool = False,
    bg_image_bytes: bytes | None = None,
    bg_local_path: str | None = None,
    avatar_bytes: bytes | None = None,
) -> bytes:
    """Render a 960x420 Noir Concierge Welcome or Goodbye PNG card."""
    width, height = 960, 420

    # Enforce Standard tier lock if non-premium
    eff_font = font_family if is_premium else "serif"
    eff_text_rgb = _hex_to_rgb(text_color if is_premium else "#F5F5F0", "#F5F5F0")
    eff_frame_rgb = _hex_to_rgb(frame_color if is_premium else "#E5E5E5", "#E5E5E5")
    silver_rgb = (160, 160, 165)

    bg_img = _load_bytes_image(bg_image_bytes) or _load_local_bg(bg_local_path)
    if bg_img is not None:
        fitted = ImageOps.fit(bg_img, (width, height), method=Image.Resampling.LANCZOS)
        # Subtle editorial dark veil so typography stays razor-sharp
        veil = Image.new("RGBA", (width, height), (10, 10, 10, 155))
        canvas = Image.alpha_composite(fitted, veil)
    else:
        canvas = _create_noir_backdrop(width, height)

    _draw_hairline_frame(canvas, frame_rgb=eff_frame_rgb, is_premium=is_premium)

    avatar_img = _load_bytes_image(avatar_bytes)
    _draw_circular_avatar(
        canvas,
        avatar_img,
        center=(width // 2, 134),
        diameter=134,
        ring_rgb=eff_frame_rgb,
        initials=username or "DV",
    )

    draw = ImageDraw.Draw(canvas)

    # Kicker line
    kicker = (
        f"⚜️  ROYAL SUITE  •  {server_name.upper()}"
        if is_premium
        else f"NOIR CONCIERGE  •  {server_name.upper()}"
    )
    kicker_text, kicker_font = _fit_text(draw, kicker, "mono", 14, 780, 11)
    kb = draw.textbbox((0, 0), kicker_text, font=kicker_font)
    draw.text(
        ((width - (kb[2] - kb[0])) / 2, 224),
        kicker_text,
        font=kicker_font,
        fill=(*eff_frame_rgb, 215),
    )

    # Main Title
    default_title = "SELAMAT JALAN" if is_goodbye else "SELAMAT DATANG"
    rendered_title = render_template(
        title_template or default_title,
        user=username,
        mention=f"@{username}",
        server=server_name,
        membercount=member_count,
    )
    main_line = f"{rendered_title} — {username}" if rendered_title.upper() in {"WELCOME", "SELAMAT DATANG", "SELAMAT JALAN", "GOODBYE"} else rendered_title
    title_text, title_font = _fit_text(draw, main_line, eff_font, 40, 820, 20)
    tb = draw.textbbox((0, 0), title_text, font=title_font)
    draw.text(
        ((width - (tb[2] - tb[0])) / 2, 254),
        title_text,
        font=title_font,
        fill=(*eff_text_rgb, 255),
    )

    # Poetic Subtitle
    rendered_sub = render_template(
        subtitle_template or "Tamu kehormatan telah tiba di {server}",
        user=username,
        mention=f"@{username}",
        server=server_name,
        membercount=member_count,
    )
    sub_text, sub_font = _fit_text(draw, rendered_sub, "modern", 20, 800, 14)
    sb = draw.textbbox((0, 0), sub_text, font=sub_font)
    draw.text(
        ((width - (sb[2] - sb[0])) / 2, 314),
        sub_text,
        font=sub_font,
        fill=(*silver_rgb, 240),
    )

    # Bottom hairline divider + Member counter
    draw.line([(width // 2 - 110, 355), (width // 2 + 110, 355)], fill=(*eff_frame_rgb, 95), width=1)
    badge = f"Tamu Kehormatan ke-{member_count}" if not is_goodbye else f"Sisa Tamu: {member_count}"
    badge_font = FontResolver.get_font("mono", 14)
    bb = draw.textbbox((0, 0), badge, font=badge_font)
    draw.text(
        ((width - (bb[2] - bb[0])) / 2, 366),
        badge,
        font=badge_font,
        fill=(*eff_text_rgb, 225),
    )

    out = io.BytesIO()
    canvas.convert("RGB").save(out, format="PNG", optimize=True)
    return out.getvalue()


def render_rank_card_sync(
    *,
    username: str,
    level: int,
    rank: int,
    current_xp: int,
    needed_xp: int,
    total_xp: int,
    font_family: str = "serif",
    accent_color: str = "#E5E5E5",
    is_premium: bool = False,
    bg_image_bytes: bytes | None = None,
    bg_local_path: str | None = None,
    avatar_bytes: bytes | None = None,
) -> bytes:
    """Render a 920x300 Noir Concierge Rank Card PNG."""
    width, height = 920, 300
    eff_font = font_family if is_premium else "serif"
    eff_accent_rgb = _hex_to_rgb(accent_color if is_premium else "#E5E5E5", "#E5E5E5")
    ivory_rgb = (245, 245, 240)
    silver_rgb = (142, 142, 147)

    bg_img = _load_bytes_image(bg_image_bytes) if is_premium else None
    if bg_img is None and is_premium:
        bg_img = _load_local_bg(bg_local_path)

    if bg_img is not None:
        fitted = ImageOps.fit(bg_img, (width, height), method=Image.Resampling.LANCZOS)
        veil = Image.new("RGBA", (width, height), (10, 10, 10, 165))
        canvas = Image.alpha_composite(fitted, veil)
    else:
        canvas = _create_noir_backdrop(width, height)

    _draw_hairline_frame(canvas, frame_rgb=eff_accent_rgb, is_premium=is_premium)

    avatar_img = _load_bytes_image(avatar_bytes)
    _draw_circular_avatar(
        canvas,
        avatar_img,
        center=(135, height // 2),
        diameter=148,
        ring_rgb=eff_accent_rgb,
        initials=username or "DV",
    )

    draw = ImageDraw.Draw(canvas)
    # Kicker
    kicker_font = FontResolver.get_font("mono", 13)
    kicker_label = "⚜️ ROYAL SUITE LEDGER" if is_premium else "🕯️ KARTU KEHORMATAN"
    draw.text((250, 56), kicker_label, font=kicker_font, fill=(*eff_accent_rgb, 210))

    # Username
    name_text, name_font = _fit_text(draw, username, eff_font, 38, 410, 20)
    draw.text((250, 82), name_text, font=name_font, fill=(*ivory_rgb, 255))

    # Rank & Level on right
    stat_text = f"PERINGKAT #{rank}   •   DERAJAT {level}"
    stat_font = FontResolver.get_font("mono", 17)
    sb = draw.textbbox((0, 0), stat_text, font=stat_font)
    draw.text((width - 54 - (sb[2] - sb[0]), 94), stat_text, font=stat_font, fill=(*eff_accent_rgb, 255))

    # XP Progress Bar
    bar_x, bar_y, bar_w, bar_h = 250, 178, 616, 22
    draw.rounded_rectangle(
        [(bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h)],
        radius=11,
        fill=(31, 31, 31, 255),
        outline=(42, 42, 42, 255),
        width=1,
    )
    ratio = max(0.0, min(1.0, current_xp / max(1, needed_xp)))
    fill_w = max(22 if ratio > 0 else 0, int(bar_w * ratio))
    if fill_w > 0:
        draw.rounded_rectangle(
            [(bar_x, bar_y), (bar_x + fill_w, bar_y + bar_h)],
            radius=11,
            fill=(*eff_accent_rgb, 255),
        )

    xp_font = FontResolver.get_font("mono", 15)
    draw.text(
        (250, 214),
        f"{current_xp:,} / {needed_xp:,} XP  (Total Akumulasi: {total_xp:,} XP)",
        font=xp_font,
        fill=(*silver_rgb, 245),
    )

    out = io.BytesIO()
    canvas.convert("RGB").save(out, format="PNG", optimize=True)
    return out.getvalue()


async def render_welcome_card_async(
    *,
    bg_url: str | None = None,
    avatar_url: str | None = None,
    **kwargs: Any,
) -> bytes:
    is_inline_or_local = bool(bg_url and (bg_url.startswith("/") or bg_url.startswith("data:image/")))
    bg_bytes = await _fetch_remote_bytes(bg_url) if (bg_url and not is_inline_or_local) else None
    avatar_bytes = await _fetch_remote_bytes(avatar_url) if avatar_url else None
    return await asyncio.to_thread(
        render_welcome_card_sync,
        bg_image_bytes=bg_bytes,
        bg_local_path=bg_url if is_inline_or_local else None,
        avatar_bytes=avatar_bytes,
        **kwargs,
    )


async def render_rank_card_async(
    *,
    bg_url: str | None = None,
    avatar_url: str | None = None,
    **kwargs: Any,
) -> bytes:
    is_inline_or_local = bool(bg_url and (bg_url.startswith("/") or bg_url.startswith("data:image/")))
    bg_bytes = await _fetch_remote_bytes(bg_url) if (bg_url and not is_inline_or_local) else None
    avatar_bytes = await _fetch_remote_bytes(avatar_url) if avatar_url else None
    return await asyncio.to_thread(
        render_rank_card_sync,
        bg_image_bytes=bg_bytes,
        bg_local_path=bg_url if is_inline_or_local else None,
        avatar_bytes=avatar_bytes,
        **kwargs,
    )
