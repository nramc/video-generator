import os
import tempfile
import unittest

import cv2
import numpy as np
from PIL import Image

from utils.media_curator import curate_media


def textured(seed, size=(240, 320)):
    rng = np.random.default_rng(seed)
    small = rng.integers(0, 256, (12, 16, 3), dtype=np.uint8)
    return cv2.resize(small, (size[1], size[0]), interpolation=cv2.INTER_NEAREST)


def sharp_noise(seed, size=(240, 320)):
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, (*size, 3), dtype=np.uint8)


class MediaCuratorTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def save(self, name, array, taken=None):
        path = os.path.join(self.directory.name, name)
        image = Image.fromarray(array)
        if taken:
            exif = Image.Exif()
            exif[0x8769] = {36867: taken}
            image.save(path, exif=exif)
        else:
            image.save(path)
        return path

    def test_blurry_image_is_dropped_with_reason(self):
        sharp = self.save("a_sharp.png", sharp_noise(1))
        blurry = self.save("b_blurry.png", cv2.GaussianBlur(sharp_noise(2), (0, 0), 8))

        result = curate_media([sharp, blurry])

        self.assertEqual(result.files, [sharp])
        self.assertEqual(result.dropped[0][0], blurry)
        self.assertIn("blurry", result.dropped[0][1])

    def test_album_of_only_blurry_images_is_kept(self):
        blurry = self.save("a.png", cv2.GaussianBlur(sharp_noise(1), (0, 0), 8))

        self.assertEqual(curate_media([blurry]).files, [blurry])

    def test_near_duplicate_keeps_the_sharpest(self):
        original = sharp_noise(3)
        soft = cv2.GaussianBlur(original, (0, 0), 1.2)
        first = self.save("a_soft.png", soft)
        second = self.save("b_original.png", original)
        other = self.save("c_other.png", sharp_noise(4))

        result = curate_media([first, second, other])

        self.assertEqual(result.files, [second, other])
        self.assertIn("near-duplicate", result.dropped[0][1])

    def test_no_curate_options_keep_everything(self):
        original = sharp_noise(3)
        files = [self.save("a.png", original), self.save("b.png", original)]

        result = curate_media(files, drop_blurry=False, drop_duplicates=False)

        self.assertEqual(result.files, files)
        self.assertEqual(result.dropped, [])

    def test_date_order_uses_exif_before_filename(self):
        late = self.save("a_late.jpg", sharp_noise(5), taken="2024:06:02 10:00:00")
        early = self.save("b_early.jpg", sharp_noise(6), taken="2024:06:01 09:00:00")

        self.assertEqual(curate_media([late, early], order="date").files, [early, late])

    def test_scene_order_groups_similar_images(self):
        def tinted(channel, seed):
            image = sharp_noise(seed) // 4
            image[..., channel] += 192
            return image

        times = ["2024:06:01 09:00:0%d" % n for n in range(4)]
        red1 = self.save("a.jpg", tinted(0, 1), taken=times[0])
        blue1 = self.save("b.jpg", tinted(2, 2), taken=times[1])
        red2 = self.save("c.jpg", tinted(0, 3), taken=times[2])
        blue2 = self.save("d.jpg", tinted(2, 4), taken=times[3])

        result = curate_media([red1, blue1, red2, blue2], order="scene")

        self.assertEqual(result.files, [red1, red2, blue1, blue2])

    def test_videos_are_never_dropped(self):
        video = os.path.join(self.directory.name, "clip.mp4")
        open(video, "wb").close()
        image = self.save("a.png", sharp_noise(1))

        self.assertIn(video, curate_media([image, video]).files)
