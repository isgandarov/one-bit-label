"""Regression and failure cases for the offline timing reader."""
import importlib.util
import itertools
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("mnist_verify", Path(__file__).with_name("verify.py"))
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)


class TestRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expected, cls.sites = verify.load_reference()

    def check_failure(self, column, change, reason):
        rows = list(next_block())
        row = list(rows[1])
        row[column] = change(row[column], rows)
        rows[1] = tuple(row)
        with self.assertRaisesRegex(ValueError, reason):
            verify.score(iter(rows), self.expected, "fixture")

    def test_changed_prediction(self):
        self.check_failure(6, lambda y, rows: (y + 1) % 10, "Changed prediction")

    def test_repeated_image(self):
        self.check_failure(2, lambda i, rows: rows[0][2], "Duplicate")

    def test_negative_clock(self):
        self.check_failure(4, lambda t, rows: -1, "Negative duration")

    def test_short_file(self):
        with self.assertRaisesRegex(ValueError, "Truncated"):
            verify.score(iter([]), self.expected, "fixture")

    def test_logged_digit(self):
        self.assertEqual((self.expected[3721], self.sites["full"][3721],
                          self.sites["early"][3721]), (7, 395, 344))


def next_block():
    return itertools.islice(verify.read_record("calls.csv.gz"), verify.PER_BLOCK)


if __name__ == "__main__":
    unittest.main()
