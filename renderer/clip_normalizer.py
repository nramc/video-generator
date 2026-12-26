from moviepy import ColorClip, CompositeVideoClip, ImageClip
from PIL import Image, ImageFilter, ImageOps
import numpy as np

from renderer.styles import DEFAULT_STYLE


def fit_size(source_size, resolution, style=DEFAULT_STYLE):
    w, h = source_size
    target_w, target_h = resolution
    scale = min(target_w / w, target_h / h) * style.media_scale
    return int(w * scale), int(h * scale)


def normalize_clip(clip, resolution=(1280, 720), style=DEFAULT_STYLE):
    new_w, new_h = fit_size(clip.size, resolution, style)

    clip = clip.resized((new_w, new_h))

    if style.background_mode == "blur":
        frame = clip.get_frame(0)
        img = Image.fromarray(frame)
        img = ImageOps.exif_transpose(img)
        img = img.resize(resolution)
        img = img.filter(ImageFilter.GaussianBlur(25))
        background = ImageClip(np.array(img)).with_duration(clip.duration)
    else:
        background = ColorClip(
            size=resolution,
            color=style.background_color,
            duration=clip.duration,
        )

    clip = clip.with_position(("center", "center"))

    return CompositeVideoClip([background, clip])