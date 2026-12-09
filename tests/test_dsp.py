import unittest

import numpy as np

from termspec.dsp import BandMapper

SR = 44100
N_FFT = 2048


def sine(freq, amp=1.0, n=N_FFT):
    t = np.arange(n) / SR
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)


class BandMapperTest(unittest.TestCase):
    def test_output_shape_and_range(self):
        m = BandMapper(N_FFT, SR, 20, 16000, 100)
        out = m.magnitudes(np.random.default_rng(0).standard_normal(N_FFT).astype(np.float32))
        self.assertEqual(out.shape, (100,))
        self.assertTrue(((out >= 0) & (out <= 1)).all())

    def test_silence_is_zero(self):
        m = BandMapper(N_FFT, SR, 20, 16000, 50)
        self.assertTrue((m.magnitudes(np.zeros(N_FFT, dtype=np.float32)) == 0).all())

    def test_full_scale_sine_reads_near_top(self):
        m = BandMapper(N_FFT, SR, 20, 16000, 50)
        self.assertGreater(m.magnitudes(sine(1000)).max(), 0.95)

    def test_quieter_sine_reads_lower(self):
        m = BandMapper(N_FFT, SR, 20, 16000, 50)
        loud = m.magnitudes(sine(1000, 1.0)).max()
        quiet = m.magnitudes(sine(1000, 0.01)).max()  # -40 dB
        self.assertAlmostEqual(loud - quiet, 0.5, delta=0.05)

    def test_peak_lands_in_correct_band(self):
        m = BandMapper(N_FFT, SR, 20, 16000, 50)
        peak = int(np.argmax(m.magnitudes(sine(1000))))
        self.assertLessEqual(m.edges[peak], 1000 * 1.1)
        self.assertGreaterEqual(m.edges[peak + 1], 1000 / 1.1)

    def test_more_bands_than_bins_still_works(self):
        m = BandMapper(N_FFT, SR, 20, 100, 200)
        self.assertEqual(m.magnitudes(sine(50)).shape, (200,))

    def test_short_frame_is_padded(self):
        m = BandMapper(N_FFT, SR, 20, 16000, 10)
        self.assertEqual(m.magnitudes(sine(1000, n=100)).shape, (10,))


if __name__ == "__main__":
    unittest.main()
