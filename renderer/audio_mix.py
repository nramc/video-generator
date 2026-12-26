import numpy as np
import pyloudnorm

DUCK_RAMP = 0.5  # seconds to lower the music before a clip's sound starts and to raise it after
CLIP_AUDIO_FADE = 0.1  # avoids clicks where a clip's sound starts and stops
MAX_BOOST_DB = 20  # a very quiet recording is not turned up further, to keep its noise down
PEAK_CEILING = 0.8  # about -2 dBFS, leaves room for the ducked music underneath
ANALYSIS_RATE = 22050
MIN_SECONDS = 0.5  # shorter audio cannot be measured reliably


def merge_intervals(intervals, gap):
    """Sorts intervals and joins those closer than `gap` seconds."""
    merged = []
    for start, end in sorted(intervals):
        if merged and start - merged[-1][1] <= gap:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def duck_gain(t, intervals, level, ramp=DUCK_RAMP):
    """Music volume factor at time(s) t: `level` inside intervals, 1 outside, smooth ramps between."""
    t = np.asarray(t, dtype=float)
    merged = merge_intervals(intervals, 2 * ramp)
    if not merged:
        return np.ones_like(t)

    xs, amount = [], []
    for start, end in merged:
        xs += [start - ramp, start, end, end + ramp]
        amount += [0.0, 1.0, 1.0, 0.0]
    depth = np.interp(t, xs, amount, left=0.0, right=0.0)
    depth = depth * depth * (3 - 2 * depth)  # smoothstep
    return 1 - (1 - level) * depth


def duck_music(track, intervals, level, ramp=DUCK_RAMP):
    if not intervals:
        return track

    def apply(get_frame, t):
        frame = get_frame(t)
        gain = duck_gain(t, intervals, level, ramp)
        return frame * gain[:, None] if np.ndim(t) else frame * gain

    return track.transform(apply)


def measure_loudness(audio):
    """Returns (integrated LUFS, peak) of an audio clip, or None if it is too short or silent."""
    if audio.duration < MIN_SECONDS:
        return None
    samples = audio.to_soundarray(fps=ANALYSIS_RATE)
    if samples.size == 0:
        return None
    peak = float(np.abs(samples).max())
    lufs = pyloudnorm.Meter(ANALYSIS_RATE).integrated_loudness(samples)
    if peak <= 0 or not np.isfinite(lufs):
        return None
    return float(lufs), peak


def gain_to_target(lufs, peak, target_lufs):
    """
    Linear gain that brings `lufs` to `target_lufs`: boost capped at MAX_BOOST_DB,
    never so much that the peak would exceed PEAK_CEILING.
    """
    gain = 10 ** (min(target_lufs - lufs, MAX_BOOST_DB) / 20)
    return min(gain, PEAK_CEILING / peak)
