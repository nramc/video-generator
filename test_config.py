import json
import tempfile
import unittest
from pathlib import Path

from utils.config import load_config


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


if __name__ == "__main__":
    unittest.main()
