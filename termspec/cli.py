"""Interactive CLI entry point.

Flow:
  1. Prompt for an audio/video file path, load it.
  2. Prompt for a frequency range (recommended preset or custom min/max).
  3. Start audio playback; the playback callback also performs the FFT
     analysis for whatever's currently playing, and hands magnitude
     frames to the curses renderer so the visualization stays in sync
     with what's audibly playing.
"""
from __future__ import annotations

import curses
import queue
import sys
import threading
from typing import Optional

import numpy as np

from . import render
from .audio import AudioLoadError, load_audio
from .dsp import BandMapper
from .presets import DEFAULT_CHOICE, PRESETS

N_FFT = 2048       # analysis window size
HOP = 512          # samples per audio callback / visual update


def prompt_file_path() -> tuple[str, np.ndarray, int]:
    print("=== term-spectrogram ===")
    print("Enter the path to an audio or video file (video's audio track will be used).\n")
    while True:
        try:
            raw = input("File path: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.")
            sys.exit(0)

        if not raw:
            continue
        path = raw.strip().strip('"').strip("'")
        try:
            samples, sr = load_audio(path)
            print(f"  Loaded '{path}'  ({len(samples) / sr:.1f}s @ {sr} Hz)\n")
            return path, samples, sr
        except AudioLoadError as e:
            print(f"  ! {e}\n")
        except Exception as e:  # pragma: no cover - defensive
            print(f"  ! Could not load file: {e}\n")


def prompt_frequency_range(sr: int) -> tuple[int, int]:
    nyquist = sr // 2
    print("Select a frequency range to visualize:")
    for key, (label, _, _) in PRESETS.items():
        print(f"  {key}) {label}")
    print("  c) Custom range\n")

    while True:
        try:
            choice = input(f"Choice [{DEFAULT_CHOICE}]: ").strip().lower() or DEFAULT_CHOICE
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.")
            sys.exit(0)

        if choice in PRESETS:
            _, fmin, fmax = PRESETS[choice]
            return fmin, min(fmax, nyquist)

        if choice == "c":
            try:
                fmin = int(input(f"  Min Hz (>= 0): ").strip())
                fmax = int(input(f"  Max Hz (<= {nyquist}, Nyquist for this file): ").strip())
            except ValueError:
                print("  ! Please enter whole numbers.\n")
                continue
            if fmin < 0 or fmax <= fmin:
                print("  ! Max must be greater than min, and min must be >= 0.\n")
                continue
            return fmin, min(fmax, nyquist)

        print("  ! Invalid choice.\n")


def main() -> None:
    path, samples, sr = prompt_file_path()
    fmin, fmax = prompt_frequency_range(sr)

    try:
        import sounddevice as sd
    except Exception as e:
        print(f"sounddevice (PortAudio) is required for playback but failed to import: {e}")
        print("On Linux you may need: sudo apt install libportaudio2")
        sys.exit(1)

    mapper_cache: dict[int, BandMapper] = {}
    frame_queue: "queue.Queue[np.ndarray]" = queue.Queue(maxsize=4)
    position = 0
    finished = threading.Event()
    lock = threading.Lock()

    def get_mapper(n_bands: int) -> BandMapper:
        mapper = mapper_cache.get(n_bands)
        if mapper is None:
            mapper = BandMapper(N_FFT, sr, fmin, fmax, n_bands)
            mapper_cache[n_bands] = mapper
        return mapper

    def audio_callback(outdata, frames, time_info, status):
        nonlocal position
        with lock:
            start = position
            end = start + frames
            chunk = samples[start:end]
            if chunk.shape[0] < frames:
                chunk = np.pad(chunk, (0, frames - chunk.shape[0]))
                finished.set()
            position = end

        outdata[:, 0] = chunk
        if outdata.shape[1] > 1:
            outdata[:, 1] = chunk

        # Hand the trailing N_FFT-sample window (ending at this callback's
        # audio) to the renderer so what's drawn matches what's heard.
        analysis_start = max(0, end - N_FFT)
        analysis_frame = samples[analysis_start:end]
        try:
            frame_queue.put_nowait(analysis_frame.copy())
        except queue.Full:
            pass

    stream = sd.OutputStream(
        samplerate=sr,
        channels=2,
        callback=audio_callback,
        blocksize=HOP,
        dtype="float32",
    )

    latest_raw: dict[str, Optional[np.ndarray]] = {"frame": None}

    def get_frame(n_bands: int) -> Optional[np.ndarray]:
        mapper = get_mapper(n_bands)
        try:
            while True:  # drain the queue, keep only the newest frame
                latest_raw["frame"] = frame_queue.get_nowait()
        except queue.Empty:
            pass
        if latest_raw["frame"] is None:
            return None
        return mapper.magnitudes(latest_raw["frame"])

    def is_finished() -> bool:
        return finished.is_set()

    print("Starting playback + visualization... (press q to quit)\n")
    try:
        with stream:
            curses.wrapper(render.run, get_frame, is_finished, fmin, fmax, path)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
