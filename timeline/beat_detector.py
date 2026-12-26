from typing import NamedTuple

import librosa
import numpy as np

from timeline.pacing import beat_energies, beat_strengths, downbeat_phase, plan_cuts, resolve_pacing, summarize


SILENCE_DB = -40  # below this level, relative to the loudest moment, the track counts as silent


class MusicGrid(NamedTuple):
    durations: list
    start: float  # where in the track the video's music begins, in seconds


def load_audio(audio_file):
    return librosa.load(audio_file)


def detect_beats(audio_file, audio=None):
    print("🔍 Detecting beats...")

    y, sr = audio or load_audio(audio_file)

    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)

    tempo_value = float(tempo) if not isinstance(tempo, np.ndarray) else float(tempo[0])

    beat_times = librosa.frames_to_time(beat_frames, sr=sr)

    print(f"✅ Tempo: {tempo_value:.2f} BPM")
    print(f"✅ Found {len(beat_times)} beats")

    return beat_times


def leading_silence(y, sr, threshold_db=SILENCE_DB, hop_length=512):
    """Seconds of silence at the start of the track."""
    rms = librosa.feature.rms(y=y, hop_length=hop_length)[0]
    if not rms.size or rms.max() <= 0:
        return 0.0
    loud = librosa.amplitude_to_db(rms, ref=rms.max()) > threshold_db
    return float(librosa.frames_to_time(int(np.argmax(loud)), sr=sr, hop_length=hop_length))


def music_start_target(start, silence):
    """The earliest second the music may start at: 'auto' skips the leading silence."""
    return silence if start == "auto" else float(start)


def first_beat_from(beat_times, earliest):
    """The first beat at or after `earliest`; None when no beat is left."""
    for beat in beat_times:
        if beat >= earliest - 1e-6:
            return float(beat)
    return None


def group_beats(beat_times, step=4):
    return [beat_times[i] for i in range(0, len(beat_times), step)]


def beats_to_durations(beat_times):
    return [
        float(beat_times[i+1] - beat_times[i])
        for i in range(len(beat_times) - 1)
    ]


def choose_start(audio, beats, start, pacing):
    """(earliest allowed second, first beat or downbeat at or after it)."""
    earliest = music_start_target(start, leading_silence(*audio))
    candidates = beats
    if pacing["downbeats"]:
        phase = downbeat_phase(beat_strengths(*audio, beats), pacing["bar_beats"])
        candidates = beats[phase::pacing["bar_beats"]]
    return earliest, first_beat_from(candidates, earliest)


def analyze_music(music_path, start=0, pacing=None):
    """
    Clip durations from the beat grid plus the second at which the music should begin.

    start=0 keeps the track as is. A number of seconds, or "auto" (skip the
    leading silence), starts the music on the first beat after that point, or on
    the first downbeat when pacing asks for it, so the first clip begins on a bar
    and every cut lands on a beat.

    pacing={"mode", "downbeats", "bar_beats"}: "energy" mode makes clips shorter
    in loud parts and longer in quiet ones; None keeps fixed 4-beat clips.
    """
    pacing = resolve_pacing(pacing)
    audio = load_audio(music_path)
    beats = detect_beats(music_path, audio=audio)

    music_start = 0.0
    if start != 0:
        earliest, first = choose_start(audio, beats, start, pacing)
        if first is None:
            print("⚠️ No beat found after the music start point; starting at the beginning")
        else:
            music_start = first
            beats = beats[beats >= first - 1e-6]
            what = "downbeat" if pacing["downbeats"] else "beat"
            print(f"✅ Music starts at {music_start:.2f}s (first {what} after {earliest:.2f}s)")

    energies = beat_energies(*audio, beats) if pacing["mode"] == "energy" and len(beats) else None
    cuts = plan_cuts(beats, energies, pacing)
    if energies is None:
        print(f"✅ Pacing: a clip every {pacing['bar_beats']} beats ({len(cuts)} cuts)")
    else:
        fast, normal, slow = summarize(cuts, beats, pacing["bar_beats"])
        print(f"✅ Pacing follows the music's energy: {fast} fast, {normal} normal, {slow} slow clips")

    return MusicGrid(beats_to_durations(cuts), music_start)


def find_music_start(music_path, start, pacing=None):
    """Only the start offset, for runs that bring their own timeline."""
    if start == 0:
        return 0.0
    pacing = resolve_pacing(pacing)
    audio = load_audio(music_path)
    _, first = choose_start(audio, detect_beats(music_path, audio=audio), start, pacing)
    return first if first is not None else 0.0


def generate_duration_using_beats(music_path):
    return analyze_music(music_path).durations
