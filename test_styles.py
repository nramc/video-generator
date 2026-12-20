import unittest

from renderer.styles import STYLE_NAMES, get_style


class RenderStyleTests(unittest.TestCase):
    def test_all_presets_have_distinct_transition_and_background_modes(self):
        styles = [get_style(name) for name in STYLE_NAMES]

        self.assertEqual(
            {style.name for style in styles},
            {"cinematic", "postcard", "retro-film", "beat-pop"},
        )
        self.assertGreaterEqual(len({style.background_mode for style in styles}), 2)
        self.assertGreaterEqual(len({style.transition for style in styles}), 2)

    def test_unknown_preset_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Choose one of"):
            get_style("unknown")


if __name__ == "__main__":
    unittest.main()
