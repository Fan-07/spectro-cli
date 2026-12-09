import unittest

from termspec.cli import validate_range


class ValidateRangeTest(unittest.TestCase):
    def test_valid_range(self):
        self.assertEqual(validate_range(20, 16000, 22050), (20, 16000))

    def test_fmax_clamped_to_nyquist(self):
        self.assertEqual(validate_range(20, 20000, 8000), (20, 8000))

    def test_negative_min_rejected(self):
        self.assertIsInstance(validate_range(-1, 100, 22050), str)

    def test_max_not_above_min_rejected(self):
        self.assertIsInstance(validate_range(500, 500, 22050), str)

    def test_min_at_or_above_nyquist_rejected(self):
        self.assertIsInstance(validate_range(9000, 12000, 8000), str)
        self.assertIsInstance(validate_range(8000, 12000, 8000), str)


if __name__ == "__main__":
    unittest.main()
