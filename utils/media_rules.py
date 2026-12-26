import fnmatch
import os
from pathlib import Path

# Option name -> expected type. A new per-media option only needs an entry here
# and code that reads it from the resolved options.
SUPPORTED_OPTIONS = {"whole": bool, "keep_audio": bool, "position": str}
POSITIONS = ("intro", "middle", "outro")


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
        if key == "position" and value not in POSITIONS:
            raise ValueError(f"Option 'position' in {where} must be one of: {', '.join(POSITIONS)}")

    return {"match": patterns, "options": options}


def rules_from_patterns(patterns, option="whole", value=True):
    return [{"match": [pattern], "options": {option: value}} for pattern in patterns or []]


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
