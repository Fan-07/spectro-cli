# term-spectrogram

A terminal-native, real-time audio spectrogram visualizer — inspired by
[Cava](https://github.com/karlstav/cava) and
[Cmatrix](https://github.com/abishekvashok/cmatrix). Point it at a local
audio (or video) file and it plays the file back while rendering a
live, color-graded frequency spectrum directly in your terminal using
Unicode block characters and a 256-color ANSI gradient.

```
 my_song.mp3  |  20 Hz - 16000 Hz  |  q to quit
                        ▂▃▅▇█▇▅▃▂▁
                    ▁▃▅▇█████████▇▅▃▁
                ▁▃▅▇███████████████████▇▅▃▁
            ▁▃▅▇█████████████████████████████▇▅▃▁
```

## Features

- **Interactive prompts** — no flags to memorize; run it and it asks
  what file to play and what frequency range to look at.
- **Recommended or custom frequency range** — pick a sensible preset
  or type your own min/max in Hz.
- **Real audio + video support** — native WAV/FLAC/OGG/AIFF via
  `libsndfile`, plus MP3/AAC/M4A/MP4/MKV/MOV/etc. via an `ffmpeg`
  fallback (audio track only, for video files).
- **Synced playback** — the FFT analysis runs inside the same audio
  callback that feeds your speakers, so what you see matches what you
  hear.
- **Log-frequency, dB-scaled bands** — spacing and amplitude scaling
  matches how humans actually perceive pitch and loudness.

## Project layout

```
term-spectrogram/
├── termspec/
│   ├── __init__.py
│   ├── __main__.py     # enables `python -m termspec`
│   ├── cli.py           # prompts + orchestration (playback <-> render)
│   ├── audio.py         # file loading/decoding (soundfile + ffmpeg fallback)
│   ├── dsp.py            # windowed FFT -> log-spaced band magnitudes
│   ├── render.py          # curses renderer (blocks + 256-color ANSI)
│   └── presets.py          # named frequency-range presets
├── requirements.txt
├── pyproject.toml
├── LICENSE
└── README.md
```

## Requirements

- Python 3.10+
- [`ffmpeg`](https://ffmpeg.org/) on your `PATH` — only needed for
  compressed formats (MP3, AAC, M4A) or video files. WAV/FLAC/OGG/AIFF
  work without it.
- A working audio output device, accessible via
  [PortAudio](http://www.portaudio.com/) (used by `sounddevice`).
  - macOS / Windows: works out of the box once the Python package is installed.
  - Linux: `sudo apt install libportaudio2` (Debian/Ubuntu) if you hit
    an import error for `sounddevice`.

## Setup

```bash
# 1. Clone (or, if you're starting from this scaffold, just cd in)
git clone <your-fork-or-remote-url> term-spectrogram
cd term-spectrogram

# 2. Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. (Optional) install as an editable package to get the `termspec` command
pip install -e .
```

### Initializing this as your own Git repo

If you're starting from this scaffold rather than an existing clone:

```bash
cd term-spectrogram
git init
git add .
git commit -m "Initial commit: terminal spectrogram tool"
git branch -M main
git remote add origin <your-empty-github-repo-url>
git push -u origin main
```

## Usage

```bash
# via the installed console script
termspec

# or directly, without installing
python -m termspec
```

You'll be walked through two prompts:

**1. File path**

```
File path: ~/Music/track.flac
```

Relative paths, `~`, and quoted paths (drag-and-drop into most
terminals wraps the path in quotes) all work.

**2. Frequency range**

```
Select a frequency range to visualize:
  1) Recommended - full-spectrum overview (20 Hz - 16 kHz)
  2) Full audible range (20 Hz - 20 kHz)
  3) Bass / sub focus (20 Hz - 250 Hz)
  4) Vocal / speech range (300 Hz - 3.4 kHz)
  5) Music mids (250 Hz - 4 kHz)
  c) Custom range

Choice [1]:
```

Pick a number, or `c` to type your own min/max in Hz (capped at the
file's Nyquist frequency, i.e. half its sample rate).

Playback then starts immediately alongside the visualization.
Press **`q`** (or **Esc**) at any time to stop and exit.

## How it works

1. `audio.py` loads the whole file into memory as mono float32 samples
   (transcoding via `ffmpeg` first if needed), so seeking/looping is
   trivial and the render loop never blocks on I/O.
2. `cli.py` opens a `sounddevice.OutputStream`. Its audio callback both
   writes the next chunk of samples to the output device **and**
   captures the trailing ~2048-sample window for analysis, pushing it
   onto a thread-safe queue — this is what keeps the visuals locked to
   the audio.
3. `dsp.py`'s `BandMapper` windows that chunk (Hann window), runs an
   FFT, and folds the linear FFT bins into N logarithmically-spaced
   frequency bands between your chosen min/max Hz, converting to dB
   and normalizing to `0..1`.
4. `render.py` draws one terminal column per band using Unicode block
   elements (`▁▂▃▄▅▆▇█`) for sub-cell-height precision, colored via a
   256-color ANSI gradient (blue → cyan → green → yellow → red) keyed
   to magnitude, redrawn via `curses` at ~60 fps.

## Extending it

- **More presets**: add entries to `PRESETS` in `presets.py`.
- **Different color themes**: edit `COLOR_RAMP` in `render.py` (any
  valid 256-color palette indices).
- **Braille-cell rendering** for higher horizontal density: swap the
  block-drawing loop in `render.py` for a Braille dot-matrix encoder
  (2×4 sub-pixels per cell) if you want Cava-style ultra-fine bars.
- **Looping/seeking**: `cli.py`'s playback position is just an index
  into the in-memory `samples` array — wrap it modulo `len(samples)`
  for looping, or wire up arrow keys in `render.py` to seek.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `sounddevice` import error | Install PortAudio (`libportaudio2` on Linux) |
| `ffmpeg failed to decode ...` / "ffmpeg wasn't found" | Install `ffmpeg` and ensure it's on `PATH` |
| Terminal shows garbled characters instead of blocks | Use a terminal + font with good Unicode block-element and 256-color support (iTerm2, Windows Terminal, most modern Linux terminals) |
| No sound but visualization runs | Check your system's default output device; `sounddevice.query_devices()` in a Python shell lists options |

## License

MIT — see [LICENSE](LICENSE).
