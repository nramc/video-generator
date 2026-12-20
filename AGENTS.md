# Repository guide

## Project overview

This repository is a local Python CLI that assembles images and video clips into a music-backed video. Run commands from the repository root: timeline entries and visual assets use paths relative to the current working directory.

`cli.py` selects a timeline source and calls `renderer.renderer.render_video`:

- A supplied `--timeline` JSON file is loaded and takes precedence over automatic generation. Entries use `{"type": "image", "file": "...", "duration": ...}` or `{"type": "video", "file": "...", "start": ..., "end": ...}`.
- `--auto-beat` scans supported media under `--media`. The beat-based generator derives clip durations from grouped music beats, uses the first media item as an intro, then builds entries from the remaining images and videos.
- Adding `--use-llm` selects the local Ollama `llama3` timeline generator instead. It uses beat durations as prompt context and saves the generated timeline under `output/`.

The renderer turns timeline entries into MoviePy clips, normalizes them to 1280x720 with a blurred fill background, applies Ken Burns motion to images, crossfades clips, adds the title/subtitle overlay and end card, and trims or loops the music to fit. Timeline creation is in `timeline/`; clip composition and visual treatments are in `renderer/`; media discovery, video repair, and filename helpers are in `utils/`.

## Setup and commands

The README setup uses a local virtual environment:

```bash
python3 -m venv dev
source dev/bin/activate
pip install -r requirements.txt
```

On macOS, the README also suggests `export DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib` when native library lookup requires it. Video validation/repair invokes the external `ffmpeg` executable. The `--use-llm` path additionally requires Ollama with the `llama3` model available locally.

Run a supplied timeline:

```bash
python cli.py --timeline timeline.json --music assets/musics/music.mp3 \
  --title="My First Automated Journey" --subtitle="Native Place: 19.01.2025"
```

Generate a timeline from detected beats:

```bash
python cli.py --auto-beat --media assets --music assets/musics/music.mp3 \
  --title="My First Automated Journey" --subtitle="Native Place: 19.01.2025"
```

Add `--use-llm` to the latter command to use Ollama. `--output` overrides the generated video path. Ensure the `output/` directory exists when using the beat-based generator or the default output path; the renderer and beat generator do not create it.

There is no configured build, lint, or unit-test runner. The repository's standalone beat-detection script can be run with:

```bash
python test_it.py
```

It analyzes `assets/musics/music.mp3` and prints sample beat-derived durations; it does not provide individually selectable test cases.

## Repository-specific conventions

- Timeline producers and the renderer share the JSON shape above. When changing timeline fields or clip types, update both generation/loading and rendering paths; manual timeline validation currently checks that each referenced file exists.
- The beat-based generator shuffles image entries and samples video segments while limiting reuse. Do not assume its output preserves the input ordering after the first intro item.
- Media discovery is recursive and deterministic (sorted paths); supported extensions are defined in `utils/media_loader.py` and split again by media kind in the timeline builder.
- Keep MoviePy calls compatible with the pinned MoviePy 2.2.1 API, which uses immutable-style `with_*` methods and `with_effects`.
- Renderer assets such as fonts and the end-card image are addressed by repository-relative paths, so preserve root-directory invocation or deliberately make path resolution independent of the working directory.
- Invalid videos may be re-encoded by `utils/video_normalizer.py` into a neighboring `_fixed.mp4` file; the source is not deleted.
