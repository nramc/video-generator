import tempfile
import unittest
from pathlib import Path
from unittest import addModuleCleanup
from unittest.mock import patch

import cli
from timeline.beat_detector import MusicGrid
from utils.media_curator import CurationResult


def setUpModule():
    # beat analysis needs real audio; every test here uses placeholder music files
    for target, value in (
        ("cli.analyze_music", MusicGrid([3.0], 0.0)),
        ("cli.find_music_start", 0.0),
    ):
        patcher = patch(target, return_value=value)
        patcher.start()
        addModuleCleanup(patcher.stop)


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


class CliFolderProjectTests(unittest.TestCase):
    def run_folder(self, setup, *extra, use_folder_arg=True):
        with patch("cli.render_video") as render_video, patch(
            "cli.generate_timeline_using_beats", return_value=[]
        ) as generate_timeline, patch("cli.curate_media", side_effect=keep_all), tempfile.TemporaryDirectory() as directory:
            folder = Path(directory).resolve() / "Summer Trip"
            folder.mkdir()
            (folder / "a.mp4").write_bytes(b"")
            (folder / "b.jpg").write_bytes(b"")
            setup(folder)
            args = [str(folder)] if use_folder_arg else ["--media", str(folder)]
            cli.main([*args, *extra])
            return folder, render_video, generate_timeline

    def test_folder_argument_needs_no_flags_and_titles_from_folder_name(self):
        folder, render_video, _ = self.run_folder(lambda f: None)

        self.assertEqual(render_video.call_args.args[3], "Summer Trip")

    def test_vgen_yml_overrides_settings_and_rules(self):
        def setup(folder):
            (folder / ".vgen.yml").write_text(
                "title: Our Summer\nfps: 30\nstyle: postcard\nwhole: a.mp4\n"
            )

        folder, render_video, generate_timeline = self.run_folder(setup)

        self.assertEqual(render_video.call_args.args[3], "Our Summer")
        self.assertEqual(render_video.call_args.kwargs["fps"], 30)
        self.assertEqual(render_video.call_args.kwargs["style"].name, "postcard")
        self.assertEqual(generate_timeline.call_args.kwargs["whole_videos"], [str(folder / "a.mp4")])

    def test_cli_flag_beats_vgen_yml(self):
        def setup(folder):
            (folder / ".vgen.yml").write_text("title: From file\n")

        _, render_video, _ = self.run_folder(setup, "--title", "From flag")

        self.assertEqual(render_video.call_args.args[3], "From flag")

    def test_audio_file_in_folder_is_used_as_music(self):
        def setup(folder):
            (folder / "song.mp3").write_bytes(b"")

        folder, render_video, _ = self.run_folder(setup)

        self.assertEqual(render_video.call_args.args[1], str(folder / "song.mp3"))

    def test_music_in_vgen_yml_wins_over_folder_audio(self):
        def setup(folder):
            (folder / "song.mp3").write_bytes(b"")
            (folder / "other.mp3").write_bytes(b"")
            (folder / ".vgen.yml").write_text("music: other.mp3\n")

        folder, render_video, _ = self.run_folder(setup)

        self.assertEqual(render_video.call_args.args[1], str(folder / "other.mp3"))

    def test_media_flag_still_works_and_conflicting_inputs_are_rejected(self):
        self.run_folder(lambda f: None, use_folder_arg=False)

        with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
            with self.assertRaises(SystemExit):
                cli.main([one, "--media", two])

    def test_invalid_vgen_yml_is_reported(self):
        def setup(folder):
            (folder / ".vgen.yml").write_text("fpss: 30\n")

        with self.assertRaises(SystemExit):
            self.run_folder(setup)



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


class CliPreviewTests(unittest.TestCase):
    def run_cli(self, *extra):
        with patch("cli.render_video") as render_video, patch(
            "cli.generate_timeline_using_beats", return_value=[]
        ), patch("cli.curate_media", side_effect=keep_all), patch(
            "cli.load_media_files", return_value=["image.jpg"]
        ), tempfile.TemporaryDirectory() as directory:
            cli.main(["--media", directory, *extra])
        return render_video

    def test_preview_uses_small_fast_settings(self):
        render_video = self.run_cli("--preview")

        self.assertEqual(render_video.call_args.kwargs["resolution"], (640, 360))
        self.assertEqual(render_video.call_args.kwargs["fps"], 12)
        self.assertTrue(render_video.call_args.kwargs["preview"])
        self.assertIn("preview_", Path(render_video.call_args.args[2]).name)

    def test_explicit_flags_win_over_preview_defaults(self):
        render_video = self.run_cli("--preview", "--resolution", "800x450", "--fps", "20")

        self.assertEqual(render_video.call_args.kwargs["resolution"], (800, 450))
        self.assertEqual(render_video.call_args.kwargs["fps"], 20)

    def test_preview_keeps_aspect_ratio_with_even_sides(self):
        self.assertEqual(cli.preview_resolution((1920, 1080)), (640, 360))
        self.assertEqual(cli.preview_resolution((1080, 1920)), (640, 1138))
        self.assertEqual(cli.preview_resolution((320, 240)), (320, 240))

    def test_normal_render_is_not_a_preview(self):
        self.assertFalse(self.run_cli().call_args.kwargs["preview"])


class CliHighlightOptionTests(unittest.TestCase):
    def run_cli(self, *extra):
        with patch("cli.render_video"), patch(
            "cli.generate_timeline_using_beats", return_value=[]
        ) as generate_timeline, patch("cli.curate_media", side_effect=keep_all), patch(
            "cli.load_media_files", return_value=["image.jpg"]
        ), tempfile.TemporaryDirectory() as directory:
            cli.main(["--media", directory, *extra])
        return generate_timeline

    def test_highlights_are_on_by_default_and_can_be_disabled(self):
        self.assertTrue(self.run_cli().call_args.kwargs["highlights"])
        self.assertFalse(self.run_cli("--no-highlights").call_args.kwargs["highlights"])


class CliWholeVideoTests(unittest.TestCase):
    def run_cli(self, files, *extra):
        with patch("cli.render_video"), patch(
            "cli.generate_timeline_using_beats", return_value=[]
        ) as generate_timeline, patch("cli.curate_media", side_effect=keep_all), patch(
            "cli.load_media_files", return_value=files
        ), tempfile.TemporaryDirectory() as directory:
            media = Path(directory).resolve()
            files[:] = [str(media / name) for name in files]
            cli.main(["--media", str(media), *extra])
            return generate_timeline.call_args.kwargs["whole_videos"], media

    def test_whole_flag_selects_matching_videos_only(self):
        whole, media = self.run_cli(["clip1.mp4", "img.jpg"], "--whole", "clip1.mp4", "--whole", "img.jpg")

        self.assertEqual(whole, [str(media / "clip1.mp4")])

    def test_keep_audio_flag_and_rule_select_videos_independently_of_whole(self):
        with patch("cli.render_video"), patch(
            "cli.generate_timeline_using_beats", return_value=[]
        ) as generate_timeline, patch("cli.curate_media", side_effect=keep_all), tempfile.TemporaryDirectory() as directory:
            media = Path(directory).resolve()
            (media / ".vgen.yml").write_text("rules:\n  - match: b.mp4\n    keep_audio: true\n")
            files = [str(media / name) for name in ("a.mp4", "b.mp4", "c.jpg")]
            with patch("cli.load_media_files", return_value=files):
                cli.main([str(media), "--keep-audio", "a.mp4", "--whole", "a.mp4"])

        kwargs = generate_timeline.call_args.kwargs
        self.assertCountEqual(kwargs["keep_audio_videos"], [str(media / "a.mp4"), str(media / "b.mp4")])
        self.assertEqual(kwargs["whole_videos"], [str(media / "a.mp4")])


class CliPositionTests(unittest.TestCase):
    def test_flags_and_config_pin_media_to_positions(self):
        with patch("cli.render_video"), patch(
            "cli.generate_timeline_using_beats", return_value=[]
        ) as generate_timeline, patch("cli.curate_media", side_effect=keep_all), tempfile.TemporaryDirectory() as directory:
            media = Path(directory).resolve()
            (media / ".vgen.yml").write_text("outro: end.jpg\n")
            files = [str(media / name) for name in ("cover.jpg", "end.jpg", "mid.jpg", "x.jpg")]
            with patch("cli.load_media_files", return_value=files):
                cli.main([str(media), "--intro", "cover.jpg", "--middle", "mid.jpg"])

        self.assertEqual(
            generate_timeline.call_args.kwargs["positions"],
            {str(media / "end.jpg"): "outro", str(media / "cover.jpg"): "intro", str(media / "mid.jpg"): "middle"},
        )


class CliSeedTests(unittest.TestCase):
    def seed_for(self, *extra, config=""):
        with patch("cli.render_video"), patch(
            "cli.generate_timeline_using_beats", return_value=[]
        ) as generate_timeline, patch("cli.curate_media", side_effect=keep_all), tempfile.TemporaryDirectory() as directory:
            media = Path(directory).resolve()
            (media / ".vgen.yml").write_text(config)
            with patch("cli.load_media_files", return_value=[str(media / "a.jpg")]):
                cli.main([str(media), *extra])
        return generate_timeline.call_args.kwargs["seed"]

    def test_flag_overrides_config_and_a_seed_is_always_chosen(self):
        self.assertEqual(self.seed_for("--seed", "7", config="seed: 3\n"), 7)
        self.assertEqual(self.seed_for(config="seed: 3\n"), 3)
        self.assertIsInstance(self.seed_for(), int)

    def test_invalid_seed_is_rejected(self):
        with self.assertRaises(SystemExit):
            self.seed_for("--seed", "-1")


class CliAudioTests(unittest.TestCase):
    def fades(self, *extra):
        with patch("cli.render_video") as render_video, patch(
            "cli.generate_timeline_using_beats", return_value=[]
        ), patch("cli.curate_media", side_effect=keep_all), patch(
            "cli.load_media_files", return_value=["a.jpg"]
        ), tempfile.TemporaryDirectory() as directory:
            cli.main([directory, *extra])
            return render_video.call_args.kwargs["audio_fades"]

    def test_fade_defaults_and_flag_overrides(self):
        self.assertEqual(self.fades(), {"fade_in": 0.5, "fade_out": 2.0, "duck": 0.2, "loudness": None})
        self.assertEqual(self.fades("--fade-out", "0"), {"fade_in": 0.5, "fade_out": 0.0, "duck": 0.2, "loudness": None})
        with self.assertRaises(SystemExit):
            self.fades("--fade-in", "-1")

    def test_music_start_setting_and_flag_reach_the_renderer(self):
        with patch("cli.render_video") as render_video, patch(
            "cli.generate_timeline_using_beats", return_value=[]
        ) as generate_timeline, patch("cli.curate_media", side_effect=keep_all), patch(
            "cli.load_media_files", return_value=["a.jpg"]
        ), patch("cli.analyze_music", return_value=MusicGrid([4.0, 4.0], 1.5)) as analyze, tempfile.TemporaryDirectory() as directory:
            cli.main([directory])
            self.assertEqual(analyze.call_args.args[1], "auto")
            self.assertEqual(render_video.call_args.kwargs["music_start"], 1.5)
            self.assertEqual(generate_timeline.call_args.kwargs["durations"], [4.0, 4.0])
            self.assertNotIn("start", render_video.call_args.kwargs["audio_fades"])

            cli.main([directory, "--music-start", "0"])
            self.assertEqual(analyze.call_args.args[1], 0.0)

            cli.main([directory, "--music-start", "12.5"])
            self.assertEqual(analyze.call_args.args[1], 12.5)

            with self.assertRaises(SystemExit):
                cli.main([directory, "--music-start", "soon"])


if __name__ == "__main__":
    unittest.main()
