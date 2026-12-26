
from PIL import Image, ImageOps
from moviepy import ImageClip
import numpy as np


def load_image_clip(path, duration, max_size=None):
    img = Image.open(path)

    if max_size:
        # decode JPEGs at reduced size and cap the longest side
        img.draft("RGB", (max_size, max_size))

    # ✅ FIX: apply EXIF orientation
    img = ImageOps.exif_transpose(img)

    if max_size:
        img.thumbnail((max_size, max_size), Image.Resampling.BILINEAR)

    return ImageClip(np.array(img), duration=duration)

