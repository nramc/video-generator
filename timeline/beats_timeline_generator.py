from concurrent.futures import ThreadPoolExecutor
import json
import os

from moviepy import VideoFileClip
import random

from timeline.beat_detector import generate_duration_using_beats
from timeline.video_highlights import analyze_video, best_window
from timeline.timeline_builder import create_intro_entry, get_intro_media
from utils.date_utils import get_file_name_with_date
from utils.video_normalizer import ensure_valid_video



def generate_timeline_using_beats(
    media_files,
    music_path,
    output_dir="output",
    shuffle=True,
    highlights=True,
    whole_videos=(),
    keep_audio_videos=(),
    durations=None,
):
    if durations is None:
        durations = generate_duration_using_beats(music_path)
    whole_videos = set(whole_videos)

    intro_media, remaining_media = get_intro_media(media_files)

    if intro_media in whole_videos:
        # a whole-video intro is placed by build_timeline like any other whole video
        timeline = build_timeline(
            media_files,
            durations,
            shuffle=shuffle,
            highlights=highlights,
            whole_videos=whole_videos,
            whole_first=True,
        )
    else:
        timeline = build_timeline(
            remaining_media,
            durations[1:],
            shuffle=shuffle,
            highlights=highlights,
            whole_videos=whole_videos,
        )
        if intro_media:
            intro_entry = create_intro_entry(intro_media, duration=durations[0])
            timeline.insert(0, intro_entry)

    keep_audio = set(keep_audio_videos)
    for entry in timeline:
        if entry["type"] == "video" and entry["file"] in keep_audio:
            entry["keep_audio"] = True

    save_timeline(timeline, output_dir=output_dir)
    return timeline


def save_timeline(timeline, output_path=None, output_dir="output"):
    if output_path is None:
        output_path = os.path.join(output_dir, get_file_name_with_date("timeline_beat.json"))

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    with open(output_path, "w") as f:
        json.dump(timeline, f, indent=2)

    print(f"✅ Timeline saved to {output_path}")

def build_timeline(
    media_files,
    durations,
    max_video_reuse=3,
    shuffle=True,
    highlights=True,
    whole_videos=(),
    whole_first=False,
):
    timeline = []

    images, video_files = split_media_files(media_files)
    whole_files = [f for f in video_files if f in set(whole_videos)]
    video_files = [f for f in video_files if f not in set(whole_files)]

    videos = load_videos(video_files)
    whole_files = load_videos(whole_files)
    video_info = prepare_video_info(videos, highlights=highlights)
    video_info.update(prepare_video_info(whole_files, highlights=False))

    if shuffle:
        random.shuffle(images)

    state = init_state()

    whole_targets = whole_video_targets(len(whole_files), sum(durations), whole_first)
    grid_time = 0.0
    carry = 0.0
    index = 0

    while index < len(durations):
        if whole_files and grid_time >= whole_targets[0] - 1e-9:
            file = whole_files.pop(0)
            whole_targets.pop(0)
            length = video_info[file]["duration"]
            beats_used, covered = beats_covering(durations, index, length)

            timeline.append(create_whole_video_entry(file, length))
            # re-sync: the next clip absorbs the difference to the beat grid
            carry += covered - length
            index += beats_used
            grid_time += covered
            continue

        grid_time += durations[index]
        adjusted = float(durations[index]) + carry
        duration = max(2.0, adjusted)
        carry = adjusted - duration
        index += 1

        use_video = should_use_video(duration, videos)

        # ✅ IMAGE
        if not use_video:
            entry = get_next_image(images, state, duration)
            if entry:
                timeline.append(entry)
                continue

        # ✅ VIDEO
        entry = process_video_clip(
            duration,
            videos,
            video_info,
            state,
            max_video_reuse
        )

        if not entry and use_video:
            # no eligible video right now; an image keeps the timeline going
            entry = get_next_image(images, state, duration)

        if entry:
            timeline.append(entry)
        else:
            break

    for file in whole_files:
        # whole videos that found no slot still belong in the video
        timeline.append(create_whole_video_entry(file, video_info[file]["duration"]))

    return timeline


def whole_video_targets(count, total, first=False):
    """Beat-grid times at which whole videos start: spread evenly across the music."""
    targets = [(n + 1) / (count + 1) * total for n in range(count)]
    if first and targets:
        targets[0] = 0.0
    return targets


def beats_covering(durations, index, length):
    """How many beat durations from `index` come closest to `length`, and their total."""
    covered = 0.0
    used = 0
    while index + used < len(durations):
        covered += durations[index + used]
        used += 1
        if covered >= length:
            break

    if used > 1 and length - (covered - durations[index + used - 1]) < covered - length:
        used -= 1
        covered -= durations[index + used]

    return used, covered


def create_whole_video_entry(file, length):
    return {
        "type": "video",
        "file": file,
        "start": 0,
        "end": length,
        "whole": True,
    }

def split_media_files(media_files):
    image_ext = (".jpg", ".jpeg", ".png")
    video_ext = (".mp4", ".mov", ".mkv")

    images = [f for f in media_files if f.lower().endswith(image_ext)]
    videos = [f for f in media_files if f.lower().endswith(video_ext)]

    for f in media_files:
        if not f.lower().endswith(image_ext) and not f.lower().endswith(video_ext):
            print(f"⚠️ Unsupported media file (ignored): {f}")

    return images, videos

from concurrent.futures import ThreadPoolExecutor

def load_videos(video_files):
    with ThreadPoolExecutor(max_workers=4) as executor:
        return list(executor.map(ensure_valid_video, video_files))
    
from moviepy import VideoFileClip

def prepare_video_info(videos, highlights=True):
    info = {}

    analyses = {}
    if highlights and videos:
        print(f"✅ Scoring highlights in {len(videos)} video(s)")
        with ThreadPoolExecutor(max_workers=4) as executor:
            analyses = dict(zip(videos, executor.map(analyze_video, videos)))

    for f in videos:
        clip = VideoFileClip(f)
        info[f] = {
            "clip": clip,
            "duration": clip.duration,
            "analysis": analyses.get(f),
        }

    return info

def init_state():
    return {
        "image_index": 0,
        "last_video_file": None,
        "video_usage": {},
        "video_count": {},
        "video_segments_used": {}
    }

def should_use_video(duration, videos):
    if not videos:
        return False

    # probability increases with duration
    prob = min(1.0, max(0.2, duration / 5.0))

    return random.random() < prob

def get_next_image(images, state, duration):
    if state["image_index"] >= len(images):
        return None

    file = images[state["image_index"]]
    state["image_index"] += 1

    return {
        "type": "image",
        "file": file,
        "duration": duration
    }

def process_video_clip(duration, videos, video_info, state, max_video_reuse):
    pool = build_weighted_pool(videos, video_info, state, max_video_reuse)

    if not pool:
        return None

    file = select_video_file(pool)

    start, end, score = select_video_segment(file, duration, video_info, state)

    update_video_state(file, duration, start, end, state)

    return create_video_entry(file, start, end, score)

def build_weighted_pool(videos, video_info, state, max_video_reuse):
    pool = []

    for f in videos:
        if f == state["last_video_file"]:
            continue

        if state["video_count"].get(f, 0) >= max_video_reuse:
            continue

        info = video_info[f]
        remaining = info["duration"] - state["video_usage"].get(f, 0)

        if remaining <= 0:
            continue

        weight = remaining

        if state["video_count"].get(f, 0) == 0:
            weight *= 2

        pool.append((f, weight))

    return pool

def select_video_file(pool):
    files = [f for f, _ in pool]
    weights = [w for _, w in pool]

    return random.choices(files, weights=weights, k=1)[0]

def select_video_segment(file, duration, video_info, state):
    video_length = video_info[file]["duration"]

    max_start = max(0, video_length - duration)

    used_segments = state["video_segments_used"].get(file, [])

    analysis = video_info[file].get("analysis")
    if analysis:
        start, score = best_window(
            analysis["scores"], analysis["step"], duration, video_length, used_segments
        )
        return start, start + duration, score

    best_start = 0
    best_score = -1

    for _ in range(6):
        candidate = random.uniform(0, max_start) if max_start > 0 else 0

        if not used_segments:
            return candidate, candidate + duration, None

        min_dist = min(
            min(abs(candidate - start), abs(candidate - end))
            for start, end in used_segments
        )

        if min_dist > best_score:
            best_score = min_dist
            best_start = candidate

    return best_start, best_start + duration, None

def update_video_state(file, duration, start, end, state):
    state["last_video_file"] = file

    state["video_usage"][file] = state["video_usage"].get(file, 0) + duration
    state["video_count"][file] = state["video_count"].get(file, 0) + 1

    state["video_segments_used"].setdefault(file, []).append((start, end))

def create_video_entry(file, start, end, score=None):
    entry = {
        "type": "video",
        "file": file,
        "start": start,
        "end": end
    }
    if score is not None:
        entry["highlight_score"] = round(score, 3)
    return entry
