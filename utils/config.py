import json
import math
from pathlib import Path


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[1] / "video-generator.json"
DEFAULT_VALUES = {
    "music": None,
    "title": "",
    "subtitle": "",
    "output_dir": "output",
    "resolution": [1280, 720],
    "fps": 24,
    "timeline_mode": "beat",
}
CONFIG_KEYS = set(DEFAULT_VALUES)
PATH_KEYS = {"music", "output_dir"}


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
    music = config["music"]
    if music is not None and (not isinstance(music, str) or not music.strip()):
        raise ValueError("'music' must be a non-empty path or null")

    for key in ("title", "subtitle"):
        if not isinstance(config[key], str):
            raise ValueError(f"'{key}' must be a string")

    if not isinstance(config["output_dir"], str) or not config["output_dir"].strip():
        raise ValueError("'output_dir' must be a non-empty path")

    resolution = config["resolution"]
    if (
        not isinstance(resolution, (list, tuple))
        or len(resolution) != 2
        or any(type(dimension) is not int or dimension <= 0 for dimension in resolution)
    ):
        raise ValueError("'resolution' must contain two positive integers")

    fps = config["fps"]
    if (
        isinstance(fps, bool)
        or not isinstance(fps, (int, float))
        or not math.isfinite(fps)
        or fps <= 0
    ):
        raise ValueError("'fps' must be a positive number")

    if not isinstance(config["timeline_mode"], str) or config["timeline_mode"] not in {
        "beat",
        "llm",
    }:
        raise ValueError("'timeline_mode' must be 'beat' or 'llm'")
