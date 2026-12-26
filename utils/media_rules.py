import fnmatch
import json
import os
from pathlib import Path

RULES_FILE_NAME = "media-rules.json"
SUPPORTED_VERSION = 1

# Option name -> expected type. A new per-media option only needs an entry here
# and code that reads it from the resolved options.
SUPPORTED_OPTIONS = {"whole": bool}


def load_rules(path):
    """
    Loads a media rules file:
    {"version": 1, "rules": [{"match": "clip1.mp4" | ["a.mp4", "day2/*.jpg"], "whole": true}]}
    """
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise FileNotFoundError(f"Media rules file not found: {path}") from None
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in media rules file {path}: {error}") from None

    if not isinstance(data, dict):
        raise ValueError(f"Media rules file must contain a JSON object: {path}")
    if data.get("version", SUPPORTED_VERSION) != SUPPORTED_VERSION:
        raise ValueError(f"Unsupported media rules version in {path}: {data['version']}")

    unknown = set(data) - {"version", "rules"}
    if unknown:
        raise ValueError(f"Unknown key(s) in {path}: {', '.join(sorted(unknown))}")
    rules = data.get("rules", [])
    if not isinstance(rules, list):
        raise ValueError(f"'rules' must be a list in {path}")

    return [validate_rule(rule, index, path) for index, rule in enumerate(rules, start=1)]


def validate_rule(rule, index, source):
    where = f"rule {index} in {source}"
    if not isinstance(rule, dict):
        raise ValueError(f"{where} must be an object")

    patterns = rule.get("match")
    if isinstance(patterns, str):
        patterns = [patterns]
    if (
        not isinstance(patterns, list)
        or not patterns
        or not all(isinstance(p, str) and p.strip() for p in patterns)
    ):
        raise ValueError(f"{where} needs 'match': a pattern or a list of patterns")

    options = {key: value for key, value in rule.items() if key != "match"}
    if not options:
        raise ValueError(f"{where} has no options; supported: {', '.join(SUPPORTED_OPTIONS)}")
    for key, value in options.items():
        if key not in SUPPORTED_OPTIONS:
            raise ValueError(
                f"Unknown option '{key}' in {where}; supported: {', '.join(SUPPORTED_OPTIONS)}"
            )
        if not isinstance(value, SUPPORTED_OPTIONS[key]):
            raise ValueError(f"Option '{key}' in {where} must be {SUPPORTED_OPTIONS[key].__name__}")

    return {"match": patterns, "options": options}


def rules_from_patterns(patterns, option="whole"):
    return [{"match": [pattern], "options": {option: True}} for pattern in patterns or []]


def pattern_matches(pattern, relative_path):
    """A pattern without '/' matches the file name anywhere; otherwise the path from the media folder."""
    pattern = pattern.replace("\\", "/")
    if "/" not in pattern:
        return fnmatch.fnmatchcase(os.path.basename(relative_path), pattern)
    candidates = [pattern]
    if pattern.startswith("**/"):
        candidates.append(pattern[3:])
    return any(fnmatch.fnmatchcase(relative_path, candidate) for candidate in candidates)


def resolve_media_options(media_files, media_root, rules):
    """
    Returns ({file: options}, [patterns that matched nothing]).
    Later rules override earlier ones, option by option.
    """
    relative = {
        file: Path(os.path.relpath(file, media_root)).as_posix() for file in media_files
    }
    options = {}
    unmatched = []

    for rule in rules:
        for pattern in rule["match"]:
            matches = [f for f, rel in relative.items() if pattern_matches(pattern, rel)]
            if not matches:
                unmatched.append(pattern)
            for file in matches:
                options.setdefault(file, {}).update(rule["options"])

    return options, unmatched
