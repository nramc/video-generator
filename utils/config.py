import json
import math
from pathlib import Path

from utils.media_curator import ORDER_MODES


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
    "video_highlights": True,
    "media_rules": None,
}
CONFIG_KEYS = set(DEFAULT_VALUES)
PATH_KEYS = {"music", "output_dir", "media_rules"}


def load_config(config_path=None, default_config_path=DEFAULT_CONFIG_PATH):
    default_path = Path(default_config_path).expanduser().resolve()
    if not default_path.is_file():
        raise FileNotFoundError(f"Default config file not found: {default_path}")

    config = dict(DEFAULT_VALUES)
    config["output_dir"] = str((default_path.parent / config["output_dir"]).resolve())
    config.update(_read_config(default_path))

    if config_path is not None:
        project_path = Path(config_path).expanduser().resolve()
        if project_path != default_path:
            config.update(_read_config(project_path))

    _validate_config(config)
    config["resolution"] = tuple(config["resolution"])
    return config


def _read_config(path):
    if not path.is_file():
        raise FileNotFoundError(f"Config file not found: {path}")

    with path.open(encoding="utf-8") as config_file:
        data = json.load(config_file)

    if not isinstance(data, dict):
        raise ValueError(f"Config must contain a JSON object: {path}")

    unknown_keys = set(data) - CONFIG_KEYS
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

    return data


def _validate_config(config):
    _validate_music(config["music"])
    _validate_media_rules(config["media_rules"])
    _validate_text_fields(config)
    _validate_output_dir(config["output_dir"])
    _validate_resolution(config["resolution"])
    _validate_fps(config["fps"])
    _validate_timeline_mode(config["timeline_mode"])
    _validate_style(config["style"])
    _validate_curation(config)


def _validate_music(music):
    if music is not None and (not isinstance(music, str) or not music.strip()):
        raise ValueError("'music' must be a non-empty path or null")


def _validate_media_rules(media_rules):
    if media_rules is not None and (not isinstance(media_rules, str) or not media_rules.strip()):
        raise ValueError("'media_rules' must be a non-empty path or null")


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


def _validate_style(style):
    if not isinstance(style, str) or not style.strip():
        raise ValueError("'style' must be a non-empty string")
