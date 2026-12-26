import math

import cv2
import numpy as np
from moviepy import VideoFileClip

SAMPLE_STEP = 0.5  # seconds between analysed frames
ANALYSIS_SIZE = 160  # longest side of analysed frames
AUDIO_FPS = 8000
WEIGHTS = {"motion": 0.5, "sharpness": 0.3, "audio": 0.2}


def analyze_video(path, step=SAMPLE_STEP):
    """
    Returns per-`step` interest samples for a video, or None when it can't be analysed.
    Local and deterministic: frame-difference motion, Laplacian sharpness, audio RMS.
    """
    try:
        return _analyze(path, step)
    except Exception as error:  # a broken clip must not stop the whole render
        print(f"⚠️ Highlight analysis failed for {path}: {error}")
        return None


def _analyze(path, step):
    probe = VideoFileClip(path, audio=False)
    width, height = probe.size
    probe.close()

    scale = min(1.0, ANALYSIS_SIZE / max(width, height))
    clip = VideoFileClip(
        path, target_resolution=(max(2, round(width * scale)), max(2, round(height * scale)))
    )
    try:
        count = max(1, int(clip.duration / step))
        grays = [
            cv2.cvtColor(clip.get_frame(min(i * step, clip.duration - 0.05)), cv2.COLOR_RGB2GRAY)
            for i in range(count)
        ]
        audio = _audio_energy(clip, count, step)
    finally:
        clip.close()

    sharpness = np.array([cv2.Laplacian(g, cv2.CV_64F).var() for g in grays])
    motion = np.array(
        [0.0]
        + [float(np.abs(grays[i].astype(int) - grays[i - 1]).mean()) for i in range(1, count)]
    )
    if count > 1:
        motion[0] = motion[1]

    return {
        "step": step,
        "scores": combine_scores(motion, sharpness, audio),
    }


def _audio_energy(clip, count, step):
    if clip.audio is None:
        return None
    try:
        samples = clip.audio.to_soundarray(fps=AUDIO_FPS)
    except Exception:
        return None
    if samples.size == 0:
        return None

    mono = samples.mean(axis=1) if samples.ndim > 1 else samples
    window = int(AUDIO_FPS * step)
    energy = np.array(
        [
            math.sqrt(float(np.mean(np.square(mono[i * window : (i + 1) * window]))))
            if len(mono[i * window : (i + 1) * window])
            else 0.0
            for i in range(count)
        ]
    )
    return energy if energy.max() > 0 else None


def rank_normalize(values):
    """Percentile rank in 0..1, robust against outliers (ties share the mean rank)."""
    values = np.asarray(values, dtype=float)
    if len(values) < 2:
        return np.full(len(values), 0.5)
    order = values.argsort(kind="stable")
    ranks = np.empty(len(values))
    ranks[order] = np.arange(len(values))
    for value in np.unique(values):
        mask = values == value
        ranks[mask] = ranks[mask].mean()
    return ranks / (len(values) - 1)


def combine_scores(motion, sharpness, audio=None):
    parts = {"motion": motion, "sharpness": sharpness}
    if audio is not None:
        parts["audio"] = audio

    total = sum(WEIGHTS[name] for name in parts)
    return sum(WEIGHTS[name] * rank_normalize(values) for name, values in parts.items()) / total


def best_window(scores, step, duration, video_length, used_segments=()):
    """
    Picks the start of the `duration`-long window with the best mean score that
    overlaps already used segments the least. Ties go to the earliest start.
    Returns (start, score).
    """
    max_start = max(0.0, video_length - duration)
    window = min(len(scores), max(1, math.ceil(duration / step)))
    best = None

    for index in range(len(scores) - window + 1):
        start = min(index * step, max_start)
        end = start + duration
        overlap = sum(
            max(0.0, min(end, used_end) - max(start, used_start))
            for used_start, used_end in used_segments
        )
        score = float(np.mean(scores[index : index + window]))
        key = (round(overlap / duration, 6), -score, start)
        if best is None or key < best[0]:
            best = (key, start, score)

    return best[1], best[2]
