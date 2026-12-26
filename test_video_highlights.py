import os
import tempfile
import unittest

import numpy as np
from moviepy import VideoClip

from timeline.video_highlights import analyze_video, best_window, rank_normalize


class BestWindowTests(unittest.TestCase):
    def test_picks_window_with_highest_mean_score(self):
        scores = [0.1, 0.1, 0.9, 0.9, 0.9, 0.1, 0.1, 0.1]

        start, score = best_window(scores, step=1, duration=3, video_length=8)

        self.assertEqual(start, 2)
        self.assertAlmostEqual(score, 0.9)

    def test_reuse_avoids_already_used_segments(self):
        scores = [0.1, 0.1, 0.9, 0.9, 0.9, 0.1, 0.5, 0.5, 0.5]

        start, _ = best_window(scores, 1, 3, 9, used_segments=[(2, 5)])

        self.assertEqual(start, 6)

    def test_ties_go_to_the_earliest_start(self):
        start, _ = best_window([0.5] * 10, 1, 3, 10)

        self.assertEqual(start, 0)

    def test_window_never_runs_past_the_video(self):
        start, _ = best_window([0.1, 0.1, 0.1, 0.9], step=1, duration=3, video_length=4)

        self.assertLessEqual(start + 3, 4)

    def test_rank_normalize_is_robust_to_outliers(self):
        ranks = rank_normalize([1, 2, 3, 1_000_000])

        self.assertEqual(list(ranks), [0, 1 / 3, 2 / 3, 1])


class AnalyzeVideoTests(unittest.TestCase):
    def test_busy_section_scores_higher_than_static_ones(self):
        def frame(t):
            if 4 <= t < 7:
                rng = np.random.default_rng(int(t * 10))
                return rng.integers(0, 256, (90, 160, 3), dtype=np.uint8)
            return np.full((90, 160, 3), 120, dtype=np.uint8)

        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "busy.mp4")
            VideoClip(frame, duration=10).write_videofile(
                path, fps=10, logger=None, audio=False, bitrate="3000k"
            )

            analysis = analyze_video(path)

        start, _ = best_window(analysis["scores"], analysis["step"], 3, 10)
        self.assertAlmostEqual(start, 4, delta=1)

    def test_unreadable_video_returns_none(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "broken.mp4")
            open(path, "wb").write(b"not a video")

            self.assertIsNone(analyze_video(path))
