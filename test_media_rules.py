import os
import unittest

from utils.media_rules import (
    pattern_matches,
    resolve_media_options,
    rules_from_patterns,
    validate_rule,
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


class ValidateRuleTests(unittest.TestCase):
    def test_valid_rule_accepts_string_or_list_match(self):
        first = validate_rule({"match": "a.mp4", "whole": True}, 1, "test")
        second = validate_rule({"match": ["b.mp4"], "whole": False}, 2, "test")

        self.assertEqual(first["match"], ["a.mp4"])
        self.assertEqual(second["options"], {"whole": False})

    def test_typos_and_wrong_types_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown option 'wole'"):
            validate_rule({"match": "a.mp4", "wole": True}, 1, "test")
        with self.assertRaisesRegex(ValueError, "must be bool"):
            validate_rule({"match": "a.mp4", "whole": "yes"}, 1, "test")
        with self.assertRaisesRegex(ValueError, "needs 'match'"):
            validate_rule({"whole": True}, 1, "test")
