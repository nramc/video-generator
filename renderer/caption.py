from moviepy import CompositeVideoClip, ImageClip
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import numpy as np

from renderer.animation import animate_card
from renderer.styles import DEFAULT_STYLE


FONT_DIRECTORY = Path(__file__).resolve().parents[1] / "assets/fonts/dejavu-sans"


def add_title_overlay(clip, title, subtitle=None, duration=5, style=DEFAULT_STYLE):
    w, h = clip.size

    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    title_font = ImageFont.truetype(
        str(FONT_DIRECTORY / style.title_font),
        int(h * style.title_size),
    )
    subtitle_font = ImageFont.truetype(
        str(FONT_DIRECTORY / style.subtitle_font),
        int(h * style.subtitle_size),
    )

    t_bbox = draw.textbbox((0, 0), title, font=title_font)
    t_w = t_bbox[2] - t_bbox[0]
    t_h = t_bbox[3] - t_bbox[1]

    if subtitle:
        s_bbox = draw.textbbox((0, 0), subtitle, font=subtitle_font)
        s_w = s_bbox[2] - s_bbox[0]
        s_h = s_bbox[3] - s_bbox[1]
    else:
        s_w = s_h = 0

    # ✅ block dimensions
    max_w = max(t_w, s_w)
    total_h = t_h + (s_h + 10 if subtitle else 0)

    x = (w - max_w) // 2
    y = int(h * style.title_position)
    padding = max(8, int(h * style.card_padding))
    radius = max(0, int(h * style.card_radius))
    card_bounds = (
        x - padding,
        y - padding,
        x + max_w + padding,
        y + total_h + padding,
    )

    if style.card_color is not None:
        if style.card_shadow is not None:
            shadow_offset = max(2, int(h * 0.006))
            draw.rounded_rectangle(
                tuple(coordinate + shadow_offset for coordinate in card_bounds),
                radius=radius,
                fill=style.card_shadow,
            )
        draw.rounded_rectangle(
            card_bounds,
            radius=radius,
            fill=style.card_color,
            outline=style.card_outline,
            width=max(1, int(h * 0.003)),
        )

    tx = (w - t_w) // 2
    shadow_offset = max(1, int(h * 0.003))
    if style.text_shadow is not None:
        draw.text(
            (tx + shadow_offset, y + shadow_offset),
            title,
            font=title_font,
            fill=style.text_shadow,
        )
    draw.text((tx, y), title, font=title_font, fill=style.title_color)

    if subtitle:
        sy = y + t_h + 10
        sx = (w - s_w) // 2

        if style.text_shadow is not None:
            draw.text(
                (sx + shadow_offset, sy + shadow_offset),
                subtitle,
                font=subtitle_font,
                fill=style.text_shadow,
            )
        draw.text((sx, sy), subtitle, font=subtitle_font, fill=style.subtitle_color)

    txt_clip = ImageClip(np.array(img)).with_duration(duration)

    animated = animate_card(txt_clip, duration=style.title_animation_duration)

    return CompositeVideoClip([clip, animated])
