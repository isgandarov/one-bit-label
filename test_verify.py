"""Run with python3 -m unittest -v from the repository root."""
import unittest
import json
import re
from pathlib import Path

from verify import (N, TOL, autocorrelation, bispectrum, comparison, ink_bit, ink_totals,
                    magnitudes, phase_bit, placements, sample, shift, turn)


class OneBitTests(unittest.TestCase):
    def setUp(self):
        self.six = sample()
        self.nine = turn(self.six)

    def test_original_pair_and_one_row_failure(self):
        self.assertNotEqual(self.six, self.nine)
        self.assertEqual(turn(self.nine), self.six)
        self.assertEqual(ink_totals(self.six), (22112, 26697))
        self.assertEqual(ink_totals(self.nine), (26697, 22112))
        for x, counts in [(self.six, (24976, 23833)), (self.nine, (30482, 18327))]:
            up = shift(x, -1, 0)
            self.assertEqual(ink_totals(up), counts)
            self.assertEqual(ink_bit(up), 0)
            self.assertEqual(ink_totals(up, moving=True), ink_totals(x))

    def test_all_magnitudes_and_exact_autocorrelations(self):
        m = magnitudes(self.six)
        c = autocorrelation(self.six)
        self.assertEqual(len(m), 784)
        self.assertEqual(m[0], 48809)
        self.assertEqual(c[0], sum(v * v for row in self.six for v in row))
        for x in (self.nine, shift(self.six, -1, 0), shift(self.nine, -1, 0)):
            self.assertEqual(c, autocorrelation(x))
            self.assertLessEqual(max(abs(u-v) for u, v in zip(m, magnitudes(x))), TOL)

    def test_moving_line_all_unclipped_translations(self):
        for x, bit in ((self.six, 1), (self.nine, 0)):
            safe = set(placements(x))
            self.assertEqual(safe, {(r, c) for r in range(-2, 3) for c in range(-5, 6)})
            for dy, dx in safe:
                self.assertEqual(ink_bit(shift(x, dy, dx), moving=True), bit, (dy, dx))

    def test_phase_all_circular_translations(self):
        for x, bit in ((self.six, 1), (self.nine, 0)):
            z = bispectrum(x)
            self.assertAlmostEqual(z.imag / abs(z), (-1 if bit else 1) * 0.24561411869)
            for dy in range(N):
                for dx in range(N):
                    y = shift(x, dy, dx)
                    self.assertLess(abs(bispectrum(y) - z) / abs(z), 1e-12)
                    self.assertEqual(phase_bit(y), bit, (dy, dx))

    def test_public_data_is_consistent(self):
        folder = Path(__file__).resolve().parent
        source = (folder / "OneBit.lean").read_text(encoding="utf-8")
        rows = re.search(r"sixRows : List Nat :=\s*(\[[0-9,\s]+\])", source)
        self.assertEqual(json.loads(rows.group(1)), list(map(sum, self.six)))
        page = (folder / "index.html").read_text(encoding="utf-8")
        pixels = page.split("const original=", 1)[1].split(".flat()", 1)[0]
        self.assertEqual(json.loads(pixels), self.six)

    def test_position_comparison(self):
        self.assertEqual(comparison(), ((11, 55, 55), (28, 140, 784)))

    def test_ties_can_occur_even_for_distinct_images(self):
        # Identical row sums hide the orientation of this asymmetric shape.
        shape = [[int(c == 0 or (r < 14 and c == 4) or (r >= 14 and c == 9))
                  for c in range(N)] for r in range(N)]
        self.assertNotEqual(shape, turn(shape))
        for x in (shape, turn(shape), [[0] * N for _ in range(N)]):
            self.assertIsNone(ink_bit(x))
            self.assertIsNone(ink_bit(x, moving=True))
            self.assertIsNone(phase_bit(x))


if __name__ == "__main__":
    unittest.main()
