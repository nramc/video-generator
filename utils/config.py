import json
import math
from pathlib import Path

import yaml

from timeline.pacing import DEFAULT_PACING, PACING_MODES, PACING_OPTIONS
from utils.media_curator import ORDER_MODES
from utils.media_loader import AUDIO_EXTENSIONS
from utils.media_rules import rules_from_patterns, validate_rule

PROJECT_FILE_NAME = ".vgen.yml"

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[1] / "video-generator.json"
DEFAULT_VALUES = {
    "music": None,
    "title": "",
    "subtitle": "",
    "output_dir": "output",
    "resolution": [1280, 720],
    "fps": 24,
    "timeline_mode": "beat",
    "style": "cinematic",
    "curate": True,
    "media_order": "shuffle",
    "seed": None,
    "video_highlights": True,
    "rules": [],
    "pacing": dict(DEFAULT_PACING),
    "audio": {"fade_in": 0.5, "fade_out": 2.0, "duck": 0.2, "start": "auto", "loudness": None},
}
CONFIG_KEYS = set(DEFAULT_VALUES)
PATH_KEYS = {"music", "output_dir"}
# Shortcuts for rules, merged into "rules" while reading: key -> (rule option, value).
RULE_SHORTCUTS = {
    "whole": ("whole", True),
    "intro": ("position", "intro"),
    "middle": ("position", "middle"),
    "outro": ("position", "outro"),
}
ACCEPTED_KEYS = CONFIG_KEYS | set(RULE_SHORTCUTS)


def find_folder_music(folder):
    """Returns the first audio file directly inside the folder, plus how many were found."""
    audio = sorted(
        str(path.resolve())
        for path in Path(folder).iterdir()
        if path.is_file() and path.suffix.lower() in AUDIO_EXTENSIONS
    )
    return (audio[0] if audio else None), len(audio)


def load_config(config_path=None, default_config_path=DEFAULT_CONFIG_PATH, project_dir=None):
    """
    Layers: defaults < video-generator.json < config_path < <project_dir>/.vgen.yml.
    Without music in any layer, an audio file inside project_dir is used.
    """
    default_path = Path(default_config_path).expanduser().resolve()
    if not default_path.is_file():
        raise FileNotFoundError(f"Default config file not found: {default_path}")

    config = dict(DEFAULT_VALUES)
    config["output_dir"] = str((default_path.parent / config["output_dir"]).resolve())
    _merge(config, _read_config(default_path))

    if config_path is not None:
        extra_path = Path(config_path).expanduser().resolve()
        if extra_path != default_path:
            _merge(config, _read_config(extra_path))

    if project_dir is not None:
        project_data = {}
        project_file = Path(project_dir).expanduser().resolve() / PROJECT_FILE_NAME
        if project_file.is_file():
            project_data = _read_config(project_file)
            _merge(config, project_data)
        if "music" not in project_data:
            folder_music, _ = find_folder_music(project_dir)
            if folder_music:
                config["music"] = folder_music

    _validate_config(config)
    config["resolution"] = tuple(config["resolution"])
    return config


def _merge(config, data):
    """Like dict.update, but 'audio' and 'pacing' merge key by key so a layer can set only fade_out."""
    data = dict(data)
    for key in ("audio", "pacing"):
        if key in data and isinstance(data[key], dict):
            data[key] = {**config[key], **data[key]}
    config.update(data)


def _read_config(path):
    if not path.is_file():
        raise FileNotFoundError(f"Config file not found: {path}")

    text = path.read_text(encoding="utf-8")
    try:
        if path.suffix.lower() in {".yml", ".yaml"} or path.name == PROJECT_FILE_NAME:
            data = yaml.safe_load(text)
            data = {} if data is None else data
        else:
            data = json.loads(text)
    except (json.JSONDecodeError, yaml.YAMLError) as error:
        raise ValueError(f"Invalid config file {path}: {error}") from None

    if not isinstance(data, dict):
        raise ValueError(f"Config must contain an object of settings: {path}")

    unknown_keys = set(data) - ACCEPTED_KEYS
    if unknown_keys:
        names = ", ".join(sorted(unknown_keys))
        raise ValueError(f"Unknown config option(s) in {path}: {names}")

    for key in PATH_KEYS.intersection(data):
        value = data[key]
        if value is not None:
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"'{key}' must be a non-empty path or null")
            path_value = Path(value).expanduser()
            if not path_value.is_absolute():
                path_value = path.parent / path_value
            data[key] = str(path_value.resolve())

    _normalize_rules(data, path)
    return data


def _normalize_rules(data, path):
    if "rules" not in data and not any(key in data for key in RULE_SHORTCUTS):
        return

    raw_rules = data.get("rules") or []
    if not isinstance(raw_rules, list):
        raise ValueError(f"'rules' must be a list in {path}")
    rules = [validate_rule(rule, index, path) for index, rule in enumerate(raw_rules, start=1)]

    for key, (option, value) in RULE_SHORTCUTS.items():
        patterns = data.pop(key, None) or []
        if isinstance(patterns, str):
            patterns = [patterns]
        if not isinstance(patterns, list) or not all(isinstance(item, str) and item.strip() for item in patterns):
            raise ValueError(f"'{key}' must be a file name/glob or a list of them in {path}")
        rules += rules_from_patterns(patterns, option, value)

    data["rules"] = rules


def _validate_config(config):
    _validate_music(config["music"])
    _validate_text_fields(config)
    _validate_output_dir(config["output_dir"])
    _validate_resolution(config["resolution"])
    _validate_fps(config["fps"])
    _validate_timeline_mode(config["timeline_mode"])
    _validate_style(config["style"])
    _validate_curation(config)
    _validate_seed(config["seed"])
    _validate_audio(config["audio"])
    _validate_pacing(config["pacing"])


def _validate_music(music):
    if music is not None and (not isinstance(music, str) or not music.strip()):
        raise ValueError("'music' must be a non-empty path or null")


def _validate_text_fields(config):
    for key in ("title", "subtitle"):
        if not isinstance(config[key], str):
            raise ValueError(f"'{key}' must be a string")


def _validate_output_dir(output_dir):
    if not isinstance(output_dir, str) or not output_dir.strip():
        raise ValueError("'output_dir' must be a non-empty path")


def _validate_resolution(resolution):
    if (
        not isinstance(resolution, (list, tuple))
        or len(resolution) != 2
        or any(type(dimension) is not int or dimension <= 0 for dimension in resolution)
    ):
        raise ValueError("'resolution' must contain two positive integers")


def _validate_fps(fps):
    if (
        isinstance(fps, bool)
        or not isinstance(fps, (int, float))
        or not math.isfinite(fps)
        or fps <= 0
    ):
        raise ValueError("'fps' must be a positive number")


def _validate_timeline_mode(timeline_mode):
    if not isinstance(timeline_mode, str) or timeline_mode != "beat":
        raise ValueError("'timeline_mode' must be 'beat'")


def _validate_curation(config):
    if not isinstance(config["curate"], bool):
        raise ValueError("'curate' must be true or false")
    if not isinstance(config["video_highlights"], bool):
        raise ValueError("'video_highlights' must be true or false")
    if config["media_order"] not in ORDER_MODES:
        raise ValueError(f"'media_order' must be one of: {', '.join(ORDER_MODES)}")


AUDIO_OPTIONS = ("fade_in", "fade_out", "duck", "start", "loudness")


def _validate_audio(audio):
    if not isinstance(audio, dict):
        raise ValueError("'audio' must be an object, e.g. {fade_in: 0.5, fade_out: 2}")
    unknown = set(audio) - set(AUDIO_OPTIONS)
    if unknown:
        raise ValueError(
            f"Unknown 'audio' option(s): {', '.join(sorted(unknown))}; supported: {', '.join(AUDIO_OPTIONS)}"
        )
    for key, value in audio.items():
        if key == "start" and value == "auto":
            continue
        if key == "loudness":
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not -50 <= value <= -5
            ):
                raise ValueError("'audio.loudness' must be a target in LUFS between -50 and -5 (e.g. -16), or null")
            continue
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):
            extra = " (or 'auto')" if key == "start" else ""
            raise ValueError(f"'audio.{key}' must be a number, 0 or more{extra}")
    if audio["duck"] > 1:
        raise ValueError("'audio.duck' is a music volume between 0 (silent) and 1 (unchanged)")


def _validate_seed(seed):
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int) or seed < 0):
        raise ValueError("'seed' must be a whole number, 0 or more, or null (a new random seed each run)")


def _validate_pacing(pacing):
    if not isinstance(pacing, dict):
        raise ValueError("'pacing' must be an object, e.g. {mode: energy, bar_beats: 4}")
    unknown = set(pacing) - set(PACING_OPTIONS)
    if unknown:
        raise ValueError(
            f"Unknown 'pacing' option(s): {', '.join(sorted(unknown))}; supported: {', '.join(PACING_OPTIONS)}"
        )
    if pacing["mode"] not in PACING_MODES:
        raise ValueError(f"'pacing.mode' must be one of: {', '.join(PACING_MODES)}")
    if not isinstance(pacing["downbeats"], bool):
        raise ValueError("'pacing.downbeats' must be true or false")
    bar = pacing["bar_beats"]
    if isinstance(bar, bool) or not isinstance(bar, int) or not 2 <= bar <= 8:
        raise ValueError("'pacing.bar_beats' must be a whole number of beats between 2 and 8 (usually 4)")


def _validate_style(style):
    if not isinstance(style, str) or not style.strip():
        raise ValueError("'style' must be a non-empty string")
