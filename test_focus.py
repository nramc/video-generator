import unittest

import numpy as np
from moviepy import ImageClip

from renderer.renderer import focus_in_frame
from renderer.styles import get_style
from utils.effects_utils import ken_burns_effect
from utils.focus_detector import detect_focus_point


def blob_image(cx, cy, size=(320, 480)):
    h, w = size
    image = np.full((h, w, 3), 90, dtype=np.uint8)
    ys, xs = np.ogrid[:h, :w]
    image[(xs - cx) ** 2 + (ys - cy) ** 2 < 25 ** 2] = 250
    return image


class FocusDetectorTests(unittest.TestCase):
    def test_salient_object_attracts_focus(self):
        x, y = detect_focus_point(blob_image(cx=380, cy=70))

        self.assertGreater(x, 0.6)
        self.assertLess(y, 0.4)

    def test_flat_image_stays_centered(self):
        flat = np.full((200, 300, 3), 128, dtype=np.uint8)

        self.assertEqual(detect_focus_point(flat), (0.5, 0.5))

    def test_detection_is_deterministic(self):
        image = blob_image(cx=100, cy=250)

        self.assertEqual(detect_focus_point(image), detect_focus_point(image))


class FocusKenBurnsTests(unittest.TestCase):
    def test_motion_ends_zoomed_on_focus(self):
        frame = np.zeros((100, 200, 3), dtype=np.uint8)
        frame[:, 150:] = 255
        clip = ImageClip(frame, duration=2)

        motion = ken_burns_effect(clip, zoom_factor=2, focus=(0.9, 0.5))

        self.assertEqual(motion.get_frame(0).shape, (100, 200, 3))
        start_mean = motion.get_frame(0).mean()
        end_mean = motion.get_frame(2).mean()
        self.assertGreater(end_mean, start_mean * 1.5)

    def test_focus_at_edge_never_leaves_frame(self):
        clip = ImageClip(np.full((100, 200, 3), 7, dtype=np.uint8), duration=1)

        motion = ken_burns_effect(clip, zoom_factor=1.5, focus=(1.0, 1.0))

        self.assertTrue((motion.get_frame(1) == 7).all())

    def test_focus_is_mapped_into_letterboxed_frame(self):
        style = get_style("cinematic")
        x, y = focus_in_frame((0.5, 0.5), (1000, 1000), (1280, 720), style)

        self.assertAlmostEqual(x, 0.5)
        self.assertAlmostEqual(y, 0.5)

        left_x, _ = focus_in_frame((0.0, 0.5), (1000, 1000), (1280, 720), style)
        self.assertGreater(left_x, 0.2)
