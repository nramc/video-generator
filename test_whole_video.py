import os
import random
import tempfile
import unittest
from unittest.mock import patch

from moviepy import ColorClip

from timeline.beats_timeline_generator import (
    generate_timeline_using_beats,
    beats_covering,
    build_timeline,
    whole_video_targets,
)


class BeatMathTests(unittest.TestCase):
    def test_beats_covering_picks_the_closest_beat_boundary(self):
        self.assertEqual(beats_covering([3, 3, 3, 3], 0, 5.5), (2, 6))
        self.assertEqual(beats_covering([3, 3, 3, 3], 0, 4.4), (1, 3))
        self.assertEqual(beats_covering([3, 3], 0, 10), (2, 6))

    def test_targets_are_spread_and_can_start_at_zero(self):
        self.assertEqual(whole_video_targets(2, 30), [10, 20])
        self.assertEqual(whole_video_targets(2, 30, first=True), [0, 20])


class WholeVideoTimelineTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def make_video(self, name, duration):
        path = os.path.join(self.directory.name, name)
        ColorClip(size=(64, 36), color=(20, 120, 200), duration=duration).write_videofile(
            path, fps=5, logger=None
        )
        return path

    def make_image(self, name):
        from PIL import Image

        path = os.path.join(self.directory.name, name)
        Image.new("RGB", (64, 36), (200, 40, 40)).save(path)
        return path

    def build(self, whole_first=False):
        whole = self.make_video("whole.mp4", 7)
        other = self.make_video("other.mp4", 10)
        images = [self.make_image(f"img{n}.png") for n in range(6)]
        durations = [3.0] * 8
        with patch("timeline.beats_timeline_generator.analyze_video", return_value=None):
            timeline = build_timeline(
                [whole, other, *images],
                durations,
                shuffle=False,
                whole_videos=[whole],
                whole_first=whole_first,
            )
        return whole, timeline

    def test_whole_video_appears_once_uncut_and_is_not_picked_randomly(self):
        whole, timeline = self.build()

        entries = [e for e in timeline if e["file"] == whole]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["start"], 0)
        self.assertAlmostEqual(entries[0]["end"], 7, delta=0.5)
        self.assertTrue(entries[0]["whole"])

    def test_following_clips_resync_to_the_beat_grid(self):
        _, timeline = self.build()

        index = next(i for i, e in enumerate(timeline) if e.get("whole"))
        total = sum(
            e["duration"] if e["type"] == "image" else e["end"] - e["start"]
            for e in timeline[: index + 2]
        )
        self.assertEqual(round(total) % 3, 0)

    def test_whole_first_puts_it_at_the_start(self):
        whole, timeline = self.build(whole_first=True)

        self.assertEqual(timeline[0]["file"], whole)


class SeededTimelineTests(WholeVideoTimelineTests):
    def build_seeded(self, seed, files):
        with patch("timeline.beats_timeline_generator.analyze_video", return_value=None):
            return build_timeline(files, [3.0] * 12, rng=random.Random(seed))

    def test_same_seed_gives_the_same_timeline_and_other_seeds_differ(self):
        files = [self.make_video("a.mp4", 20), self.make_video("b.mp4", 20)]
        files += [self.make_image(f"img{n}.png") for n in range(12)]

        first = self.build_seeded(1, files)

        self.assertEqual(first, self.build_seeded(1, files))
        self.assertTrue(any(first != self.build_seeded(seed, files) for seed in range(2, 8)))


class KeepAudioMarkingTests(unittest.TestCase):
    def test_only_listed_videos_are_marked(self):
        timeline = [
            {"type": "video", "file": "a.mp4"},
            {"type": "video", "file": "b.mp4"},
            {"type": "image", "file": "c.jpg"},
        ]
        with patch("timeline.beats_timeline_generator.generate_duration_using_beats", return_value=[3]), patch(
            "timeline.beats_timeline_generator.build_timeline", return_value=timeline
        ), patch("timeline.beats_timeline_generator.get_intro_media", return_value=(None, [])), patch(
            "timeline.beats_timeline_generator.save_timeline"
        ):
            result = generate_timeline_using_beats(
                ["a.mp4"], "music.mp3", keep_audio_videos=["a.mp4"]
            )

        self.assertTrue(result[0]["keep_audio"])
        self.assertNotIn("keep_audio", result[1])
        self.assertNotIn("keep_audio", result[2])
