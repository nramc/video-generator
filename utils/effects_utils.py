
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

def ken_burns_effect(clip, zoom_factor=1.1, focus=(0.5, 0.5)):
    """
    Zooms in while the view drifts from the frame center toward `focus`
    (normalized x, y). The crop window is clamped, so it never leaves the frame.
    """
    duration = clip.duration
    w, h = clip.size
    focus_x, focus_y = focus[0] * w, focus[1] * h

    original_frame = clip.get_frame(0)
    image = Image.fromarray(original_frame)

    def frame_func(t):
        progress = min(max(t / duration, 0), 1)

        scale = 1 + (zoom_factor - 1) * progress
        crop_w = w / scale
        crop_h = h / scale

        center_x = w / 2 + (focus_x - w / 2) * progress
        center_y = h / 2 + (focus_y - h / 2) * progress
        left = min(max(center_x - crop_w / 2, 0), w - crop_w)
        top = min(max(center_y - crop_h / 2, 0), h - crop_h)

        cropped = image.resize(
            (w, h),
            Image.Resampling.LANCZOS,
            box=(left, top, left + crop_w, top + crop_h),
        )
        return np.array(cropped)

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
