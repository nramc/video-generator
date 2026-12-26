from moviepy import ImageClip, VideoFileClip, concatenate_videoclips, AudioFileClip
from moviepy.video.fx import CrossFadeIn

from renderer.caption import add_title_overlay
from renderer.clip_normalizer import fit_size, normalize_clip
from renderer.image_loader import load_image_clip
from renderer.journey_end_card import get_end_card
from renderer.styles import DEFAULT_STYLE
from utils.focus_detector import detect_focus_point
from utils.effects_utils import apply_color_grade, ken_burns_effect
from moviepy.audio.fx import AudioLoop


def render_video(
    timeline,
    music_path,
    output_path,
    title=None,
    subtitle=None,
    resolution=(1280, 720),
    fps=24,
    style=DEFAULT_STYLE,
):
    clips = []

    for item in timeline:
        if item["type"] == "image":
            clip = load_image_clip(item["file"], duration=max(2, item["duration"]))

        elif item["type"] == "video":
            clip = safe_subclip(item["file"], item.get("start", 0), item.get("end"))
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

    end_card = get_end_card(resolution=resolution, style=style)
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
    audio = get_audio_clip(music_path, video.duration)
    final = video.with_audio(audio)

    final.write_videofile(output_path, fps=fps, audio_codec="aac")



def focus_in_frame(focus, source_size, resolution, style):
    """Maps a focus point on the source image to the letterboxed output frame."""
    media_w, media_h = fit_size(source_size, resolution, style)
    frame_w, frame_h = resolution
    x = (frame_w - media_w) / 2 + focus[0] * media_w
    y = (frame_h - media_h) / 2 + focus[1] * media_h
    return x / frame_w, y / frame_h


def safe_subclip(file, start=None, end=None):
    clip = VideoFileClip(file)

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

def get_audio_clip(music_path, target_duration):
    audio = AudioFileClip(music_path)

    if audio.duration < target_duration:
        audio = audio.with_effects([
            AudioLoop(duration=target_duration)
        ])
    else:
        audio = audio.subclipped(0, target_duration)

    return audio