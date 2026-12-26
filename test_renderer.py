import os
import tempfile
import unittest

from moviepy import ColorClip

from renderer.renderer import safe_subclip


class PreviewDecodingTests(unittest.TestCase):
    def test_reduced_size_video_keeps_orientation_and_aspect_ratio(self):
        with tempfile.TemporaryDirectory() as directory:
            for size in [(320, 160), (160, 320)]:
                path = os.path.join(directory, f"{size[0]}x{size[1]}.mp4")
                ColorClip(size=size, color=(10, 90, 200), duration=1).write_videofile(
                    path, fps=5, logger=None
                )

                clip = safe_subclip(path, 0, 1, max_size=80)

                self.assertEqual(clip.size, (80, 40) if size[0] > size[1] else (40, 80))
                self.assertEqual(clip.get_frame(0).shape[:2], (clip.size[1], clip.size[0]))
                clip.close()
