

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

Invalid keys or rules fail with a clear error. `--media FOLDER` still works and is the same input as the folder argument.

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
- **Per-file rules** (`whole`) apply in this order, later wins: `media-rules.json` (or `--rules` / `media_rules`) < `rules:` / `whole:` in the config layers < `--whole` flags. A `rules:` list in a higher config layer replaces, not extends, the one from a lower layer.
- `--preview` lowers resolution and fps unless you pass `--resolution` / `--fps` explicitly.

### Media rules (per-file instructions)

To play a video as one uncut shot, use `--whole clip1.mp4` (repeatable; a file name or glob), or put rules in a `media-rules.json` file in the media folder (found automatically), or pass `--rules PATH` / set `"media_rules"` in a config file. The same file can be reused for any media and extended with more options later:

```json
{
  "version": 1,
  "rules": [
    {"match": ["clip1.mp4", "day2/*.mp4"], "whole": true},
    {"match": "day2/clip9.mp4", "whole": false}
  ]
}
```

`match` is one pattern or a list. A pattern without `/` matches the file name anywhere; one with `/` matches the path from the media folder. Later rules override earlier ones, unknown options are rejected, and patterns that match nothing are reported. A whole video appears exactly once, spread across the music, and the clips after it re-sync to the beat grid. `whole` applies to videos only.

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
