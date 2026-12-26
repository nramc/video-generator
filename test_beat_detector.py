import unittest
from unittest.mock import patch

import numpy as np

from timeline import beat_detector
from timeline.pacing import beat_energies, downbeat_phase, plan_cuts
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


class PacingTests(unittest.TestCase):
    ENERGY = {"mode": "energy", "downbeats": True, "bar_beats": 4}

    def test_downbeat_is_the_beat_position_with_the_strongest_attack(self):
        strengths = np.array([1, 1, 5, 1] * 4, dtype=float)

        self.assertEqual(downbeat_phase(strengths, 4), 2)

    def test_downbeat_falls_back_to_zero_when_nothing_stands_out(self):
        self.assertEqual(downbeat_phase(np.ones(16), 4), 0)
        self.assertEqual(downbeat_phase(np.array([1.0, 5.0]), 4), 0)  # too short to judge

    def test_fixed_pacing_cuts_every_bar(self):
        beats = np.arange(16) * 0.5

        cuts = plan_cuts(beats, None, {"mode": "fixed", "downbeats": False, "bar_beats": 4})

        self.assertEqual(list(cuts), [0.0, 2.0, 4.0, 6.0])

    def test_energy_pacing_speeds_up_in_loud_parts_and_slows_down_in_quiet_ones(self):
        beats = np.arange(48) * 0.5
        energies = np.array([-30.0] * 16 + [-15.0] * 16 + [-2.0] * 16)  # quiet, normal, loud

        cuts = plan_cuts(beats, energies, self.ENERGY)
        sizes = [round((b - a) / 0.5) for a, b in zip(cuts, cuts[1:])]

        self.assertEqual(sizes[:2], [8, 8])  # quiet: two bars per clip
        self.assertEqual(sizes[-4:], [2, 2, 2, 2])  # loud: half a bar per clip

    def test_cuts_stay_on_bar_lines_after_short_clips(self):
        beats = np.arange(40) * 0.5
        energies = np.array([-2.0] * 12 + [-30.0] * 28)

        cuts = plan_cuts(beats, energies, self.ENERGY)
        indexes = [round(cut / 0.5) for cut in cuts]

        self.assertTrue(all(index % 2 == 0 for index in indexes))
        slow_starts = [a for a, b in zip(indexes, indexes[1:]) if b - a == 8]
        self.assertTrue(all(index % 4 == 0 for index in slow_starts))

    def test_flat_energy_is_paced_like_fixed(self):
        beats = np.arange(32) * 0.5

        cuts = plan_cuts(beats, np.full(32, -10.0), self.ENERGY)

        self.assertEqual(list(cuts), [0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0])

    def test_beat_energies_follow_the_loudness_of_the_track(self):
        quiet = 0.02 * np.sin(2 * np.pi * 220 * np.arange(2 * SR) / SR)
        loud = 0.8 * np.sin(2 * np.pi * 220 * np.arange(2 * SR) / SR)
        y = np.concatenate([quiet, loud]).astype(np.float32)

        energies = beat_energies(y, SR, np.array([0.5, 1.5, 2.5, 3.5]))

        self.assertLess(energies[0], energies[2] - 10)

    def test_analyze_music_snaps_the_start_to_a_downbeat_and_paces_by_energy(self):
        beats = np.arange(40) * 0.5 + 1.0
        # beats are 0.5s apart; make every 4th beat starting at index 1 the strongest attack
        strengths = np.array([5.0 if i % 4 == 1 else 1.0 for i in range(40)])
        energies = np.full(40, -10.0)
        with patch.object(beat_detector, "load_audio", return_value=track_with_silence(0.4)), patch.object(
            beat_detector, "detect_beats", return_value=beats
        ), patch.object(beat_detector, "beat_strengths", return_value=strengths), patch.object(
            beat_detector, "beat_energies", side_effect=lambda y, sr, b: energies[len(energies) - len(b):]
        ):
            grid = analyze_music("music.mp3", "auto", self.ENERGY)

        self.assertEqual(grid.start, 1.5)  # beat index 1, the first downbeat after the 0.4s silence
        self.assertTrue(len(grid.durations) > 0)
        self.assertEqual(grid.durations[0], 2.0)  # flat energy: one bar of 4 beats


if __name__ == "__main__":
    unittest.main()
