from pathlib import Path

from renderer.clip_normalizer import normalize_clip
from renderer.image_loader import load_image_clip
from moviepy.video.fx import FadeIn, FadeOut, Resize
from renderer.styles import DEFAULT_STYLE
from utils.effects_utils import apply_color_grade

END_CARD_PATH = Path(__file__).resolve().parents[1] / "resources/branding/journey-end-card.png"


def get_end_card(resolution=(1280, 720), style=DEFAULT_STYLE, max_size=None):
    duration = 5.0

    clip = load_image_clip(str(END_CARD_PATH), duration=duration, max_size=max_size)
    clip = apply_color_grade(clip, style)
    clip = clip.with_effects([
        Resize(lambda t: 1 + (style.end_card_zoom - 1) * smoothstep(t / duration))
    ])
    clip = normalize_clip(clip, resolution=resolution, style=style)

    return clip.with_effects([
        FadeIn(style.end_card_fade_in),
        FadeOut(style.end_card_fade_out),
    ])


# Helper easing function (more cinematic than linear zoom)
def smoothstep(x):
    return x * x * (3 - 2 * x)