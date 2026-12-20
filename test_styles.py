import unittest

from moviepy import ColorClip
import numpy as np

from renderer.caption import add_title_overlay
from renderer.styles import STYLE_NAMES, get_style


class RenderStyleTests(unittest.TestCase):
    def test_presets_differ_in_background_motion_and_transition(self):
        styles = [get_style(name) for name in STYLE_NAMES]

        self.assertEqual(
            {style.name for style in styles},
            {"cinematic", "postcard", "retro-film", "beat-pop"},
        )
        self.assertGreaterEqual(len({style.background_mode for style in styles}), 2)
        self.assertGreaterEqual(len({style.zoom_factor for style in styles}), 3)
        self.assertEqual(get_style("beat-pop").transition, "cut")

    def test_unknown_preset_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Choose one of"):
            get_style("unknown")

    def test_caption_panel_renders_for_each_preset(self):
        source = ColorClip(size=(320, 180), color=(35, 40, 48), duration=1)

        for name in STYLE_NAMES:
            captioned = add_title_overlay(
                source,
                "A longer journey title that wraps cleanly",
                "A readable subtitle",
                duration=1,
                style=get_style(name),
            )
            frame = captioned.get_frame(0.5)

            self.assertEqual(frame.shape, (180, 320, 3))
            self.assertFalse(np.array_equal(frame, source.get_frame(0.5)))


if __name__ == "__main__":
    unittest.main()
