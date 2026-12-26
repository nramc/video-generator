import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cli
from utils.media_curator import CurationResult


def keep_all(media_files, **_):
    return CurationResult(files=list(media_files))


@patch("cli.curate_media", side_effect=keep_all)
class CliConfigTests(unittest.TestCase):
    @patch("cli.render_video")
    @patch("cli.generate_timeline_using_beats", return_value=[])
    @patch("cli.load_media_files", return_value=["image.jpg"])
    def test_media_folder_is_the_only_required_automatic_input(
        self, load_media_files, generate_timeline, render_video, curate_media
    ):
        with tempfile.TemporaryDirectory() as temporary_directory:
            media_dir = Path(temporary_directory) / "trip"
            media_dir.mkdir()

            cli.main(["--media", str(media_dir)])

        load_media_files.assert_called_once_with(str(media_dir.resolve()))
        generate_timeline.assert_called_once()
        render_video.assert_called_once()
        self.assertEqual(render_video.call_args.args[1], str(cli.load_config()["music"]))
        self.assertEqual(render_video.call_args.args[3], "trip")
        self.assertEqual(render_video.call_args.kwargs["resolution"], (1280, 720))
        self.assertEqual(render_video.call_args.kwargs["fps"], 24)
        self.assertEqual(render_video.call_args.kwargs["style"].name, "cinematic")

    @patch("cli.render_video")
    @patch("cli.generate_timeline_using_beats", return_value=[])
    @patch("cli.load_media_files", return_value=["image.jpg"])
    def test_cli_flags_override_individual_config_values(
        self, load_media_files, generate_timeline, render_video, curate_media
    ):
        with tempfile.TemporaryDirectory() as temporary_directory:
            media_dir = Path(temporary_directory) / "trip"
            media_dir.mkdir()
            music_path = Path(temporary_directory) / "custom.mp3"
            music_path.touch()

            cli.main(
                [
                    "--media",
                    str(media_dir),
                    "--music",
                    str(music_path),
                    "--title",
                    "Custom title",
                    "--resolution",
                    "640x480",
                    "--fps",
                    "30",
                    "--style",
                    "beat-pop",
                ]
            )

        render_video.assert_called_once()
        self.assertEqual(render_video.call_args.args[1], str(music_path.resolve()))
        self.assertEqual(render_video.call_args.args[3], "Custom title")
        self.assertEqual(render_video.call_args.kwargs["resolution"], (640, 480))
        self.assertEqual(render_video.call_args.kwargs["fps"], 30)
        self.assertEqual(render_video.call_args.kwargs["style"].name, "beat-pop")


if __name__ == "__main__":
    unittest.main()


class CliCurationOptionTests(unittest.TestCase):
    @patch("cli.render_video")
    @patch("cli.generate_timeline_using_beats", return_value=[])
    @patch("cli.curate_media", side_effect=keep_all)
    @patch("cli.load_media_files", return_value=["image.jpg"])
    def test_order_and_no_curate_flags_reach_curation_and_generator(
        self, load_media_files, curate_media, generate_timeline, render_video
    ):
        with tempfile.TemporaryDirectory() as temporary_directory:
            cli.main(["--media", temporary_directory, "--order", "date", "--no-curate"])

        self.assertEqual(curate_media.call_args.kwargs["order"], "date")
        self.assertFalse(curate_media.call_args.kwargs["drop_blurry"])
        self.assertFalse(generate_timeline.call_args.kwargs["shuffle"])
