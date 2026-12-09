import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from termspec.audio import AudioLoadError, load_audio, to_mono


class LoadAudioTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, name, channels, n=1000):
        data = np.random.default_rng(0).uniform(-0.5, 0.5, (n, channels)).astype(np.float32)
        path = self.dir / name
        sf.write(path, data, 8000, subtype="FLOAT")
        return path, data

    def test_stereo_is_kept(self):
        path, data = self._write("s.wav", 2)
        samples, sr = load_audio(str(path))
        self.assertEqual(sr, 8000)
        self.assertEqual(samples.shape, (1000, 2))
        np.testing.assert_allclose(samples, data, atol=1e-6)

    def test_mono_is_kept(self):
        path, _ = self._write("m.wav", 1)
        samples, _ = load_audio(str(path))
        self.assertEqual(samples.shape, (1000, 1))

    def test_surround_is_downmixed_to_mono(self):
        path, data = self._write("six.wav", 6)
        samples, _ = load_audio(str(path))
        self.assertEqual(samples.shape, (1000, 1))
        np.testing.assert_allclose(samples[:, 0], data.mean(axis=1), atol=1e-6)

    def test_missing_file(self):
        with self.assertRaises(AudioLoadError):
            load_audio(str(self.dir / "nope.wav"))

    def test_directory_rejected(self):
        with self.assertRaises(AudioLoadError):
            load_audio(str(self.dir))

    def test_to_mono(self):
        self.assertEqual(to_mono(np.ones((10, 2), dtype=np.float32)).shape, (10,))


if __name__ == "__main__":
    unittest.main()
