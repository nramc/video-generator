import librosa
import numpy as np

PACING_MODES = ("fixed", "energy")
PACING_OPTIONS = ("mode", "downbeats", "bar_beats")
DEFAULT_PACING = {"mode": "energy", "downbeats": True, "bar_beats": 4}
# what analyze_music uses when the caller does not ask for pacing: the original fixed 4-beat grid
LEGACY_PACING = {"mode": "fixed", "downbeats": False, "bar_beats": 4}

FLAT_DB = 3.0  # a track whose bars differ by less than this has no sections worth pacing
AMBIGUOUS_RATIO = 1.1  # the strongest beat position must beat the average by this much to count as the downbeat
HOP = 512


def resolve_pacing(pacing):
    return dict(LEGACY_PACING if pacing is None else pacing)


def beat_strengths(y, sr, beat_times):
    """Low-frequency onset strength (kick and bass) at each beat."""
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP, fmax=250)
    frames = librosa.time_to_frames(beat_times, sr=sr, hop_length=HOP)
    strengths = []
    for frame in frames:
        window = onset[max(0, frame - 1): frame + 2]
        strengths.append(float(window.max()) if window.size else 0.0)
    return np.array(strengths)


def downbeat_phase(strengths, bar_beats):
    """
    Which beat position (0..bar_beats-1) starts a bar: the one with the strongest
    average attack. Falls back to 0 when no position clearly stands out.
    """
    if len(strengths) < bar_beats * 2:
        return 0
    means = [float(np.mean(strengths[phase::bar_beats])) for phase in range(bar_beats)]
    overall = float(np.mean(strengths))
    best = int(np.argmax(means))
    if overall <= 0 or means[best] < overall * AMBIGUOUS_RATIO:
        return 0
    return best


def beat_energies(y, sr, beat_times):
    """Average loudness in dB (relative to the loudest moment) of each beat interval."""
    rms = librosa.feature.rms(y=y, hop_length=HOP)[0]
    if not rms.size or rms.max() <= 0:
        return np.zeros(len(beat_times))
    db = librosa.amplitude_to_db(rms, ref=rms.max())
    frames = list(librosa.time_to_frames(beat_times, sr=sr, hop_length=HOP)) + [len(db)]
    energies = []
    for start, end in zip(frames[:-1], frames[1:]):
        window = db[start: max(end, start + 1)]
        energies.append(float(window.mean()) if window.size else float(db[-1]))
    return np.array(energies)


def clip_lengths(bar_beats):
    """Beats per clip for (loud, normal, quiet) parts: half a bar, one bar, two bars."""
    return max(2, bar_beats // 2), bar_beats, bar_beats * 2


def bar_levels(energies, bar_beats):
    """0 = loud, 1 = normal, 2 = quiet for every bar, from the track's own energy range."""
    bars = np.array([np.mean(energies[i: i + bar_beats]) for i in range(0, len(energies), bar_beats)])
    if len(bars) < 3 or bars.max() - bars.min() < FLAT_DB:
        return [1] * len(bars)
    smooth = np.convolve(np.pad(bars, 1, mode="edge"), np.ones(3) / 3, mode="valid")
    low, high = np.percentile(smooth, [33, 67])
    return [0 if value >= high else 2 if value <= low else 1 for value in smooth]


def plan_cuts(beat_times, energies, pacing):
    """
    Beat times at which a new clip starts. Fixed pacing cuts every bar. Energy
    pacing cuts twice per bar in loud parts and every two bars in quiet parts;
    a short clip always finishes its bar so the next cut lands on a downbeat.
    """
    bar = pacing["bar_beats"]
    count = len(beat_times)
    if pacing["mode"] == "fixed" or energies is None:
        return [beat_times[i] for i in range(0, count, bar)]

    lengths = clip_lengths(bar)
    levels = bar_levels(energies, bar)
    cuts, index = [], 0
    while index < count:
        cuts.append(beat_times[index])
        if index % bar:
            index += bar - index % bar
        else:
            index += lengths[levels[min(index // bar, len(levels) - 1)]]
    return cuts


def summarize(cuts, beat_times, bar_beats):
    """Counts of fast, normal and slow clips, for the console report."""
    fast, _, slow = clip_lengths(bar_beats)
    index_of = {round(float(time), 6): i for i, time in enumerate(beat_times)}
    positions = [index_of[round(float(cut), 6)] for cut in cuts]
    sizes = [b - a for a, b in zip(positions, positions[1:])]
    return (
        sum(size <= fast and size < bar_beats for size in sizes),
        sum(size == bar_beats for size in sizes),
        sum(size >= slow for size in sizes),
    )
