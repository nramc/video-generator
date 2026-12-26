import argparse
import math
import random
from pathlib import Path

from renderer.renderer import render_video
from renderer.styles import STYLE_NAMES, get_style
from timeline.beat_detector import analyze_music, find_music_start
from timeline.pacing import PACING_MODES
from timeline.beats_timeline_generator import generate_timeline_using_beats
from timeline.timeline_builder import load_timeline
from utils.date_utils import get_file_name_with_date
from utils.config import PROJECT_FILE_NAME, find_folder_music, load_config
from utils.media_curator import ORDER_MODES, curate_media, print_curation_report
from utils.media_loader import VIDEO_EXTENSIONS, load_media_files
from utils.media_rules import (
    POSITIONS,
    resolve_media_options,
    rules_from_patterns,
)


def parse_resolution(value):
    try:
        width, height = value.lower().split("x", 1)
        resolution = (int(width), int(height))
    except (AttributeError, ValueError):
        raise argparse.ArgumentTypeError("resolution must be formatted as WIDTHxHEIGHT")

    if any(dimension <= 0 for dimension in resolution):
        raise argparse.ArgumentTypeError("resolution dimensions must be positive")

    return resolution


def parse_fps(value):
    try:
        fps = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("FPS must be a positive number")

    if not math.isfinite(fps) or fps <= 0:
        raise argparse.ArgumentTypeError("FPS must be a positive number")

    return fps


def parse_seconds(value):
    try:
        seconds = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a number of seconds, 0 or more")

    if not math.isfinite(seconds) or seconds < 0:
        raise argparse.ArgumentTypeError("must be a number of seconds, 0 or more")
    return seconds


def parse_seed(value):
    try:
        seed = int(value)
    except ValueError:
        seed = -1
    if seed < 0:
        raise argparse.ArgumentTypeError("seed must be a whole number, 0 or more")
    return seed


def parse_music_start(value):
    if value.strip().lower() == "auto":
        return "auto"
    return parse_seconds(value)


PREVIEW_MAX_WIDTH = 640
PREVIEW_FPS = 12


def preview_resolution(resolution):
    """Scales down to PREVIEW_MAX_WIDTH, keeping the aspect ratio with even sides."""
    width, height = resolution
    if width <= PREVIEW_MAX_WIDTH:
        return width, height
    scale = PREVIEW_MAX_WIDTH / width
    return PREVIEW_MAX_WIDTH, max(2, round(height * scale / 2) * 2)


def create_parser():
    parser = argparse.ArgumentParser(description="Local Video Generator CLI")

    parser.add_argument(
        "folder",
        nargs="?",
        help=f"Project folder with images/videos; its {PROJECT_FILE_NAME} (if any) overrides settings",
    )
    parser.add_argument("--config", help="Project JSON/YAML config to layer over video-generator.json")
    parser.add_argument("--music", help="Path to music file (overrides config)")
    parser.add_argument("--media", help="Same as the folder argument")
    parser.add_argument("--output", help="Path to output video")
    parser.add_argument("--output-dir", help="Directory for generated output files (overrides config)")
    parser.add_argument("--timeline", help="Path to timeline.json")
    parser.add_argument("--auto-beat", action="store_true", help="Use beat-based timeline generation")
    parser.add_argument("--title", help="Title shown at the start (overrides config)")
    parser.add_argument("--subtitle", help="Subtitle shown at the start (overrides config)")
    parser.add_argument("--resolution", type=parse_resolution, help="Output size as WIDTHxHEIGHT")
    parser.add_argument("--fps", type=parse_fps, help="Output frame rate")
    parser.add_argument(
        "--order",
        choices=ORDER_MODES,
        help="Image order: shuffle, date (EXIF capture time) or scene (similar images together)",
    )
    parser.add_argument(
        "--no-curate",
        action="store_const",
        const=False,
        dest="curate",
        help="Keep blurry and near-duplicate images",
    )
    parser.add_argument(
        "--whole",
        action="append",
        metavar="PATTERN",
        help="Play matching videos as one uncut shot (file name or glob; repeatable)",
    )
    for position, where in (
        ("intro", "at the very start"),
        ("middle", "in the middle of the music"),
        ("outro", "at the very end"),
    ):
        parser.add_argument(
            f"--{position}",
            action="append",
            metavar="PATTERN",
            help=f"Place matching media {where} (file name or glob; repeatable)",
        )
    parser.add_argument(
        "--keep-audio",
        action="append",
        metavar="PATTERN",
        help="Play the sound of matching videos and lower the music meanwhile (file name or glob; repeatable)",
    )
    parser.add_argument(
        "--no-highlights",
        action="store_const",
        const=False,
        dest="video_highlights",
        help="Pick video segments randomly instead of scoring motion, sharpness and audio",
    )
    parser.add_argument("--fade-in", type=parse_seconds, help="Music fade-in in seconds (0 = off)")
    parser.add_argument("--fade-out", type=parse_seconds, help="Music fade-out in seconds (0 = off)")
    parser.add_argument(
        "--music-start",
        type=parse_music_start,
        help="Where the music begins: 'auto' (skip leading silence, start on a beat), seconds, or 0 for the track start",
    )
    parser.add_argument(
        "--seed",
        type=parse_seed,
        help="Repeat a video: the same inputs and seed give the same selection and order (printed on every run)",
    )
    parser.add_argument(
        "--pacing",
        choices=PACING_MODES,
        help="Clip length: 'energy' (shorter in loud parts, longer in quiet ones) or 'fixed' (every bar)",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Fast low-resolution, low-fps draft render (explicit --resolution/--fps still apply)",
    )
    parser.add_argument("--style", choices=STYLE_NAMES, help="Visual style preset")

    return parser


def apply_cli_overrides(config, args):
    overrides = {
        "music": args.music,
        "output_dir": args.output_dir,
        "title": args.title,
        "subtitle": args.subtitle,
        "resolution": args.resolution,
        "fps": args.fps,
        "style": args.style,
        "curate": args.curate,
        "media_order": args.order,
        "video_highlights": args.video_highlights,
        "seed": args.seed,
    }

    if args.preview:
        if args.resolution is None:
            config["resolution"] = preview_resolution(config["resolution"])
        if args.fps is None:
            config["fps"] = min(config["fps"], PREVIEW_FPS)

    for key, value in (("fade_in", args.fade_in), ("fade_out", args.fade_out), ("start", args.music_start)):
        if value is not None:
            config["audio"] = {**config["audio"], key: value}

    if args.pacing is not None:
        config["pacing"] = {**config["pacing"], "mode": args.pacing}

    for key, value in overrides.items():
        if value is None:
            continue
        if key in {"music", "output_dir"}:
            value = str(Path(value).expanduser().resolve())
        config[key] = value

    return config


def resolve_media_arg(args, parser):
    """The folder argument and --media are the same input; accept either, not two different ones."""
    if args.folder and args.media and Path(args.folder).resolve() != Path(args.media).resolve():
        parser.error("Give the media folder once: either the folder argument or --media")
    args.media = args.folder or args.media


def load_runtime_config(args, parser):
    project_dir = Path(args.media).expanduser() if args.media else None
    if project_dir is not None and not project_dir.is_dir():
        parser.error(f"Media directory not found: {project_dir.resolve()}")

    try:
        config = load_config(args.config, project_dir=project_dir)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    config = apply_cli_overrides(config, args)
    if not config["music"]:
        parser.error("Music is required; set it in a config file or pass --music")
    if project_dir is not None and not args.music and config["music"].startswith(str(project_dir.resolve())):
        print(f"🎵 Using music from the folder: {Path(config['music']).name}")
        _, count = find_folder_music(project_dir)
        if count > 1:
            print(f"⚠️ {count} audio files in the folder; using the first by name")

    music_path = Path(config["music"])
    if not music_path.is_file():
        parser.error(f"Music file not found: {music_path}")

    try:
        style = get_style(config["style"])
    except ValueError as error:
        parser.error(str(error))

    return config, music_path, style


def resolve_output_paths(args, config):
    output_dir = Path(config["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = (
        Path(args.output).expanduser().resolve()
        if args.output
        else output_dir / get_file_name_with_date("preview.mp4" if args.preview else "output.mp4")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    return output_dir, output_path


def load_media_from_args(media_arg, parser):
    if not media_arg:
        parser.error("A media folder is required: python cli.py FOLDER (or --timeline FILE)")

    media_path = Path(media_arg).expanduser().resolve()
    if not media_path.is_dir():
        parser.error(f"Media directory not found: {media_path}")

    media_files = load_media_files(str(media_path))
    if not media_files:
        parser.error(f"No supported media files found in: {media_path}")

    return media_files


def resolve_timeline_mode(args, config):
    if args.auto_beat:
        return "beat"
    return config["timeline_mode"]


def load_or_generate_timeline(args, config, music_path, output_dir, parser):
    audio_options = dict(config["audio"])
    music_start_setting = audio_options["start"]
    if args.timeline:
        music_start = find_music_start(str(music_path), music_start_setting, config["pacing"])
        return load_timeline(args.timeline), music_start

    media_files = load_media_from_args(args.media, parser)
    print(f"✅ Found {len(media_files)} media files")

    result = curate_media(
        media_files,
        order=config["media_order"],
        drop_blurry=config["curate"],
        drop_duplicates=config["curate"],
    )
    print_curation_report(result)
    media_files = result.files
    if not media_files:
        parser.error("No usable media files left after curation")

    generators = {
        "beat": generate_timeline_using_beats,
    }
    generator = generators[resolve_timeline_mode(args, config)]
    media_options = resolve_media_flags(args, config, media_files)
    seed = config["seed"]
    if seed is None:
        seed = random.SystemRandom().randrange(2**32)
    print(f"🎲 Seed: {seed} (use --seed {seed} to repeat this video)")
    grid = analyze_music(str(music_path), music_start_setting, config["pacing"])
    timeline = generator(
        media_files,
        str(music_path),
        output_dir=str(output_dir),
        shuffle=config["media_order"] == "shuffle",
        highlights=config["video_highlights"],
        whole_videos=media_options["whole"],
        positions=media_options["positions"],
        keep_audio_videos=media_options["keep_audio"],
        durations=grid.durations,
        seed=seed,
    )
    return timeline, grid.start


VIDEO_ONLY_OPTIONS = {
    "whole": "✅ Playing {count} video(s) whole",
    "keep_audio": "✅ Keeping the sound of {count} video(s) (music is lowered meanwhile)",
}


def resolve_media_flags(args, config, media_files):
    """Returns {option: [video files]} for the per-file options that apply to videos."""
    media_root = Path(args.media).expanduser().resolve()
    rules = list(config["rules"])
    rules += rules_from_patterns(args.whole, "whole")
    rules += rules_from_patterns(args.keep_audio, "keep_audio")
    for position in POSITIONS:
        rules += rules_from_patterns(getattr(args, position), "position", position)

    options, unmatched = resolve_media_options(media_files, media_root, rules)
    for pattern in unmatched:
        print(f"⚠️ Media rule matched no files: {pattern}")

    selected = {name: [] for name in VIDEO_ONLY_OPTIONS}
    for file, file_options in options.items():
        for name in VIDEO_ONLY_OPTIONS:
            if not file_options.get(name):
                continue
            if file.lower().endswith(VIDEO_EXTENSIONS):
                selected[name].append(file)
            else:
                print(f"⚠️ '{name}' only applies to videos (ignored): {file}")

    for name, message in VIDEO_ONLY_OPTIONS.items():
        if selected[name]:
            print(message.format(count=len(selected[name])))

    selected["positions"] = {
        file: file_options["position"] for file, file_options in options.items() if "position" in file_options
    }
    for position in POSITIONS:
        count = list(selected["positions"].values()).count(position)
        if count:
            print(f"✅ Placing {count} file(s) as {position}")
    return selected


def resolve_title(config, args):
    title = config["title"].strip()
    if title:
        return title

    if args.media:
        title = Path(args.media).name
    else:
        title = Path(args.timeline).stem

    return title or "Video"


def main(argv=None):
    parser = create_parser()
    args = parser.parse_args(argv)
    resolve_media_arg(args, parser)
    config, music_path, style = load_runtime_config(args, parser)
    output_dir, output_path = resolve_output_paths(args, config)
    timeline, music_start = load_or_generate_timeline(args, config, music_path, output_dir, parser)

    if timeline is None:
        parser.error("Timeline generation did not return a timeline")

    title = resolve_title(config, args)
    subtitle = config["subtitle"].strip() or None
    render_video(
        timeline,
        str(music_path),
        str(output_path),
        title,
        subtitle,
        resolution=config["resolution"],
        fps=config["fps"],
        style=style,
        preview=args.preview,
        audio_fades={key: value for key, value in config["audio"].items() if key != "start"},
        music_start=music_start,
    )
    print(f"✅ Video saved to {output_path}")

if __name__ == "__main__":
    main()
