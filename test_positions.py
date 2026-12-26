import os
import tempfile
import unittest
from unittest.mock import patch

from moviepy import ColorClip

from timeline.beats_timeline_generator import build_timeline
from timeline.positions import consume, plan_positions


class PlanPositionsTests(unittest.TestCase):
    DURATIONS = [3.0] * 10

    def test_intro_starts_at_the_first_beat_and_outro_ends_at_the_last(self):
        plan, dropped = plan_positions(self.DURATIONS, {"intro": ["a"], "outro": ["z"]}, {})

        self.assertEqual(plan, [(0, ["a"]), (9, ["z"])])
        self.assertEqual(dropped, [])

    def test_middle_is_centred_in_the_music(self):
        plan, _ = plan_positions(self.DURATIONS, {"middle": ["m"]}, {})

        self.assertEqual(plan, [(4, ["m"])])  # slot 4 spans 12-15s, the centre of 0-30s

    def test_a_whole_video_spans_the_beats_it_covers(self):
        durations = [3.0] * 10
        plan, _ = plan_positions(durations, {"outro": ["w"]}, {"w": 7.0})

        self.assertEqual(plan, [(8, ["w"])])  # 7s is closest to 2 beats (6s), ending exactly at the last beat
        self.assertEqual(consume(durations, 8, ["w"], {"w": 7.0}), 10)

    def test_media_that_does_not_fit_is_returned(self):
        plan, dropped = plan_positions([3.0, 3.0], {"intro": ["a", "b", "c"]}, {})

        self.assertEqual(plan, [(0, ["a", "b"])])
        self.assertEqual(dropped, ["c"])

    def test_blocks_never_overlap(self):
        plan, dropped = plan_positions([3.0] * 4, {"intro": ["a", "b"], "middle": ["m"], "outro": ["z", "y"]}, {})

        self.assertEqual(plan, [(0, ["a", "b"]), (2, ["z", "y"])])
        self.assertEqual(dropped, ["m"])


class PinnedTimelineTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def image(self, name):
        from PIL import Image

        path = os.path.join(self.directory.name, name)
        Image.new("RGB", (64, 36), (200, 40, 40)).save(path)
        return path

    def video(self, name, seconds):
        path = os.path.join(self.directory.name, name)
        ColorClip(size=(64, 36), color=(20, 120, 200), duration=seconds).write_videofile(path, fps=5, logger=None)
        return path

    def build(self, files, positions, **kwargs):
        with patch("timeline.beats_timeline_generator.analyze_video", return_value=None):
            return build_timeline(files, [3.0] * 8, shuffle=False, positions=positions, **kwargs)

    def test_images_land_first_middle_and_last(self):
        images = [self.image(f"i{n}.png") for n in range(9)]
        first, middle, last = images[8], images[7], images[6]

        timeline = self.build(images, {first: "intro", middle: "middle", last: "outro"})
        files = [entry["file"] for entry in timeline]

        self.assertEqual(files[0], first)
        self.assertEqual(files[-1], last)
        self.assertTrue(3 <= files.index(middle) <= 4)
        self.assertEqual(files.count(first) + files.count(middle) + files.count(last), 3)

    def test_pinned_media_is_not_picked_for_other_slots(self):
        images = [self.image(f"i{n}.png") for n in range(9)]

        timeline = self.build(images, {images[0]: "outro"})

        self.assertEqual([e["file"] for e in timeline].count(images[0]), 1)

    def test_a_whole_video_can_be_the_outro_and_a_video_the_intro(self):
        whole = self.video("whole.mp4", 7)
        clip = self.video("clip.mp4", 10)
        images = [self.image(f"i{n}.png") for n in range(6)]

        timeline = self.build(
            [whole, clip, *images], {whole: "outro", clip: "intro"}, whole_videos=[whole]
        )

        self.assertEqual(timeline[0]["file"], clip)
        self.assertEqual(timeline[0]["type"], "video")
        self.assertNotIn("whole", timeline[0])
        self.assertEqual(timeline[-1]["file"], whole)
        self.assertTrue(timeline[-1]["whole"])

    def test_outro_stays_last_when_media_runs_out_early(self):
        images = [self.image(f"i{n}.png") for n in range(3)]  # 2 free + the outro, 8 beats

        timeline = self.build(images, {images[2]: "outro"})

        self.assertEqual(timeline[-1]["file"], images[2])
        self.assertEqual(len(timeline), 3)


if __name__ == "__main__":
    unittest.main()
