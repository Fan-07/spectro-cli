from __future__ import annotations

import numpy as np

# Displayed loudness range, in dB relative to a full-scale sine wave.
DB_FLOOR = -80.0
DB_CEIL = 0.0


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

        bin_lists: list[np.ndarray] = []
        for lo, hi in zip(edges[:-1], edges[1:]):
            idx = np.where((freqs >= lo) & (freqs < hi))[0]
            if idx.size == 0:
                # Guarantee every band maps to at least one FFT bin,
                # even when n_bands > available resolution at low freqs.
                idx = np.array([int(np.argmin(np.abs(freqs - (lo + hi) / 2)))])
            bin_lists.append(idx)

        # Pack the per-band bin lists into one (n_bands, width) index matrix,
        # padding short rows by repeating their last bin. Taking the max along
        # axis 1 then gives every band's peak in one vectorized step.
        width = max(len(b) for b in bin_lists)
        self.bin_matrix = np.empty((n_bands, width), dtype=np.intp)
        for i, idx in enumerate(bin_lists):
            self.bin_matrix[i, : len(idx)] = idx
            self.bin_matrix[i, len(idx):] = idx[-1]

        self.edges = edges
        self.window = np.hanning(n_fft).astype(np.float32)
        # A full-scale sine gives a peak of sum(window)/2 in the FFT; scale so
        # that it reads as 0 dB and the dB range below has a fixed meaning.
        self.scale = 2.0 / float(self.window.sum())

    def magnitudes(self, frame: np.ndarray) -> np.ndarray:
        """frame: up to n_fft mono samples (most recent). Returns n_bands values in [0, 1]."""
        if frame.shape[0] < self.n_fft:
            frame = np.pad(frame, (self.n_fft - frame.shape[0], 0))
        elif frame.shape[0] > self.n_fft:
            frame = frame[-self.n_fft:]

        spectrum = np.abs(np.fft.rfft(frame * self.window)) * self.scale
        bands = spectrum[self.bin_matrix].max(axis=1)

        # Log (dB) scaling gives far better visual dynamic range than linear
        # magnitude. Clip to the floor/ceiling and normalize to 0..1.
        db = 20.0 * np.log10(bands + 1e-12)
        normalized = np.clip((db - DB_FLOOR) / (DB_CEIL - DB_FLOOR), 0.0, 1.0)
        return normalized.astype(np.float32)
