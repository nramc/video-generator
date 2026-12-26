

### Installation

1. Setup Virtual Environment
   ```bash
   python3 -m venv dev 
   ```
2. Install required dependencies
   ```bash
      source dev/bin/activate
      pip install -r requirements.txt
      export DYLD_FALLBACK_LIBRARY_PATH="/opt/homebrew/opt/zlib/lib:/usr/lib:/opt/homebrew/lib"
   ```
3. Run Application
    ```bash
      # Folder as project: drop in a folder, get a video (optional .vgen.yml inside overrides settings)
      python cli.py path/to/trip

      # Use the repository defaults and generate from a media folder
      python cli.py --media assets

      # Choose a visual style for this video
      python cli.py --media assets --style retro-film

      # Override only the music for this run
      python cli.py --media assets --music path/to/music.mp3

      # Use a project config layered over video-generator.json
      python cli.py --config projects/trip.json --media path/to/trip

      # Use a manually prepared timeline
      python cli.py --timeline timeline.json --music resources/music/music.mp3 --title='My First Automated Journey' --subtitle='Native Place: 19.01.2025'

      python cli.py --auto-beat --music resources/music/music.mp3 --media assets --title='My First Automated Journey' --subtitle='Native Place: 19.01.2025'

      # Same, but play clip1.mp4 as one uncut shot
      python cli.py --auto-beat --music resources/music/music.mp3 --media assets --whole clip1.mp4 --title='My First Automated Journey' --subtitle='Native Place: 19.01.2025'
    ```

The default `video-generator.json` supplies the music, title/subtitle defaults, output directory, resolution, frame rate, timeline mode, and visual style. An empty title is derived from the media folder name during automatic generation. A project config overrides only the settings it contains; command-line options override config values for that run. For example, `projects/trip.json` can contain `{"title": "Trip", "resolution": [1920, 1080], "style": "postcard"}` and inherit the default music. Paths in a config are relative to that config file, while paths passed on the command line are relative to the current working directory. Use `--resolution WIDTHxHEIGHT`, `--fps`, and `--style` to override output settings.

Add `--preview` for a fast low-resolution draft (640 px wide, 12 fps), e.g. `python cli.py --media assets --preview`. It writes `preview_<timestamp>.mp4`; run again without `--preview` for the final render.

Video segments are picked by a local highlight scorer (motion, sharpness and audio energy) instead of at random, and each video entry in the saved timeline records its `highlight_score`. Use `--no-highlights` (or `"video_highlights": false`) for random sampling.

### Folder as project

`python cli.py path/to/trip` is all you need: the folder is the media folder, its name becomes the title, and an audio file placed directly in the folder (`.mp3`, `.wav`, `.m4a`, `.flac`, `.aac`, `.ogg`; first by name if several) is used as the music. Otherwise the repository default music applies. Put a `.vgen.yml` in the folder to override anything; it accepts the same keys as a config file, plus a `whole` shortcut:

```yaml
title: Goa Trip
subtitle: Summer 2026
style: postcard
music: songs/theme.mp3      # relative to this file
media_order: date
whole: [clip1.mp4]          # shortcut for a rule with whole: true
rules:
  - match: day2/*.mp4
    whole: true
```

A fully commented example with every property is in [`examples/.vgen.yml`](examples/.vgen.yml); copy it into your folder as `.vgen.yml` and keep only the lines you need.

Invalid keys or rules fail with a clear error. `--media FOLDER` still works and is the same input as the folder argument.

#### Keeping a video's own sound (ducking)

Videos are silent by default: only the music plays. To hear a clip's own sound (voices, ambience), mark it `keep_audio`. The music then lowers to 20% while the clip plays, with a smooth 0.5s ramp before and after, and the clip's sound plays at its own volume. It combines with `whole`, and also works on its own for the clip segments the generator picks.

```yaml
rules:
  - match: speech.mp4
    whole: true
    keep_audio: true
audio:
  duck: 0.2        # music volume while a clip's sound plays: 0 (silent) to 1 (unchanged)
```

```bash
python cli.py path/to/trip --whole speech.mp4 --keep-audio speech.mp4
```

A video without an audio track prints a warning and plays silently.

**Volume matching:** each kept clip sound is measured (integrated loudness, LUFS) and given a fixed gain so it plays about as loud as your music; the music itself is not touched. The boost is capped at 20 dB so a nearly silent recording isn't turned into hiss, and a clip is never raised so far that its peak would clip (about -2 dBFS). The console shows each adjustment, e.g. `🔊 speech.mp4: -31.0 -> -12.5 LUFS (music -12.5)`. To also set an absolute loudness for the music, use `audio.loudness`:

```yaml
audio:
  loudness: -16    # target LUFS for the music (and clip sounds follow it); omit or null = leave the music as is
```

#### Music start point

By default (`audio.start: auto`) the music skips any silence at the start of the track and begins on its first beat, so the first image lands on a beat and every cut stays on the beat grid. Without this, cuts drift away from the beats by however long the track's lead-in is (about 1s on the sample track).

```yaml
audio:
  start: auto    # skip leading silence, start on the next beat (default)
  # start: 12.5  # skip the first 12.5s (e.g. a quiet intro), then start on the next beat
  # start: 0     # play the track from its very beginning, no beat snapping
```

```bash
python cli.py path/to/trip --music-start 12.5
```

With `--timeline`, the same setting is applied (the music is re-analysed), so replaying a saved generated timeline stays in sync; use `--music-start 0` for a hand-written timeline that expects the track from its beginning.

#### Pacing: bars and music energy

Clips are cut on the music's bar lines, and their length follows the music's energy (`pacing.mode: energy`, the default):

- **Loud parts** (drops, choruses) get fast clips: half a bar.
- **Normal parts** get one bar per clip.
- **Quiet parts** (intros, breaks) get slow clips: two bars.

Energy is measured relative to the track itself (loudest third, middle third, quietest third of its bars), so it works for any song; a track with an even volume simply gets one clip per bar. A short clip always finishes its bar, so every slower clip starts on a bar line.

With `pacing.downbeats: true` (default) the video also starts on the first *downbeat* (the strong first beat of a bar, found from the bass/kick attack) after the leading silence, so the intro image lands on the "one". If the track has no clear accent, the first beat is used.

```yaml
pacing:
  mode: energy      # energy (default) | fixed = one clip per bar
  downbeats: true   # start on a bar line, not just any beat
  bar_beats: 4      # beats per bar (2-8); use 3 for waltz-like tracks
```

```bash
python cli.py path/to/trip --pacing fixed
```

The console reports the result, e.g. `Pacing follows the music's energy: 28 fast, 13 normal, 7 slow clips`. With `audio.start: 0` the track is used from its beginning and downbeat snapping is skipped.

#### Repeatable videos (seed)

Image order, video choice and clip segments involve random choices. Every run prints its seed:

```
🎲 Seed: 1830274655 (use --seed 1830274655 to repeat this video)
```

Run again with `--seed 1830274655` (or `seed: 1830274655` in `.vgen.yml`) and the same media folder, music and settings give the same selection, order and cuts. Without a seed, each run is a new random variation, so you can re-run until you like one and then lock it in with its seed. Changing the media files, music or any setting changes the result, even with the same seed. A saved timeline (`--timeline`) always replays exactly.

#### Audio fades

The music fades in over 0.5s and fades out over the last 2s of the video (the end card). Music shorter than the video loops with a 1s crossfade at each loop point instead of a hard cut. Change it in `.vgen.yml` or with flags (`0` turns a fade off); the two values are independent:

```yaml
audio:
  fade_in: 0.5
  fade_out: 3
```

```bash
python cli.py path/to/trip --fade-out 4 --fade-in 0
```

#### Precedence

Each setting (`title`, `style`, `fps`, `resolution`, `music`, …) takes the value from the **highest** source below that defines it. Settings a source doesn't mention fall through to the next one.

| Priority | Source | Scope |
|---|---|---|
| 1 (wins) | Command-line flags (`--title`, `--style`, `--fps`, …) | This run only |
| 2 | `.vgen.yml` in the project folder | That folder |
| 3 | `--config PATH` file (JSON or YAML) | A reusable file you choose |
| 4 | `video-generator.json` in the repo | Tool-wide defaults |
| 5 | Built-in defaults | Anything still unset |

Special cases:
- **Music:** flag `--music` > `music:` in `.vgen.yml` > an audio file directly in the project folder > `music` from `--config` / `video-generator.json` (default: `resources/music/music.mp3`).
- **Title:** flag > `.vgen.yml` / config `title` > the folder name.
- **Paths** in a config file are relative to that file; paths on the command line are relative to the current directory.
- **Per-file rules** (`whole`) apply in this order, later wins: `rules:` / `whole:` from the config layers (lowest to highest) < `--whole` flags. A `rules:` list in a higher config layer replaces, not extends, the one from a lower layer.
- `--preview` lowers resolution and fps unless you pass `--resolution` / `--fps` explicitly.

### Media rules (per-file instructions)

To play a video as one uncut shot, use `--whole clip1.mp4` (repeatable; a file name or glob) or add rules to the folder's `.vgen.yml`:

```yaml
rules:
  - match: [clip1.mp4, day2/*.mp4]
    whole: true
  - match: day2/clip9.mp4
    whole: false
```

`match` is one pattern or a list. A pattern without `/` matches the file name anywhere; one with `/` matches the path from the media folder. Later rules override earlier ones, unknown options are rejected, and patterns that match nothing are reported. A whole video appears exactly once, spread across the music, and the clips after it re-sync to the beat grid. `whole` applies to videos only.

#### Placing media: intro, middle, outro

By default the first media file opens the video and everything else is spread across the music. To choose where specific files go, use the shortcuts in `.vgen.yml` (images or videos; a file name, glob, or list):

```yaml
intro: cover.jpg          # first clip of the video
middle: drone*.mov        # centred in the middle of the music
outro: [family.jpg, bye.mp4]   # ends the video (the end card follows)
```

The same is available as flags (`--intro`, `--middle`, `--outro`, repeatable) or as a rule option, `position: intro|middle|outro`, for a pattern with other options (`- match: bye.mp4`, `position: outro`, `whole: true`).

- Several files in one position are shown in folder order, back to back.
- A pinned file is used only at its position, never picked again for the normal fill. Pinned videos use their best moment (or play whole with `whole`), and a whole video as outro ends exactly at the last beat.
- The intro starts at the first beat, the outro ends at the last, and the middle block is centred in the music.
- If the music is too short for all pinned files, the ones that do not fit are reported and used like normal media. A pinned `intro` replaces the default "first file opens the video" behaviour.
- Pinned files are still subject to curation: a blurry pinned image is dropped unless you use `--no-curate`.

Before generating, images are curated locally: blurry shots and near-duplicates (the sharpest of each group is kept) are dropped and reported, and videos are untouched. Use `--no-curate` (or `"curate": false`) to keep everything. `--order date|scene` (or `"media_order"`) arranges images by EXIF capture time or by visual similarity instead of shuffling; the default is `shuffle`.

Available styles distinguish themselves through color, framing, motion, and transitions rather than decorative frame overlays: `cinematic` uses a blurred fill and slow crossfades; `postcard` uses a warm matte and softer movement; `retro-film` applies a restrained warm grade; `beat-pop` uses stronger movement, saturation, and hard cuts. The opening title/subtitle uses a style-colored translucent gradient panel with a clear accent border and wrapped text. For example, `python cli.py --media assets --style retro-film` selects the Retro Film look for one run.

Run the focused config and CLI tests with:

```bash
dev/bin/python -m unittest -v test_config test_cli test_styles
```

Run an individual test with:

```bash
dev/bin/python -m unittest -v test_config.LoadConfigTests.test_invalid_resolution_is_rejected
```
