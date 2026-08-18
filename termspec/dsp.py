"""FFT windowing and log-frequency band mapping.

We take a raw PCM frame, window it, FFT it, then collapse the linear FFT
bins into `n_bands` logarithmically-spaced frequency bands between fmin
and fmax (log spacing matches how humans perceive pitch, and how tools
like Cava lay out their bars).
"""
from __future__ import annotations

import numpy as np


class BandMapper:
    def __init__(self, n_fft: int, sample_rate: int, fmin: float, fmax: float, n_bands: int):
        self.n_fft = n_fft
        self.sample_rate = sample_rate
        self.n_bands = n_bands

        fmax = min(fmax, sample_rate / 2)
        fmin = max(fmin, 1.0)
        if fmax <= fmin:
            fmax = fmin + 1.0

        freqs = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)
        edges = np.geomspace(fmin, fmax, n_bands + 1)

        self.bin_indices: list[np.ndarray] = []
        for lo, hi in zip(edges[:-1], edges[1:]):
            idx = np.where((freqs >= lo) & (freqs < hi))[0]
            if idx.size == 0:
                # Guarantee every band maps to at least one FFT bin,
                # even when n_bands > available resolution at low freqs.
                idx = np.array([int(np.argmin(np.abs(freqs - (lo + hi) / 2)))])
            self.bin_indices.append(idx)

        self.edges = edges
        self.window = np.hanning(n_fft).astype(np.float32)

    def magnitudes(self, frame: np.ndarray) -> np.ndarray:
        """frame: up to n_fft raw samples (most recent). Returns n_bands values in [0, 1]."""
        if frame.shape[0] < self.n_fft:
            frame = np.pad(frame, (self.n_fft - frame.shape[0], 0))
        elif frame.shape[0] > self.n_fft:
            frame = frame[-self.n_fft:]

        windowed = frame * self.window
        spectrum = np.abs(np.fft.rfft(windowed))

        bands = np.empty(self.n_bands, dtype=np.float32)
        for i, idx in enumerate(self.bin_indices):
            bands[i] = spectrum[idx].max()

        # Log (dB) scaling gives far better visual dynamic range than linear
        # magnitude. Clip to a -80..0 dB floor/ceiling and normalize to 0..1.
        db = 20.0 * np.log10(bands + 1e-6)
        normalized = np.clip((db + 80.0) / 80.0, 0.0, 1.0)
        return normalized
