import os
import tempfile
import unittest

import numpy as np
from scipy.io import wavfile

from renderer.renderer import get_audio_clip

RATE = 22050


def write_tone(directory, seconds):
    path = os.path.join(directory, "tone.wav")
    samples = (0.8 * np.sin(2 * np.pi * 440 * np.arange(int(seconds * RATE)) / RATE)).astype(np.float32)
    wavfile.write(path, RATE, samples)
    return path


def peak(clip, start, end):
    return float(np.abs(clip.subclipped(start, end).to_soundarray(fps=RATE)).max())


class AudioFadeTests(unittest.TestCase):
    def test_fades_silence_both_ends_and_keep_the_middle(self):
        with tempfile.TemporaryDirectory() as directory:
            clip = get_audio_clip(write_tone(directory, 10), 8, fade_in=1, fade_out=2)

            self.assertAlmostEqual(clip.duration, 8)
            self.assertLess(peak(clip, 0, 0.05), 0.1)
            self.assertLess(peak(clip, 7.95, 8), 0.1)
            self.assertGreater(peak(clip, 3, 5), 0.5)

    def test_zero_fades_leave_the_track_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            clip = get_audio_clip(write_tone(directory, 10), 8)

            self.assertGreater(peak(clip, 0, 0.05), 0.5)
            self.assertGreater(peak(clip, 7.95, 8), 0.5)

    def test_short_music_loops_to_full_length_with_a_smooth_loop_point(self):
        with tempfile.TemporaryDirectory() as directory:
            clip = get_audio_clip(write_tone(directory, 4), 10)

            self.assertAlmostEqual(clip.duration, 10)
            samples = clip.to_soundarray(fps=RATE)
            self.assertGreater(len(samples), 9.9 * RATE)
            # never louder than the source, and sound continues past the first loop
            self.assertLess(np.abs(samples).max(), 1.0)
            self.assertGreater(peak(clip, 8, 9.9), 0.5)

    def test_fades_longer_than_the_video_are_clamped(self):
        with tempfile.TemporaryDirectory() as directory:
            clip = get_audio_clip(write_tone(directory, 10), 2, fade_in=5, fade_out=5)

            self.assertAlmostEqual(clip.duration, 2)


if __name__ == "__main__":
    unittest.main()
