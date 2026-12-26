import unittest
from unittest.mock import patch

import numpy as np

from timeline import beat_detector
from timeline.beat_detector import (
    analyze_music,
    find_music_start,
    first_beat_from,
    leading_silence,
    music_start_target,
)

SR = 22050
BEATS = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0]


def track_with_silence(seconds_of_silence):
    tone = 0.5 * np.sin(2 * np.pi * 220 * np.arange(3 * SR) / SR)
    return np.concatenate([np.zeros(int(seconds_of_silence * SR)), tone]).astype(np.float32), SR


class MusicStartTests(unittest.TestCase):
    def test_leading_silence_is_measured(self):
        self.assertAlmostEqual(leading_silence(*track_with_silence(1.5)), 1.5, delta=0.05)
        self.assertAlmostEqual(leading_silence(*track_with_silence(0)), 0.0, delta=0.05)

    def test_target_and_first_beat(self):
        self.assertEqual(music_start_target("auto", 0.46), 0.46)
        self.assertEqual(music_start_target(12, 0.46), 12.0)
        self.assertEqual(first_beat_from(BEATS, 1.2), 1.5)
        self.assertEqual(first_beat_from(BEATS, 1.0), 1.0)
        self.assertIsNone(first_beat_from(BEATS, 99))

    def analyze(self, start, silence=0.4):
        with patch.object(beat_detector, "load_audio", return_value=track_with_silence(silence)), patch.object(
            beat_detector, "detect_beats", return_value=np.array(BEATS)
        ):
            return analyze_music("music.mp3", start)

    def test_zero_keeps_the_legacy_grid_from_the_track_start(self):
        grid = self.analyze(0)

        self.assertEqual(grid.start, 0.0)
        self.assertEqual(grid.durations, [2.0, 2.0, 2.0])  # beats 1.0, 3.0, 5.0, 7.0

    def test_auto_starts_the_music_on_the_first_beat_after_the_silence(self):
        grid = self.analyze("auto", silence=1.2)

        self.assertEqual(grid.start, 1.5)  # beat 1.0 falls inside the silence
        self.assertEqual(grid.durations, [2.0, 2.0])  # beats 1.5, 3.5, 5.5, 7.5 -> 1.5..5.5

    def test_number_skips_that_many_seconds_then_snaps_to_a_beat(self):
        self.assertEqual(self.analyze(3.2).start, 3.5)

    def test_start_beyond_the_last_beat_falls_back_to_the_track_start(self):
        self.assertEqual(self.analyze(60).start, 0.0)

    def test_find_music_start_matches_analyze_music(self):
        with patch.object(beat_detector, "load_audio", return_value=track_with_silence(1.2)), patch.object(
            beat_detector, "detect_beats", return_value=np.array(BEATS)
        ):
            self.assertEqual(find_music_start("music.mp3", "auto"), 1.5)
            self.assertEqual(find_music_start("music.mp3", 0), 0.0)


if __name__ == "__main__":
    unittest.main()
