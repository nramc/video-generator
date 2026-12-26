import os
import tempfile
import unittest

import numpy as np
from scipy.io import wavfile

from moviepy import AudioFileClip, CompositeAudioClip

from renderer.audio_mix import duck_gain, merge_intervals
from renderer.renderer import get_audio_clip, place_clip_audio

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


class MusicStartTests(unittest.TestCase):
    def test_music_begins_at_the_start_offset(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "late.wav")
            tone = 0.8 * np.sin(2 * np.pi * 440 * np.arange(6 * RATE) / RATE)
            wavfile.write(path, RATE, np.concatenate([np.zeros(2 * RATE), tone]).astype(np.float32))

            from_start = get_audio_clip(path, 4)
            from_offset = get_audio_clip(path, 4, music_start=2.0)

            self.assertLess(peak(from_start, 0, 1.5), 0.01)
            self.assertGreater(peak(from_offset, 0, 0.5), 0.5)
            self.assertAlmostEqual(from_offset.duration, 4)

    def test_offset_past_the_end_of_the_track_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            clip = get_audio_clip(write_tone(directory, 3), 3, music_start=10)

            self.assertAlmostEqual(clip.duration, 3)


class DuckingTests(unittest.TestCase):
    def test_gain_is_low_inside_the_clip_full_outside_and_ramps_smoothly(self):
        gain = duck_gain([0, 4.75, 5.5, 8, 11.25, 20], [(5, 11)], level=0.2, ramp=0.5)

        self.assertEqual(gain[0], 1)
        self.assertEqual(gain[-1], 1)
        self.assertAlmostEqual(gain[2], 0.2)
        self.assertAlmostEqual(gain[3], 0.2)
        self.assertTrue(0.2 < gain[1] < 1)  # already lowering before the clip starts
        self.assertTrue(0.2 < gain[4] < 1)  # still recovering after it ends

    def test_close_intervals_are_merged_so_music_does_not_pump(self):
        self.assertEqual(merge_intervals([(10, 12), (5, 8), (8.4, 9)], gap=0.5), [[5, 9], [10, 12]])
        gain = duck_gain([9.5], [(5, 9), (10, 12)], level=0.2, ramp=0.5)
        self.assertAlmostEqual(gain[0], 0.2)

    def test_music_is_ducked_while_clip_sound_plays(self):
        with tempfile.TemporaryDirectory() as directory:
            music = get_audio_clip(
                write_tone(directory, 20), 20, duck_intervals=[(8, 12)], duck_level=0.2
            )

            outside = peak(music, 2, 4)
            inside = peak(music, 9, 11)
            self.assertAlmostEqual(inside / outside, 0.2, places=1)

    def test_clip_sound_is_placed_at_its_clip_and_mixed_with_ducked_music(self):
        class Clip:
            def __init__(self, duration):
                self.duration = duration

        with tempfile.TemporaryDirectory() as directory:
            tone = AudioFileClip(write_tone(directory, 3))
            sounds = place_clip_audio([(1, tone)], [Clip(4), Clip(3), Clip(5)])
            self.assertEqual((sounds[0].start, sounds[0].end), (4, 7))

            music = get_audio_clip(write_tone(directory, 12), 12, duck_intervals=[(4, 7)])
            mix = CompositeAudioClip([music, *sounds]).with_duration(12)

            self.assertAlmostEqual(mix.duration, 12)
            self.assertGreater(peak(mix, 5, 6), 0.5)  # clip sound audible
            self.assertGreater(peak(mix, 0, 2), 0.5)  # music untouched elsewhere


if __name__ == "__main__":
    unittest.main()
