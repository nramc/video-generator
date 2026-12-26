# Repository guide

## Project overview

This repository is a local Python CLI that assembles images and video clips into a music-backed video. Run commands from the repository root: timeline entries and visual assets use paths relative to the current working directory.

`cli.py` loads `video-generator.json`, merges an optional project config, applies command-line overrides, and calls `renderer.renderer.render_video`. The repository config provides the sample music, output settings, beat-based timeline mode, and default visual preset. The renderer presets are centralized in `renderer/styles.py`; during automatic generation, an empty title is derived from the media folder name.

- A supplied `--timeline` JSON file is loaded and takes precedence over automatic generation. Entries use `{"type": "image", "file": "...", "duration": ...}` or `{"type": "video", "file": "...", "start": ..., "end": ...}`.
- Automatic generation requires `--media`; it scans supported files, curates them (`utils/media_curator.py`: drops blurry and near-duplicate images, never videos, and prints each drop with its reason; `--no-curate` or `"curate": false` disables it), and uses the configured timeline mode. Image order comes from `--order` / `media_order`: `shuffle` (default), `date` (EXIF capture time, file mtime fallback) or `scene` (visually similar images chained together); only `shuffle` lets the beat generator randomize images. `--auto-beat` explicitly selects it. The beat-based generator derives clip durations from grouped music beats, uses the first media item as an intro, then builds entries from the remaining images and videos.

The renderer turns timeline entries into MoviePy clips, normalizes them to the configured resolution with a blurred fill background, applies Ken Burns motion to images (zooming toward a locally detected face or salient region, via `utils/focus_detector.py`; no image leaves the machine), crossfades clips, adds the title/subtitle overlay and end card, and trims or loops the music to fit. Timeline creation is in `timeline/`; clip composition and visual treatments are in `renderer/`; configuration loading, media discovery, video repair, and filename helpers are in `utils/`.

Select one of the `cinematic`, `postcard`, `retro-film`, or `beat-pop` presets through the config `style` value or the `--style` CLI override. Keep the preset definitions centralized rather than adding style-specific branches across renderer functions.

## Setup and commands

The README setup uses a local virtual environment:

```bash
python3 -m venv dev
source dev/bin/activate
pip install -r requirements.txt
```

On macOS, the README also suggests `export DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib` when native library lookup requires it. Video validation/repair invokes the external `ffmpeg` executable.

Run a supplied timeline:

```bash
python cli.py --timeline timeline.json
```

Generate a video with the repository defaults:

```bash
python cli.py --media assets
```

`--preview` renders a fast draft: resolution capped at 640 wide (aspect ratio kept), at most 12 fps, `ultrafast` encoding, sources decoded at reduced size, and a `preview_<timestamp>.mp4` output name. Explicit `--resolution`/`--fps` still win. Use `--config PATH` to layer project settings over `video-generator.json`; only keys present in that file override the repository defaults. Explicit CLI flags override both config files for that run. Config paths are relative to their own config file; command-line paths are relative to the current working directory. `--music`, `--title`, `--subtitle`, `--output`, `--output-dir`, `--resolution WIDTHxHEIGHT`, and `--fps` can be overridden independently. The output directory is created automatically.

`--auto-beat` explicitly selects beat-based generation. The manual `--timeline` option remains available without a media folder.

There is no configured build or lint command. Run the focused config and CLI tests with:

```bash
dev/bin/python -m unittest -v test_config test_cli test_styles test_focus test_media_curator test_renderer test_video_highlights test_media_rules test_whole_video test_audio test_beat_detector
```

Run one test with:

```bash
dev/bin/python -m unittest -v test_config.LoadConfigTests.test_invalid_resolution_is_rejected
```

The standalone beat-detection script can also be run with:

```bash
python test_it.py
```

It analyzes `resources/music/music.mp3` and prints sample beat-derived durations.

## Repository-specific conventions

- Timeline producers and the renderer share the JSON shape above. When changing timeline fields or clip types, update both generation/loading and rendering paths; manual timeline validation currently checks that each referenced file exists.
- Per-file instructions come from media rules (`utils/media_rules.py`): `rules` / `whole` in config files (normally the folder's `.vgen.yml`), plus the `--whole PATTERN` shortcut (applied last, so it wins). Options are registered in `SUPPORTED_OPTIONS`; `whole` and `keep_audio`. `whole` makes the beat generator place the video uncut exactly once (spread across the music, with later clips re-synced to the beat grid) and skip highlight scoring for it; `keep_audio` makes the generator tag that video's entries with `"keep_audio": true` (`--keep-audio PATTERN` is the flag shortcut).
- Folder-as-project: `cli.py FOLDER` (same as `--media`) loads `FOLDER/.vgen.yml` (`utils/config.py`, YAML via PyYAML) as the last config layer before CLI flags, and uses an audio file directly in the folder as music unless a config layer sets `music` in the folder's `.vgen.yml`. Config files may be JSON or YAML; `whole` is merged into `rules` while reading.
- The beat-based generator shuffles image entries and limits video reuse; video segments are chosen by a deterministic highlight scorer (`timeline/video_highlights.py`: frame-difference motion, sharpness and audio energy sampled every 0.5 s, best window with least overlap on reuse; `--no-highlights` / `"video_highlights": false` restores random sampling), while which video is used for a beat is still random. Do not assume its output preserves the input ordering after the first intro item.
- Media discovery is recursive and deterministic (sorted paths); supported extensions are defined in `utils/media_loader.py` and split again by media kind in the timeline builder.
- Keep MoviePy calls compatible with the pinned MoviePy 2.2.1 API, which uses immutable-style `with_*` methods and `with_effects`.
- App-owned files live in `resources/` (`resources/fonts`, `resources/branding/` for the end card) and are resolved relative to the code, not the working directory. `assets/` holds only sample user media (images, videos, music) for testing; keep app-owned files out of it, because media discovery scans folders recursively and anything there would appear in the video.
- Invalid videos may be re-encoded by `utils/video_normalizer.py` into a neighboring `_fixed.mp4` file; the source is not deleted.
- Media placement: the rule option `position: intro|middle|outro` (shortcuts `intro:`/`middle:`/`outro:` in config via `RULE_SHORTCUTS` in `utils/config.py`; `--intro/--middle/--outro`) is resolved by `resolve_media_flags` into a `positions` {file: position} map passed to the generator. `timeline/positions.py` `plan_positions` maps pinned groups to beat indices (intro at 0, outro ending on the last beat, middle centred; whole videos span `beats_covering` beats; what does not fit is returned and used as normal media). `build_timeline` removes pinned media from the normal pools and emits it through `place_pinned` when the loop reaches its index; leftover pinned media is appended after the loop so an outro stays last. A pinned intro replaces the default first-file intro.
- Seeding (`seed` config key, `--seed`): all generator randomness goes through one `random.Random(seed)` created in `generate_timeline_using_beats` and passed as `rng` into `build_timeline` and its helpers (`should_use_video`, `select_video_file`, `select_video_segment`; they default to the `random` module for direct callers). `cli.py` picks and prints a seed when none is configured; keep new random choices on `rng`, never the global `random`.
- Pacing (`pacing: {mode, downbeats, bar_beats}`, `--pacing`; config merged per key like `audio`) lives in `timeline/pacing.py` and is applied by `analyze_music`: `energy` mode measures per-beat RMS (`beat_energies`), classifies each bar into loud/normal/quiet terciles of the track's own range (`bar_levels`; flat tracks stay normal) and `plan_cuts` makes clips half a bar / one bar / two bars long, always finishing a bar so cuts stay on bar lines; `fixed` is one clip per bar. `downbeats` picks the bar phase from low-frequency onset strength (`downbeat_phase`, falls back to 0) and snaps the music start to the first downbeat after `audio.start`; `audio.start: 0` keeps the legacy beat-0 grid. `analyze_music(pacing=None)` is the legacy fixed 4-beat grid; `find_music_start` takes the same pacing so `--timeline` runs stay in sync.
- Music start (`audio.start`, `--music-start`) is resolved by `analyze_music` in `timeline/beat_detector.py`: `"auto"` skips leading silence (below -40 dB), a number skips that many seconds, and the music then starts on the next detected beat, with clip durations computed from that beat so cuts land on beats; `0` is the legacy behaviour. The offset is returned to `cli.py` and passed to `render_video(music_start=...)`; `--timeline` runs recompute it with `find_music_start`. Music handling is `get_audio_clip` in `renderer/renderer.py`: trim, or loop with a 1s crossfade (`loop_with_crossfade`), then fade-in/out from the `audio` config (`fade_in`, `fade_out`; defaults 0.5s/2s, merged per key across config layers; `--fade-in`/`--fade-out` override). The renderer takes `clip.audio` of `keep_audio` entries before the visual effects (which drop it), places it at the clip's start (`place_clip_audio`), and ducks the music with `renderer/audio_mix.py` (`audio.duck`, default 0.2, 0.5s smoothstep ramps); all other clip audio is dropped. Each kept clip sound is gain-matched (static gain via `pyloudnorm`, `measure_loudness`/`gain_to_target` in `renderer/audio_mix.py`: boost cap 20 dB, peak ceiling 0.8) to the music's loudness, or to `audio.loudness` when set (which also normalizes the music).
