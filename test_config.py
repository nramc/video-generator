import json
import tempfile
import unittest
from pathlib import Path

from utils.config import DEFAULT_VALUES, load_config


class LoadConfigTests(unittest.TestCase):
    def test_project_config_overrides_default_and_resolves_paths_per_file(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            default_path = root / "video-generator.json"
            project_path = root / "projects" / "trip.json"
            project_path.parent.mkdir()

            default_path.write_text(
                json.dumps(
                    {
                        "music": "assets/default.mp3",
                        "output_dir": "renders",
                        "title": "Default title",
                        "resolution": [1280, 720],
                    }
                ),
                encoding="utf-8",
            )
            project_path.write_text(
                json.dumps(
                    {
                        "music": "../audio/trip.mp3",
                        "title": "Trip",
                    }
                ),
                encoding="utf-8",
            )

            config = load_config(project_path, default_config_path=default_path)

            self.assertEqual(config["music"], str((root / "audio/trip.mp3").resolve()))
            self.assertEqual(config["output_dir"], str((root / "renders").resolve()))
            self.assertEqual(config["title"], "Trip")
            self.assertEqual(config["resolution"], (1280, 720))
            self.assertEqual(config["timeline_mode"], "beat")
            self.assertEqual(config["style"], "cinematic")

    def test_unknown_options_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            config_path = Path(temporary_directory) / "video-generator.json"
            config_path.write_text('{"unknown": true}', encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "Unknown config option"):
                load_config(default_config_path=config_path)

    def test_invalid_resolution_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            config_path = Path(temporary_directory) / "video-generator.json"
            config_path.write_text('{"resolution": [1280, 0]}', encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "resolution"):
                load_config(default_config_path=config_path)

    def test_project_yaml_is_layered_last_and_merges_whole_into_rules(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            default_path = root / "video-generator.json"
            default_path.write_text('{"title": "Default"}', encoding="utf-8")
            folder = root / "trip"
            folder.mkdir()
            (folder / ".vgen.yml").write_text(
                "title: Trip\nwhole: [a.mp4]\nrules:\n  - match: b.mp4\n    whole: true\n",
                encoding="utf-8",
            )

            config = load_config(default_config_path=default_path, project_dir=folder)

            self.assertEqual(config["title"], "Trip")
            self.assertEqual(
                [rule["match"] for rule in config["rules"]], [["b.mp4"], ["a.mp4"]]
            )

    def test_empty_project_yaml_is_allowed_and_bad_rules_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            default_path = root / "video-generator.json"
            default_path.write_text("{}", encoding="utf-8")
            (root / ".vgen.yml").write_text("", encoding="utf-8")
            self.assertEqual(load_config(default_config_path=default_path, project_dir=root)["rules"], [])

            (root / ".vgen.yml").write_text("rules:\n  - match: a.mp4\n    loop: true\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unknown option 'loop'"):
                load_config(default_config_path=default_path, project_dir=root)

    def test_example_project_file_is_valid_and_sets_every_option(self):
        example = Path(__file__).parent / "examples" / ".vgen.yml"
        with tempfile.TemporaryDirectory() as temporary_directory:
            folder = Path(temporary_directory)
            (folder / ".vgen.yml").write_text(example.read_text(encoding="utf-8"), encoding="utf-8")

            config = load_config(project_dir=folder)

        documented = set(DEFAULT_VALUES) | {"whole", "intro", "middle", "outro"}
        text = example.read_text(encoding="utf-8")
        for key in documented:
            self.assertIn(f"{key}:", text, f"{key} missing from the example")
        self.assertEqual(config["style"], "cinematic")
        self.assertEqual(len(config["rules"]), 6)

    def test_audio_fades_merge_per_key_and_are_validated(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            default_path = root / "video-generator.json"
            default_path.write_text("{}", encoding="utf-8")
            (root / ".vgen.yml").write_text("audio:\n  fade_out: 4\n", encoding="utf-8")

            audio = load_config(default_config_path=default_path, project_dir=root)["audio"]
            self.assertEqual(audio, {"fade_in": 0.5, "fade_out": 4, "duck": 0.2, "start": "auto", "loudness": None})

            (root / ".vgen.yml").write_text("audio:\n  fade_out: -1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "audio.fade_out"):
                load_config(default_config_path=default_path, project_dir=root)

            (root / ".vgen.yml").write_text("audio:\n  duck: 1.5\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "audio.duck"):
                load_config(default_config_path=default_path, project_dir=root)

            (root / ".vgen.yml").write_text("audio:\n  start: 12.5\n", encoding="utf-8")
            self.assertEqual(
                load_config(default_config_path=default_path, project_dir=root)["audio"]["start"], 12.5
            )
            (root / ".vgen.yml").write_text("audio:\n  start: soon\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "audio.start"):
                load_config(default_config_path=default_path, project_dir=root)

            (root / ".vgen.yml").write_text("audio:\n  loudness: -16\n", encoding="utf-8")
            self.assertEqual(
                load_config(default_config_path=default_path, project_dir=root)["audio"]["loudness"], -16
            )
            (root / ".vgen.yml").write_text("audio:\n  loudness: 3\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "audio.loudness"):
                load_config(default_config_path=default_path, project_dir=root)

            (root / ".vgen.yml").write_text("audio:\n  volume: 2\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unknown 'audio' option"):
                load_config(default_config_path=default_path, project_dir=root)

    def test_position_shortcuts_become_rules(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            default_path = root / "video-generator.json"
            default_path.write_text("{}", encoding="utf-8")
            (root / ".vgen.yml").write_text(
                "intro: cover.jpg\noutro: [end.jpg, bye.mp4]\nrules:\n  - match: mid*\n    position: middle\n",
                encoding="utf-8",
            )
            rules = load_config(default_config_path=default_path, project_dir=root)["rules"]
            self.assertEqual(
                [(r["match"], r["options"]["position"]) for r in rules],
                [(["mid*"], "middle"), (["cover.jpg"], "intro"), (["end.jpg"], "outro"), (["bye.mp4"], "outro")],
            )

            (root / ".vgen.yml").write_text("rules:\n  - match: a.jpg\n    position: last\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "position"):
                load_config(default_config_path=default_path, project_dir=root)

    def test_seed_must_be_a_non_negative_integer_or_null(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            default_path = root / "video-generator.json"
            default_path.write_text("{}", encoding="utf-8")
            (root / ".vgen.yml").write_text("seed: 42\n", encoding="utf-8")
            self.assertEqual(load_config(default_config_path=default_path, project_dir=root)["seed"], 42)

            for bad in ("-1", "1.5", "abc", "true"):
                (root / ".vgen.yml").write_text(f"seed: {bad}\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "'seed'"):
                    load_config(default_config_path=default_path, project_dir=root)

    def test_pacing_merges_per_key_and_is_validated(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            default_path = root / "video-generator.json"
            default_path.write_text("{}", encoding="utf-8")
            (root / ".vgen.yml").write_text("pacing:\n  mode: fixed\n", encoding="utf-8")
            self.assertEqual(
                load_config(default_config_path=default_path, project_dir=root)["pacing"],
                {"mode": "fixed", "downbeats": True, "bar_beats": 4},
            )

            for bad, message in (
                ("mode: fast", "pacing.mode"),
                ("downbeats: 1", "pacing.downbeats"),
                ("bar_beats: 12", "pacing.bar_beats"),
                ("speed: 2", "Unknown 'pacing' option"),
            ):
                (root / ".vgen.yml").write_text(f"pacing:\n  {bad}\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, message):
                    load_config(default_config_path=default_path, project_dir=root)


if __name__ == "__main__":
    unittest.main()
