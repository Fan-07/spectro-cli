from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

NATIVE_EXTS = {".wav", ".flac", ".ogg", ".oga", ".aiff", ".aif"}
TRANSCODE_EXTS = {
    ".mp3", ".m4a", ".aac", ".wma", ".opus",
    ".mp4", ".mkv", ".mov", ".webm", ".avi", ".flv",
}


class AudioLoadError(RuntimeError):
    """Raised when a file can't be loaded/decoded into samples."""


def _transcode_to_wav(path: Path) -> Path:
    if shutil.which("ffmpeg") is None:
        raise AudioLoadError(
            f"'{path.suffix}' files need ffmpeg for decoding, but ffmpeg wasn't found on PATH.\n"
            "    Install it first, e.g.:\n"
            "      macOS:   brew install ffmpeg\n"
            "      Ubuntu:  sudo apt install ffmpeg\n"
            "      Windows: winget install ffmpeg"
        )
    fd, name = tempfile.mkstemp(suffix=".wav", prefix="termspec_")
    os.close(fd)  # ffmpeg writes the file itself; don't leak the descriptor
    tmp_path = Path(name)
    cmd = [
        "ffmpeg", "-y", "-i", str(path),
        "-vn",          # drop any video stream
        "-ac", "2",     # downmix/upmix to stereo for consistency
        "-f", "wav", str(tmp_path),
    ]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        tmp_path.unlink(missing_ok=True)
        stderr_tail = result.stderr.decode(errors="ignore")[-600:]
        raise AudioLoadError(f"ffmpeg failed to decode '{path.name}':\n{stderr_tail}")
    return tmp_path


def to_playback_channels(data: np.ndarray) -> np.ndarray:
    """Return float32 samples shaped (n, 1) or (n, 2).

    Mono and stereo are kept as they are. Anything with more than two
    channels (e.g. 5.1) is downmixed to mono, since taking just the first
    two channels would drop the centre (dialogue) channel.
    """
    if data.ndim == 1:
        data = data[:, np.newaxis]
    if data.shape[1] > 2:
        data = data.mean(axis=1, keepdims=True)
    return np.ascontiguousarray(data, dtype=np.float32)


def to_mono(data: np.ndarray) -> np.ndarray:
    if data.ndim == 1:
        return data.astype(np.float32)
    return data.mean(axis=1).astype(np.float32)


def load_audio(path: str) -> tuple[np.ndarray, int]:
    """Load a file into memory.

    Returns (samples, sample_rate) where samples is float32 shaped (n, 1)
    or (n, 2), ready for playback.
    """
    p = Path(path).expanduser().resolve()
    if not p.exists():
        raise AudioLoadError(f"No such file: {p}")
    if not p.is_file():
        raise AudioLoadError(f"Not a file: {p}")

    ext = p.suffix.lower()
    tmp_file: Path | None = None
    read_path = p

    if ext in TRANSCODE_EXTS:
        tmp_file = _transcode_to_wav(p)
        read_path = tmp_file
    elif ext not in NATIVE_EXTS:
        # Unrecognized extension: try libsndfile directly first, and
        # only fall back to an ffmpeg transcode if that fails.
        try:
            data, sr = sf.read(str(p), dtype="float32", always_2d=True)
        except Exception as native_err:
            try:
                tmp_file = _transcode_to_wav(p)
            except AudioLoadError as e:
                raise AudioLoadError(
                    f"libsndfile couldn't read '{p.name}' ({native_err}), "
                    f"and the ffmpeg fallback failed too:\n{e}"
                ) from e
            read_path = tmp_file
        else:
            if data.shape[0] == 0:
                raise AudioLoadError(f"'{p.name}' contains no audio samples.")
            return to_playback_channels(data), sr

    try:
        data, sr = sf.read(str(read_path), dtype="float32", always_2d=True)
    except Exception as e:
        raise AudioLoadError(f"Could not decode audio samples from '{p.name}': {e}") from e
    finally:
        if tmp_file is not None:
            tmp_file.unlink(missing_ok=True)

    if data.shape[0] == 0:
        raise AudioLoadError(f"'{p.name}' contains no audio samples.")

    return to_playback_channels(data), sr
