from moviepy import CompositeVideoClip, ImageClip
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import numpy as np
from moviepy.video.fx import FadeIn

from renderer.styles import DEFAULT_STYLE


FONT_DIRECTORY = Path(__file__).resolve().parents[1] / "resources/fonts/dejavu-sans"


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

    padding_x = int(h * 0.04)
    padding_y = int(h * 0.025)
    accent_width = max(4, int(h * 0.009))
    accent_gap = max(10, int(h * 0.018))
    max_panel_width = int(w * 0.9)
    content_width = max_panel_width - (padding_x * 2 + accent_width + accent_gap)

    title_lines = _wrap_text(draw, title, title_font, content_width)
    subtitle_lines = _wrap_text(draw, subtitle, subtitle_font, content_width) if subtitle else []
    title_line_height = int(h * style.title_size * 1.25)
    subtitle_line_height = int(h * style.subtitle_size * 1.35)
    section_gap = max(6, int(h * 0.012)) if subtitle_lines else 0

    panel_width = int(
        min(
            max_panel_width,
            max(
                int(w * 0.38),
                max(
                    _measure_lines(draw, title_lines, title_font),
                    _measure_lines(draw, subtitle_lines, subtitle_font),
                )
                + padding_x * 2
                + accent_width
                + accent_gap,
            ),
        )
    )
    panel_height = (
        padding_y * 2
        + len(title_lines) * title_line_height
        + section_gap
        + len(subtitle_lines) * subtitle_line_height
    )
    panel_x = (w - panel_width) // 2
    panel_y = min(
        max(0, int(h * style.title_position)),
        max(0, h - panel_height - int(h * 0.035)),
    )

    _draw_caption_panel(
        img,
        draw,
        (panel_x, panel_y, panel_x + panel_width, panel_y + panel_height),
        style,
        h,
    )

    text_x = panel_x + padding_x + accent_width + accent_gap
    text_y = panel_y + padding_y
    text_y = _draw_lines(
        draw,
        title_lines,
        (text_x, text_y),
        title_font,
        title_line_height,
        style.title_color,
        style.text_shadow,
        h,
    )
    if subtitle_lines:
        _draw_lines(
            draw,
            subtitle_lines,
            (text_x, text_y + section_gap),
            subtitle_font,
            subtitle_line_height,
            style.subtitle_color,
            style.text_shadow,
            h,
        )

    txt_clip = ImageClip(np.array(img)).with_duration(duration)

    animated = txt_clip.with_effects([FadeIn(style.title_animation_duration)])

    return CompositeVideoClip([clip, animated])


def _wrap_text(draw, text, font, max_width):
    lines = []
    current_line = ""

    for word in text.split():
        candidate = f"{current_line} {word}".strip()
        if current_line and draw.textlength(candidate, font=font) > max_width:
            lines.append(current_line)
            current_line = word
        else:
            current_line = candidate

    if current_line:
        lines.append(current_line)

    return lines


def _measure_lines(draw, lines, font):
    return max((draw.textlength(line, font=font) for line in lines), default=0)


def _draw_caption_panel(image, draw, bounds, style, height):
    left, top, right, bottom = bounds
    panel_width = right - left
    panel_height = bottom - top
    radius = max(8, int(height * 0.025))
    border_width = max(1, int(height * 0.0025))
    shadow_offset = max(2, int(height * 0.006))

    draw.rounded_rectangle(
        (
            left + shadow_offset,
            top + shadow_offset,
            right + shadow_offset,
            bottom + shadow_offset,
        ),
        radius=radius,
        fill=(0, 0, 0, 85),
    )

    gradient = np.empty((panel_height, panel_width, 4), dtype=np.uint8)
    for channel, (start, end) in enumerate(
        zip(style.caption_gradient_start, style.caption_gradient_end)
    ):
        gradient[:, :, channel] = np.linspace(
            start,
            end,
            panel_height,
            dtype=np.uint8,
        )[:, np.newaxis]

    gradient_image = Image.fromarray(gradient, mode="RGBA")
    mask = Image.new("L", (panel_width, panel_height), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, panel_width - 1, panel_height - 1),
        radius=radius,
        fill=255,
    )
    image.paste(gradient_image, (left, top), mask)
    draw.rounded_rectangle(
        bounds,
        radius=radius,
        outline=style.caption_border,
        width=border_width,
    )

    accent_width = max(4, int(height * 0.009))
    accent_padding = max(7, int(height * 0.018))
    draw.rounded_rectangle(
        (
            left + accent_padding,
            top + accent_padding,
            left + accent_padding + accent_width,
            bottom - accent_padding,
        ),
        radius=accent_width // 2,
        fill=style.caption_accent,
    )


def _draw_lines(draw, lines, position, font, line_height, color, shadow, height):
    x, y = position
    shadow_offset = max(1, int(height * 0.002))

    for line in lines:
        if shadow is not None:
            draw.text(
                (x + shadow_offset, y + shadow_offset),
                line,
                font=font,
                fill=shadow,
            )
        draw.text((x, y), line, font=font, fill=color)
        y += line_height

    return y
