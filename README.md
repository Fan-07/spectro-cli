term-spectrogram (termspec)
A terminal-native, real-time audio spectrogram visualizer, inspired by Cava and Cmatrix. Point it at a local audio (or video) file and it plays the file back while rendering a live, color-graded frequency spectrum directly in your terminal using Unicode block characters and a 256-color ANSI gradient.

 my_song.mp3  |  20 Hz - 16000 Hz  |  q to quit
                        ▂▃▅▇█▇▅▃▂▁
                    ▁▃▅▇█████████▇▅▃▁
                ▁▃▅▇███████████████████▇▅▃▁
            ▁▃▅▇█████████████████████████████▇▅▃▁
Features
Interactive prompts, no flags to memorize. Run it and it asks what file to play and what frequency range to look at.
Recommended or custom frequency range: pick a sensible preset or type your own min/max in Hz.
Real audio + video support: native WAV/FLAC/OGG/AIFF via libsndfile, plus MP3/AAC/M4A/MP4/MKV/MOV/etc. via an ffmpeg fallback (audio track only, for video files).
Synced playback: the audio callback that feeds your speakers also hands the newest audio window to the renderer, so what you see matches what you hear. Stereo files play in stereo.
Log-frequency, dB-scaled bands: spacing and amplitude scaling matches how humans actually perceive pitch and loudness.
Project layout
term-spectrogram/
├── termspec/
│   ├── __init__.py
│   ├── __main__.py     # enables `python -m termspec`
│   ├── cli.py           # prompts + orchestration (playback <-> render)
│   ├── audio.py         # file loading/decoding (soundfile + ffmpeg fallback)
│   ├── dsp.py            # windowed FFT -> log-spaced band magnitudes
│   ├── render.py          # curses renderer (blocks + 256-color ANSI)
│   └── presets.py          # named frequency-range presets
├── tests/                  # unit tests (python -m unittest)
├── requirements.txt
├── pyproject.toml
├── LICENSE
└── README.md
Requirements
Python 3.10+
ffmpeg on your PATH, only needed for compressed formats (MP3, AAC, M4A) or video files. WAV/FLAC/OGG/AIFF work without it.
A working audio output device, accessible via PortAudio (used by sounddevice).
macOS / Windows: works out of the box once the Python package is installed.
Linux: install the portaudio package from your distro before installing the Python requirements, or sounddevice will fail to import. On Arch: sudo pacman -S portaudio. On Debian/Ubuntu: sudo apt install libportaudio2.
Quick install from GitHub
After installing the system dependencies below, this is all you need:

bash
pip install "git+https://github.com/Fan-07/spectro-cli.git"
termspec

Then continue to Usage below. The steps that follow are the full setup with a virtual environment, which is recommended.

Setup
bash
# 1. Install system dependencies first
# Arch:
sudo pacman -S python python-pip ffmpeg portaudio
# Debian/Ubuntu:
sudo apt install python3 python3-pip python3-venv ffmpeg libportaudio2

# 2. Clone the repo
git clone https://github.com/Fan-07/spectro-cli.git term-spectrogram
cd term-spectrogram

# 3. Create a virtual environment
python -m venv .venv

# 4. Activate it. The command depends on your shell:
source .venv/bin/activate           # bash / zsh
source .venv/bin/activate.fish      # fish
source .venv/bin/activate.csh       # csh / tcsh
# Your prompt should show a (.venv) prefix once this worked.

# 5. Install the package and its dependencies, so the `termspec` command is available
pip install -e .

If step 5 fails with an "externally-managed-environment" error (PEP 668), it means the virtual environment was not actually activated and pip fell back to your system Python. Go back to step 4, run which python afterward, and confirm it points somewhere inside .venv/bin/python before continuing. Do not use --break-system-packages to work around this. It installs into your system Python instead of fixing the real problem.

Usage

Every new terminal session needs the virtual environment reactivated before termspec will work. It does not persist across sessions.

bash
cd term-spectrogram
source .venv/bin/activate           # or activate.fish, see above
termspec

If you skipped pip install -e ., run it as a module instead:

bash
python -m termspec

You'll be walked through two prompts:

1. File path

File path: ~/Music/track.flac

Relative paths, ~, and quoted paths (drag-and-drop into most terminals wraps the path in quotes) all work. If you're not sure of a file's exact path, either drag it from your file manager into the terminal window, or find it first with:

bash
find ~ -iname "*.mp3"

(swap *.mp3 for *.wav, *.flac, etc.)

2. Frequency range

Select a frequency range to visualize:
  1) Recommended - full-spectrum overview (20 Hz - 16 kHz)
  2) Full audible range (20 Hz - 20 kHz)
  3) Bass / sub focus (20 Hz - 250 Hz)
  4) Vocal / speech range (300 Hz - 3.4 kHz)
  5) Music mids (250 Hz - 4 kHz)
  c) Custom range

Choice [1]:

Pick a number, or c to type your own min/max in Hz (capped at the file's Nyquist frequency, i.e. half its sample rate).

Playback then starts immediately alongside the visualization. Press q (or Esc) at any time to stop and exit.

Optional: a one-word shortcut

If you use fish and want to skip the cd/activate/run steps each time, add a function to ~/.config/fish/config.fish:

fish
function spectro
    cd ~/path/to/term-spectrogram
    source .venv/bin/activate.fish
    termspec
end

Reload with source ~/.config/fish/config.fish (or open a new terminal), then just type spectro from anywhere. For bash/zsh, add the equivalent as a function in ~/.bashrc or ~/.zshrc, using source .venv/bin/activate instead.

How it works
audio.py loads the whole file into memory as float32 samples (transcoding via ffmpeg first if needed), so seeking/looping is trivial and the render loop never blocks on I/O. Mono and stereo are kept as-is; surround (more than 2 channels) is downmixed to mono.
cli.py opens a sounddevice.OutputStream. Its audio callback writes the next chunk of samples to the output device and stores the trailing ~2048-sample window (from a mono mix) in a single "latest frame" slot. The renderer always reads the newest window, so the visuals stay locked to the audio even if drawing falls behind.
dsp.py's BandMapper windows that chunk (Hann window), runs an FFT, and folds the linear FFT bins into N logarithmically-spaced frequency bands between your chosen min/max Hz, converting to dB relative to full scale (a full-volume sine reads 0 dB) and mapping -80..0 dB onto 0..1. The FFT only runs when a new audio window has arrived.
render.py draws one terminal column per band using Unicode block elements (▁▂▃▄▅▆▇█) for sub-cell-height precision, colored via a 256-color ANSI gradient (blue to cyan to green to yellow to red) keyed to magnitude, redrawn via curses at roughly 60 fps. Terminals with only 8 colors get a simpler 5-step gradient.
Extending it
More presets: add entries to PRESETS in presets.py.
Different color themes: edit COLOR_RAMP in render.py (any valid 256-color palette indices).
Braille-cell rendering for higher horizontal density: swap the block-drawing loop in render.py for a Braille dot-matrix encoder (2x4 sub-pixels per cell) if you want Cava-style ultra-fine bars.
Looping/seeking: cli.py's playback position is just an index into the in-memory samples array. Wrap it modulo len(samples) for looping, or wire up arrow keys in render.py to seek.
Running the tests

bash
python -m unittest discover -s tests -t .

Troubleshooting
Symptom	Fix
sounddevice import error	Install PortAudio at the OS level first (portaudio on Arch, libportaudio2 on Debian/Ubuntu), then reinstall Python requirements
fish: Unknown command: termspec or No module named termspec	The virtual environment isn't activated in this terminal. Run source .venv/bin/activate.fish (fish) or source .venv/bin/activate (bash/zsh) from inside the project folder, then try again
error: externally-managed-environment during pip install	Same root cause as above: the venv wasn't active, so pip tried to touch your system Python. Activate the venv first; do not pass --break-system-packages
cd: The directory '...' does not exist	You're not in the right parent folder. Use find ~ -iname "term-spectrogram" -type d (or your renamed folder name) to locate it, or use the full path
ffmpeg failed to decode ... / "ffmpeg wasn't found"	Install ffmpeg and ensure it's on PATH
Terminal shows garbled characters instead of blocks	Use a terminal and font with good Unicode block-element and 256-color support (iTerm2, Windows Terminal, most modern Linux terminals)
No sound but visualization runs	Check your system's default output device; sounddevice.query_devices() in a Python shell lists options