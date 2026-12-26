import math
import os

from moviepy import (
    AudioFileClip,
    CompositeAudioClip,
    ImageClip,
    VideoFileClip,
    concatenate_videoclips,
)
from moviepy.video.fx import CrossFadeIn

from renderer.audio_mix import CLIP_AUDIO_FADE, duck_music
from renderer.caption import add_title_overlay
from renderer.clip_normalizer import fit_size, normalize_clip
from renderer.image_loader import load_image_clip
from renderer.journey_end_card import get_end_card
from renderer.styles import DEFAULT_STYLE
from utils.focus_detector import detect_focus_point
from utils.effects_utils import apply_color_grade, ken_burns_effect
from moviepy.audio.fx import AudioFadeIn, AudioFadeOut


def render_video(
    timeline,
    music_path,
    output_path,
    title=None,
    subtitle=None,
    resolution=(1280, 720),
    fps=24,
    style=DEFAULT_STYLE,
    preview=False,
    audio_fades=None,
    music_start=0.0,
):
    clips = []
    kept_audio = []  # (index in clips, the clip's own sound)
    # a preview never needs source pixels beyond what the small frame can show
    max_video_size = max(resolution) if preview else None
    max_image_size = int(1.5 * max(resolution)) if preview else None

    for item in timeline:
        if item["type"] == "image":
            clip = load_image_clip(
                item["file"], duration=max(2, item["duration"]), max_size=max_image_size
            )

        elif item["type"] == "video":
            clip = safe_subclip(
                item["file"],
                item.get("start", 0),
                item.get("end"),
                max_size=max_video_size,
            )
            if item.get("keep_audio"):
                if clip.audio is None:
                    print(f"⚠️ No audio track to keep: {item['file']}")
                else:
                    # taken before the visual effects below, which do not carry audio over
                    kept_audio.append((len(clips), clip.audio))
        else:
            continue

        clip = apply_color_grade(clip, style)
        source_size = clip.size
        source_frame = clip.get_frame(0) if item["type"] == "image" else None
        clip = normalize_clip(clip, resolution=resolution, style=style)
        if item["type"] == "image":
            focus = focus_in_frame(
                detect_focus_point(source_frame), source_size, resolution, style
            )
            clip = ken_burns_effect(clip, zoom_factor=style.zoom_factor, focus=focus)

        clips.append(clip)

    end_card = get_end_card(resolution=resolution, style=style, max_size=max_image_size)
    clips.append(end_card)

    if style.transition == "crossfade":
        clips = [
            clips[0],
            *(
                clip.with_effects([CrossFadeIn(style.transition_duration)])
                for clip in clips[1:]
            ),
        ]

    composed_video = concatenate_videoclips(clips, method="compose")
    video = add_title_overlay(composed_video, title, subtitle, style=style)
    clip_sounds = place_clip_audio(kept_audio, clips)
    audio_options = dict(audio_fades or {})
    duck_level = audio_options.pop("duck", DEFAULT_DUCK)
    audio = get_audio_clip(
        music_path,
        video.duration,
        music_start=music_start,
        duck_intervals=[(sound.start, sound.end) for sound in clip_sounds],
        duck_level=duck_level,
        **audio_options,
    )
    if clip_sounds:
        audio = CompositeAudioClip([audio, *clip_sounds]).with_duration(video.duration)
    final = video.with_audio(audio)

    encoding = {"preset": "ultrafast", "threads": os.cpu_count() or 1} if preview else {}
    final.write_videofile(output_path, fps=fps, audio_codec="aac", **encoding)



def focus_in_frame(focus, source_size, resolution, style):
    """Maps a focus point on the source image to the letterboxed output frame."""
    media_w, media_h = fit_size(source_size, resolution, style)
    frame_w, frame_h = resolution
    x = (frame_w - media_w) / 2 + focus[0] * media_w
    y = (frame_h - media_h) / 2 + focus[1] * media_h
    return x / frame_w, y / frame_h


def safe_subclip(file, start=None, end=None, max_size=None):
    clip = VideoFileClip(file)

    if max_size and max(clip.size) > max_size:
        scale = max_size / max(clip.size)
        width, height = clip.size
        clip.close()
        clip = VideoFileClip(
            file, target_resolution=(round(width * scale), round(height * scale))
        )

    duration = clip.duration

    start = start or 0
    end = end or duration

    # ✅ Clamp values
    start = max(0, start)
    end = min(end, duration)

    # ✅ Fix invalid ranges
    if start >= end:
        return clip

    return clip.subclipped(start, end)

DEFAULT_DUCK = 0.2
LOOP_CROSSFADE = 1.0


def get_audio_clip(
    music_path,
    target_duration,
    fade_in=0.0,
    fade_out=0.0,
    duck_intervals=(),
    duck_level=DEFAULT_DUCK,
    music_start=0.0,
):
    """
    Fits the music to the video: trims it, or loops it with a crossfade at each
    loop point, then applies the fade-in and fade-out.
    """
    audio = AudioFileClip(music_path)
    if 0 < music_start < audio.duration:
        audio = audio.subclipped(music_start)

    if audio.duration >= target_duration:
        track = audio.subclipped(0, target_duration)
    else:
        track = loop_with_crossfade(audio, target_duration)

    track = duck_music(track, list(duck_intervals), duck_level)

    # Both fades together may not exceed the video length.
    fade_in = min(fade_in, track.duration)
    fade_out = min(fade_out, track.duration - fade_in)
    effects = []
    if fade_in > 0:
        effects.append(AudioFadeIn(fade_in))
    if fade_out > 0:
        effects.append(AudioFadeOut(fade_out))
    return track.with_effects(effects) if effects else track


def place_clip_audio(kept_audio, clips):
    """Positions each kept clip sound where its clip plays in the concatenated video."""
    starts, position = [], 0.0
    for clip in clips:
        starts.append(position)
        position += clip.duration

    sounds = []
    for index, audio in kept_audio:
        length = min(audio.duration, clips[index].duration)
        fade = min(CLIP_AUDIO_FADE, length / 2)
        sound = audio.subclipped(0, length).with_effects(
            [AudioFadeIn(fade), AudioFadeOut(fade)]
        )
        sounds.append(sound.with_start(starts[index]))
    return sounds


def loop_with_crossfade(audio, target_duration):
    overlap = min(LOOP_CROSSFADE, audio.duration / 4)
    step = audio.duration - overlap
    count = math.ceil((target_duration - audio.duration) / step) + 1

    segments = []
    for index in range(count):
        effects = []
        if index > 0:
            effects.append(AudioFadeIn(overlap))
        if index < count - 1:
            effects.append(AudioFadeOut(overlap))
        segments.append(audio.with_effects(effects).with_start(index * step))

    return CompositeAudioClip(segments).with_duration(target_duration)
