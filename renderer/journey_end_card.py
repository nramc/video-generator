from moviepy import ColorClip, CompositeVideoClip

from renderer.clip_normalizer import normalize_clip
from renderer.image_loader import load_image_clip
from moviepy.video.fx import FadeIn, FadeOut, Resize
from renderer.styles import DEFAULT_STYLE
from utils.effects_utils import apply_color_grade


def get_end_card(resolution=(1280, 720), style=DEFAULT_STYLE):
    duration = 5.0

    clip = load_image_clip("assets/images/journey-end-card.png", duration=duration)
    clip = apply_color_grade(clip, style)
    clip = clip.with_effects([
        Resize(lambda t: 1 + (style.end_card_zoom - 1) * smoothstep(t / duration))
    ])
    clip = normalize_clip(clip, resolution=resolution, style=style)

    vignette = ColorClip(size=clip.size, color=(0, 0, 0), duration=duration)
    vignette = vignette.with_opacity(style.end_card_vignette)
    final = CompositeVideoClip([clip, vignette])

    final = final.with_effects([
        FadeIn(style.end_card_fade_in),
        FadeOut(style.end_card_fade_out),
    ])


    return final


# Helper easing function (more cinematic than linear zoom)
def smoothstep(x):
    return x * x * (3 - 2 * x)