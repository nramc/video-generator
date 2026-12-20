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
    card_color: Optional[RGBA]
    card_outline: Optional[RGBA]
    card_shadow: Optional[RGBA]
    text_shadow: Optional[RGBA]
    title_position: float
    title_size: float
    subtitle_size: float
    card_padding: float
    card_radius: float
    title_animation_duration: float
    end_card_vignette: float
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
        card_color=(19, 34, 58, 225),
        card_outline=(225, 185, 112, 190),
        card_shadow=(0, 0, 0, 100),
        text_shadow=(0, 0, 0, 125),
        title_position=0.70,
        title_size=0.06,
        subtitle_size=0.035,
        card_padding=0.035,
        card_radius=0.028,
        title_animation_duration=0.8,
        end_card_vignette=0.25,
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
        card_color=(255, 249, 230, 245),
        card_outline=(157, 111, 70, 220),
        card_shadow=(74, 49, 31, 75),
        text_shadow=None,
        title_position=0.12,
        title_size=0.055,
        subtitle_size=0.032,
        card_padding=0.03,
        card_radius=0.02,
        title_animation_duration=0.65,
        end_card_vignette=0.08,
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
        tint_strength=0.12,
        saturation=0.72,
        contrast=0.95,
        title_font="DejaVuSansCondensed-Bold.ttf",
        subtitle_font="DejaVuSans-Oblique.ttf",
        title_color=(255, 225, 172, 255),
        subtitle_color=(241, 211, 165, 255),
        card_color=(54, 37, 22, 220),
        card_outline=(207, 158, 84, 170),
        card_shadow=(18, 11, 5, 120),
        text_shadow=(0, 0, 0, 130),
        title_position=0.74,
        title_size=0.058,
        subtitle_size=0.033,
        card_padding=0.034,
        card_radius=0.012,
        title_animation_duration=0.8,
        end_card_vignette=0.38,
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
        card_color=(240, 48, 136, 245),
        card_outline=(255, 238, 85, 255),
        card_shadow=(8, 2, 18, 150),
        text_shadow=(65, 12, 49, 150),
        title_position=0.48,
        title_size=0.07,
        subtitle_size=0.038,
        card_padding=0.04,
        card_radius=0.04,
        title_animation_duration=0.45,
        end_card_vignette=0.12,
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
