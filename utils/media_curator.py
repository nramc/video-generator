from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
import os

import cv2
import numpy as np
from PIL import Image, ImageOps

from utils.media_loader import IMAGE_EXTENSIONS

ANALYSIS_SIZE = 512
BLUR_THRESHOLD = 15.0  # variance of the Laplacian at ANALYSIS_SIZE
DUPLICATE_DISTANCE = 6  # max differing bits of the 64-bit hash
ORDER_MODES = ("shuffle", "date", "scene")

EXIF_IFD = 0x8769
EXIF_DATE_TAKEN = 36867
EXIF_DATE_MODIFIED = 306
EXIF_DATE_FORMAT = "%Y:%m:%d %H:%M:%S"


@dataclass
class ImageInfo:
    path: str
    sharpness: float
    hash_bits: np.ndarray
    histogram: np.ndarray
    taken: float


@dataclass
class CurationResult:
    files: list
    dropped: list = field(default_factory=list)  # (path, reason)


def curate_media(media_files, order="shuffle", drop_blurry=True, drop_duplicates=True):
    """
    Drops blurry and near-duplicate images and optionally orders the media.
    Videos are never dropped. Everything runs locally and is deterministic.
    `order`: "shuffle" keeps the input order (the timeline generator shuffles),
    "date" sorts by EXIF capture time, "scene" chains visually similar images.
    """
    if order not in ORDER_MODES:
        raise ValueError(f"order must be one of: {', '.join(ORDER_MODES)}")

    image_paths = [f for f in media_files if f.lower().endswith(IMAGE_EXTENSIONS)]
    other_paths = [f for f in media_files if f not in set(image_paths)]

    with ThreadPoolExecutor(max_workers=4) as executor:
        infos = [i for i in executor.map(analyze_image, image_paths) if i is not None]

    dropped = [(p, "unreadable image") for p in set(image_paths) - {i.path for i in infos}]

    if drop_blurry:
        infos, blurry = split_blurry(infos)
        dropped += blurry
    if drop_duplicates:
        infos, duplicates = split_duplicates(infos)
        dropped += duplicates

    if order == "date":
        files = sorted(
            [(i.taken, i.path) for i in infos]
            + [(file_time(p), p) for p in other_paths]
        )
        files = [path for _, path in files]
    elif order == "scene":
        files = [i.path for i in chain_by_scene(infos)] + sorted(other_paths, key=file_time)
    else:
        kept = {i.path for i in infos}
        files = [f for f in media_files if f in kept or f in set(other_paths)]

    return CurationResult(files=files, dropped=sorted(dropped))


def analyze_image(path):
    try:
        with Image.open(path) as image:
            image.draft("RGB", (ANALYSIS_SIZE * 2, ANALYSIS_SIZE * 2))
            taken = capture_time(image, path)
            rgb = np.array(ImageOps.exif_transpose(image).convert("RGB"))
    except OSError:
        return None

    h, w = rgb.shape[:2]
    scale = ANALYSIS_SIZE / max(h, w)
    if scale < 1:
        rgb = cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    return ImageInfo(
        path=path,
        sharpness=float(cv2.Laplacian(gray, cv2.CV_64F).var()),
        hash_bits=difference_hash(gray),
        histogram=color_histogram(rgb),
        taken=taken,
    )


def capture_time(image, path):
    try:
        exif = image.getexif()
        value = exif.get_ifd(EXIF_IFD).get(EXIF_DATE_TAKEN) or exif.get(EXIF_DATE_MODIFIED)
        return datetime.strptime(str(value).strip(), EXIF_DATE_FORMAT).timestamp()
    except (ValueError, TypeError, OSError):
        return file_time(path)


def file_time(path):
    return os.path.getmtime(path)


def difference_hash(gray):
    small = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA).astype(int)
    return (small[:, 1:] > small[:, :-1]).flatten()


def color_histogram(rgb, bins=4):
    histogram = cv2.calcHist([rgb], [0, 1, 2], None, [bins] * 3, [0, 256] * 3).flatten()
    return histogram / histogram.sum()


def split_blurry(infos):
    sharp = [i for i in infos if i.sharpness >= BLUR_THRESHOLD]
    if not sharp:
        return infos, []  # never drop the whole album
    kept = {i.path for i in sharp}
    dropped = [
        (i.path, f"blurry (sharpness {i.sharpness:.1f} < {BLUR_THRESHOLD:g})")
        for i in infos
        if i.path not in kept
    ]
    return sharp, dropped


def split_duplicates(infos):
    """Greedy grouping; the sharpest image of each group is kept."""
    groups = []
    for info in infos:
        for group in groups:
            if hamming(group[0].hash_bits, info.hash_bits) <= DUPLICATE_DISTANCE:
                group.append(info)
                break
        else:
            groups.append([info])

    kept, dropped = [], []
    for group in groups:
        best = max(group, key=lambda i: i.sharpness)
        kept.append(best)
        dropped += [
            (i.path, f"near-duplicate of {os.path.basename(best.path)}")
            for i in group
            if i is not best
        ]

    kept_paths = {i.path for i in kept}
    return [i for i in infos if i.path in kept_paths], dropped


def hamming(a, b):
    return int((a != b).sum())


def chain_by_scene(infos):
    """Starts at the earliest image, then always moves to the most similar remaining one."""
    remaining = sorted(infos, key=lambda i: (i.taken, i.path))
    if not remaining:
        return []

    ordered = [remaining.pop(0)]
    while remaining:
        last = ordered[-1].histogram
        nearest = min(
            range(len(remaining)),
            key=lambda n: (np.abs(remaining[n].histogram - last).sum(), n),
        )
        ordered.append(remaining.pop(nearest))
    return ordered


def print_curation_report(result):
    if not result.dropped:
        print("✅ Curation: no images dropped")
        return
    print(f"✅ Curation: dropped {len(result.dropped)} image(s)")
    for path, reason in result.dropped:
        print(f"   - {path}: {reason}")
