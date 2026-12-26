import numpy as np

DUCK_RAMP = 0.5  # seconds to lower the music before a clip's sound starts and to raise it after
CLIP_AUDIO_FADE = 0.1  # avoids clicks where a clip's sound starts and stops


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
