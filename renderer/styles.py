from dataclasses import dataclass
from typing import Optional, Tuple


RGB = Tuple[int, int, int]
RGBA = Tuple[int, int, int, int]
BOLD_SANS_FONT = "DejaVuSans-Bold.ttf"


@dataclass(frozen=True)
class RenderStyle:
    name: str
    background_mode: str
    background_color: RGB
    media_scale: float
    zoom_factor: float
    transition: str
    transition_duration: float
    tint_color: Optional[RGB]
    tint_strength: float
    saturation: float
    contrast: float
    title_font: str
    subtitle_font: str
    title_color: RGBA
    subtitle_color: RGBA
    text_shadow: Optional[RGBA]
    caption_gradient_start: RGBA
    caption_gradient_end: RGBA
    caption_border: RGBA
    caption_accent: RGBA
    title_position: float
    title_size: float
    subtitle_size: float
    title_animation_duration: float
    end_card_zoom: float
    end_card_fade_in: float
    end_card_fade_out: float


STYLE_PRESETS = {
    "cinematic": RenderStyle(
        name="cinematic",
        background_mode="blur",
        background_color=(24, 32, 49),
        media_scale=1.0,
        zoom_factor=1.10,
        transition="crossfade",
        transition_duration=1.0,
        tint_color=(244, 194, 118),
        tint_strength=0.025,
        saturation=0.95,
        contrast=1.03,
        title_font=BOLD_SANS_FONT,
        subtitle_font="DejaVuSans.ttf",
        title_color=(255, 247, 226, 255),
        subtitle_color=(242, 240, 232, 255),
        text_shadow=(0, 0, 0, 125),
        caption_gradient_start=(12, 22, 38, 225),
        caption_gradient_end=(22, 41, 68, 195),
        caption_border=(218, 179, 110, 185),
        caption_accent=(231, 191, 119, 255),
        title_position=0.76,
        title_size=0.06,
        subtitle_size=0.035,
        title_animation_duration=0.8,
        end_card_zoom=1.05,
        end_card_fade_in=0.8,
        end_card_fade_out=1.0,
    ),
    "postcard": RenderStyle(
        name="postcard",
        background_mode="solid",
        background_color=(241, 226, 194),
        media_scale=0.88,
        zoom_factor=1.03,
        transition="crossfade",
        transition_duration=0.35,
        tint_color=(255, 239, 196),
        tint_strength=0.025,
        saturation=1.08,
        contrast=0.98,
        title_font="DejaVuSans-Oblique.ttf",
        subtitle_font="DejaVuSans.ttf",
        title_color=(84, 55, 37, 255),
        subtitle_color=(112, 78, 53, 255),
        text_shadow=(255, 249, 230, 190),
        caption_gradient_start=(255, 249, 230, 242),
        caption_gradient_end=(237, 220, 184, 232),
        caption_border=(139, 94, 58, 205),
        caption_accent=(161, 104, 61, 255),
        title_position=0.12,
        title_size=0.055,
        subtitle_size=0.032,
        title_animation_duration=0.65,
        end_card_zoom=1.03,
        end_card_fade_in=0.45,
        end_card_fade_out=0.7,
    ),
    "retro-film": RenderStyle(
        name="retro-film",
        background_mode="blur",
        background_color=(45, 33, 22),
        media_scale=0.98,
        zoom_factor=1.06,
        transition="crossfade",
        transition_duration=0.65,
        tint_color=(196, 148, 82),
        tint_strength=0.065,
        saturation=0.82,
        contrast=0.97,
        title_font="DejaVuSansCondensed-Bold.ttf",
        subtitle_font="DejaVuSans-Oblique.ttf",
        title_color=(255, 225, 172, 255),
        subtitle_color=(241, 211, 165, 255),
        text_shadow=(0, 0, 0, 130),
        caption_gradient_start=(34, 29, 25, 228),
        caption_gradient_end=(69, 52, 32, 210),
        caption_border=(191, 150, 87, 190),
        caption_accent=(219, 171, 94, 255),
        title_position=0.78,
        title_size=0.058,
        subtitle_size=0.033,
        title_animation_duration=0.8,
        end_card_zoom=1.035,
        end_card_fade_in=0.75,
        end_card_fade_out=1.0,
    ),
    "beat-pop": RenderStyle(
        name="beat-pop",
        background_mode="solid",
        background_color=(28, 13, 39),
        media_scale=0.94,
        zoom_factor=1.14,
        transition="cut",
        transition_duration=0.0,
        tint_color=None,
        tint_strength=0.0,
        saturation=1.2,
        contrast=1.08,
        title_font=BOLD_SANS_FONT,
        subtitle_font=BOLD_SANS_FONT,
        title_color=(255, 255, 255, 255),
        subtitle_color=(255, 244, 195, 255),
        text_shadow=(65, 12, 49, 150),
        caption_gradient_start=(38, 15, 57, 238),
        caption_gradient_end=(103, 26, 92, 224),
        caption_border=(74, 225, 247, 225),
        caption_accent=(255, 222, 72, 255),
        title_position=0.48,
        title_size=0.07,
        subtitle_size=0.038,
        title_animation_duration=0.45,
        end_card_zoom=1.08,
        end_card_fade_in=0.2,
        end_card_fade_out=0.3,
    ),
}

STYLE_NAMES = tuple(STYLE_PRESETS)
DEFAULT_STYLE = STYLE_PRESETS["cinematic"]


def get_style(name):
    try:
        return STYLE_PRESETS[name]
    except KeyError:
        choices = ", ".join(STYLE_NAMES)
        raise ValueError(f"Unknown style '{name}'. Choose one of: {choices}")
