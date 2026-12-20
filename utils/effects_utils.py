
from PIL import Image, ImageEnhance
import numpy as np


def ken_burns_zoom(clip, zoom_factor=1.1):
    """
    Applies a slow zoom-in effect.
    zoom_factor > 1 means zoom in
    """
    duration = clip.duration

    def zoom(t):
        return 1 + (zoom_factor - 1) * (t / duration)

    return clip.resized(lambda t: zoom(t))

def ken_burns_effect(clip, zoom_factor=1.1):
    duration = clip.duration
    w, h = clip.size

    original_frame = clip.get_frame(0)

    def frame_func(t):
        progress = t / duration

        scale = 1 + (zoom_factor - 1) * progress

        new_w = int(w * scale)
        new_h = int(h * scale)

        img = Image.fromarray(original_frame)
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        # center crop
        x = (new_w - w) // 2
        y = (new_h - h) // 2

        img = img.crop((x, y, x + w, y + h))

        return np.array(img)

    return clip.with_updated_frame_function(frame_func)


def apply_color_grade(clip, style):
    if (
        style.tint_strength == 0
        and style.saturation == 1
        and style.contrast == 1
    ):
        return clip

    def grade_frame(t):
        image = Image.fromarray(clip.get_frame(t))
        alpha = image.getchannel("A") if image.mode == "RGBA" else None
        image = image.convert("RGB")

        if style.saturation != 1:
            image = ImageEnhance.Color(image).enhance(style.saturation)
        if style.contrast != 1:
            image = ImageEnhance.Contrast(image).enhance(style.contrast)
        if style.tint_color is not None and style.tint_strength > 0:
            tint = Image.new("RGB", image.size, style.tint_color)
            image = Image.blend(image, tint, style.tint_strength)

        if alpha is not None:
            image.putalpha(alpha)
        return np.array(image)

    return clip.with_updated_frame_function(grade_frame)
