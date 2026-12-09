"""Interactive CLI entry point."""
from __future__ import annotations

import curses
import sys
import threading
from typing import Optional

import numpy as np

from . import render
from .audio import AudioLoadError, load_audio, to_mono
from .dsp import BandMapper
from .presets import DEFAULT_CHOICE, PRESETS

N_FFT = 2048       # analysis window size
HOP = 512          # samples per audio callback / visual update


def _import_sounddevice():
    """Import sounddevice up front, so a missing PortAudio fails before any prompts."""
    try:
        import sounddevice as sd
    except Exception as e:
        print(f"sounddevice (PortAudio) is required for playback but failed to import: {e}")
        print("Install PortAudio first:")
        print("  Arch:          sudo pacman -S portaudio")
        print("  Debian/Ubuntu: sudo apt install libportaudio2")
        sys.exit(1)
    return sd


def validate_range(fmin: int, fmax: int, nyquist: int) -> tuple[int, int] | str:
    """Clamp fmax to Nyquist and check the range is usable.

    Returns (fmin, fmax) on success, or an error message string.
    """
    if fmin < 0:
        return "Min must be >= 0."
    if fmax <= fmin:
        return "Max must be greater than min."
    if fmin >= nyquist:
        return (f"Min must be below {nyquist} Hz, the highest frequency this file contains "
                "(half its sample rate).")
    return fmin, min(fmax, nyquist)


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
        path = raw.strip('"').strip("'")
        try:
            samples, sr = load_audio(path)
            channels = "stereo" if samples.shape[1] == 2 else "mono"
            print(f"  Loaded '{path}'  ({samples.shape[0] / sr:.1f}s @ {sr} Hz, {channels})\n")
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

            if choice in PRESETS:
                _, fmin, fmax = PRESETS[choice]
            elif choice == "c":
                try:
                    fmin = int(input("  Min Hz (>= 0): ").strip())
                    fmax = int(input(f"  Max Hz (<= {nyquist}, Nyquist for this file): ").strip())
                except ValueError:
                    print("  ! Please enter whole numbers.\n")
                    continue
            else:
                print("  ! Invalid choice.\n")
                continue
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.")
            sys.exit(0)

        result = validate_range(fmin, fmax, nyquist)
        if isinstance(result, str):
            print(f"  ! {result}\n")
            continue
        return result


def main() -> None:
    sd = _import_sounddevice()
    path, samples, sr = prompt_file_path()
    fmin, fmax = prompt_frequency_range(sr)

    analysis = to_mono(samples)  # mono copy for the FFT; playback keeps the channels
    n_samples = samples.shape[0]

    position = 0
    finished = threading.Event()

    # The audio callback publishes only the newest analysis window here. The
    # renderer reads it; older windows are simply overwritten, never queued.
    latest_lock = threading.Lock()
    latest: dict = {"frame": None, "seq": 0}

    def audio_callback(outdata, frames, time_info, status):
        nonlocal position
        start = position
        end = start + frames
        chunk = samples[start:end]
        outdata.fill(0)
        outdata[: chunk.shape[0]] = chunk  # (k, 1) broadcasts to both channels
        if chunk.shape[0] < frames:
            finished.set()
        position = end

        # The trailing N_FFT-sample window, ending at this callback's audio,
        # so what's drawn matches what's heard.
        stop = min(end, n_samples)
        window = analysis[max(0, stop - N_FFT):stop].copy()
        with latest_lock:
            latest["frame"] = window
            latest["seq"] += 1

    mapper: Optional[BandMapper] = None
    cache = {"seq": -1, "n_bands": -1, "mags": None}

    def get_frame(n_bands: int) -> Optional[np.ndarray]:
        nonlocal mapper
        with latest_lock:
            frame, seq = latest["frame"], latest["seq"]
        if frame is None:
            return None
        if seq == cache["seq"] and n_bands == cache["n_bands"]:
            return cache["mags"]  # nothing new since the last draw
        if mapper is None or mapper.n_bands != n_bands:
            mapper = BandMapper(N_FFT, sr, fmin, fmax, n_bands)
        cache.update(seq=seq, n_bands=n_bands, mags=mapper.magnitudes(frame))
        return cache["mags"]

    try:
        stream = sd.OutputStream(
            samplerate=sr,
            channels=2,
            callback=audio_callback,
            blocksize=HOP,
            dtype="float32",
        )
    except Exception as e:
        print(f"Could not open the audio output device: {e}")
        print("Check that an output device is available (python -c \"import sounddevice; "
              "print(sounddevice.query_devices())\"), and that it supports "
              f"{sr} Hz playback.")
        sys.exit(1)

    print("Starting playback + visualization... (press q to quit)\n")
    try:
        with stream:
            curses.wrapper(render.run, get_frame, finished.is_set, fmin, fmax, path)
    except KeyboardInterrupt:
        pass
    except sd.PortAudioError as e:
        print(f"Audio playback failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
