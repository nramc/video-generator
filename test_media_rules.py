import json
import os
import tempfile
import unittest

from utils.media_rules import (
    load_rules,
    pattern_matches,
    resolve_media_options,
    rules_from_patterns,
)

ROOT = "/media"
FILES = [
    "/media/videos/clip1.mp4",
    "/media/videos/clip2.mp4",
    "/media/day2/clip1.mp4",
    "/media/images/img1.jpg",
]


class PatternTests(unittest.TestCase):
    def test_name_pattern_matches_anywhere_and_path_pattern_matches_from_root(self):
        self.assertTrue(pattern_matches("clip1.mp4", "day2/clip1.mp4"))
        self.assertTrue(pattern_matches("videos/*.mp4", "videos/clip1.mp4"))
        self.assertFalse(pattern_matches("videos/*.mp4", "day2/clip1.mp4"))
        self.assertTrue(pattern_matches("**/clip1.mp4", "clip1.mp4"))
        self.assertTrue(pattern_matches("**/clip1.mp4", "day2/clip1.mp4"))


class ResolveTests(unittest.TestCase):
    def test_list_of_patterns_and_later_rules_override(self):
        rules = [
            {"match": ["clip1.mp4", "videos/clip2.mp4"], "options": {"whole": True}},
            {"match": ["day2/*.mp4"], "options": {"whole": False}},
        ]

        options, unmatched = resolve_media_options(FILES, ROOT, rules)

        self.assertTrue(options["/media/videos/clip1.mp4"]["whole"])
        self.assertTrue(options["/media/videos/clip2.mp4"]["whole"])
        self.assertFalse(options["/media/day2/clip1.mp4"]["whole"])
        self.assertNotIn("/media/images/img1.jpg", options)
        self.assertEqual(unmatched, [])

    def test_unmatched_patterns_are_reported(self):
        _, unmatched = resolve_media_options(FILES, ROOT, rules_from_patterns(["typo.mp4"]))

        self.assertEqual(unmatched, ["typo.mp4"])


class LoadRulesTests(unittest.TestCase):
    def load(self, data):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "media-rules.json")
            with open(path, "w") as file:
                json.dump(data, file)
            return load_rules(path)

    def test_valid_file_accepts_string_or_list_match(self):
        rules = self.load(
            {"version": 1, "rules": [{"match": "a.mp4", "whole": True}, {"match": ["b.mp4"], "whole": False}]}
        )

        self.assertEqual(rules[0]["match"], ["a.mp4"])
        self.assertEqual(rules[1]["options"], {"whole": False})

    def test_typos_and_wrong_types_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown option 'wole'"):
            self.load({"rules": [{"match": "a.mp4", "wole": True}]})
        with self.assertRaisesRegex(ValueError, "must be bool"):
            self.load({"rules": [{"match": "a.mp4", "whole": "yes"}]})
        with self.assertRaisesRegex(ValueError, "needs 'match'"):
            self.load({"rules": [{"whole": True}]})
        with self.assertRaisesRegex(ValueError, "Unsupported media rules version"):
            self.load({"version": 2, "rules": []})
