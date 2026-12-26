from __future__ import annotations

import io

from PIL import Image

from doctorvash.services.image_engine import render_rank_card_sync, render_welcome_card_sync

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def test_welcome_and_goodbye_cards_render_all_fonts():
    for font_family in ("serif", "calligraphy", "modern"):
        png_bytes = render_welcome_card_sync(
            username="Lord Vash",
            server_name="Istana Noir",
            member_count=42,
            font_family=font_family,
            text_color="#F5F5F0",
            frame_color="#E5E5E5",
            is_premium=True,
        )
        assert png_bytes.startswith(PNG_MAGIC)
        img = Image.open(io.BytesIO(png_bytes))
        assert img.size == (960, 420)

    goodbye_bytes = render_welcome_card_sync(
        username="Tamu Lama",
        server_name="Istana Noir",
        member_count=41,
        is_goodbye=True,
        is_premium=False,
    )
    assert goodbye_bytes.startswith(PNG_MAGIC)
    assert Image.open(io.BytesIO(goodbye_bytes)).size == (960, 420)


def test_rank_card_renders_standard_and_royal():
    for is_prem in (False, True):
        png_bytes = render_rank_card_sync(
            username="Nyonya Elara",
            level=15,
            rank=2,
            current_xp=540,
            needed_xp=1200,
            total_xp=11200,
            font_family="calligraphy",
            accent_color="#D4AF37",
            is_premium=is_prem,
        )
        assert png_bytes.startswith(PNG_MAGIC)
        img = Image.open(io.BytesIO(png_bytes))
        assert img.size == (920, 300)
