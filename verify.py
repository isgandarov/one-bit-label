"""Replay the 6/9 experiment with Python's standard library."""
import cmath
import json
from pathlib import Path

N = 28
DATA = Path(__file__).resolve().parent / "six.json"
ROOTS = tuple(cmath.exp(-2j * cmath.pi * k / N) for k in range(N))
TOL = 1e-7  # absolute, in unnormalized DFT units


def sample():
    a = json.loads(DATA.read_text(encoding="utf-8"))
    if len(a) != N or any(len(row) != N for row in a):
        raise ValueError("Expected a 28 × 28 sample")
    if any(type(v) is not int or not 0 <= v <= 255 for row in a for v in row):
        raise ValueError("Expected integer ink levels in [0, 255]")
    return a


def turn(a):
    return [row[::-1] for row in a[::-1]]


def shift(a, dy, dx):
    """Circular translation. Positive dy moves down, positive dx moves right."""
    dy, dx = dy % N, dx % N
    return [row[-dx:] + row[:-dx] for row in a[-dy:] + a[:-dy]]


def placements(a):
    """Translations for which no nonzero pixel wraps around the canvas."""
    pixels = [(r, c) for r, row in enumerate(a) for c, v in enumerate(row) if v]
    if not pixels:
        return
    rows, cols = zip(*pixels)
    for dy in range(-min(rows), N - max(rows)):
        for dx in range(-min(cols), N - max(cols)):
            yield dy, dx


def coefficient(values, k):
    return sum(v * ROOTS[(j * k) % N] for j, v in enumerate(values))


def magnitudes(a):
    """Separable DFT. The returned order is [row frequency, column frequency]."""
    rows = [[coefficient(row, l) for l in range(N)] for row in a]
    cols = list(zip(*rows))
    return [abs(coefficient(col, k)) for k in range(N) for col in cols]


def autocorrelation(a):
    """Exact circular autocorrelation. Each ordered pixel pair adds one product."""
    pixels = [(r, c, v) for r, row in enumerate(a) for c, v in enumerate(row) if v]
    result = [0] * (N * N)
    for r, c, v in pixels:
        for s, d, w in pixels:
            result[((s - r) % N) * N + (d - c) % N] += v * w
    return result


def ink_totals(a, moving=False):
    """Ink above and below the line. A row centered on the line cancels."""
    rows = list(map(sum, a))
    center2 = N - 1  # twice the line's position in zero-based row coordinates
    if moving:
        occupied = [r for r, v in enumerate(rows) if v]
        if not occupied:
            return 0, 0
        center2 = occupied[0] + occupied[-1]
    top = sum(v for r, v in enumerate(rows) if 2 * r < center2)
    bottom = sum(v for r, v in enumerate(rows) if 2 * r > center2)
    return top, bottom


def ink_bit(a, moving=False):
    top, bottom = ink_totals(a, moving)
    return None if top == bottom else int(bottom > top)


def bispectrum(a):
    """The two complex coefficients require only the sums of the 28 rows."""
    rows = list(map(sum, a))
    f1, f2 = coefficient(rows, 1), coefficient(rows, 2)
    return f1 * f1 * f2.conjugate()


def phase_bit(a):
    """Negative imaginary part encodes 1. Abstain at zero or numerical ties."""
    value = bispectrum(a).imag
    if abs(value) <= 1e-12 * sum(map(sum, a)) ** 3:
        return None
    return int(value < 0)


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def comparison():
    """Compare three frozen rules. Each shift must preserve both decisions."""
    six = sample()
    nine = turn(six)
    def counts(positions):
        passes = [0, 0, 0]
        for dy, dx in positions:
            a, b = shift(six, dy, dx), shift(nine, dy, dx)
            for i, rule in enumerate((ink_bit, lambda z: ink_bit(z, True), phase_bit)):
                passes[i] += (rule(a), rule(b)) == (1, 0)
        return tuple(passes)

    circle = ((dy, dx) for dy in range(N) for dx in range(N))
    return counts(placements(six)), counts(circle)


def main():
    a = sample()
    b = turn(a)
    require(a != b, "The two inputs must differ")
    errors = [abs(u - v) for u, v in zip(magnitudes(a), magnitudes(b))]
    require(max(errors) <= TOL, "Magnitude mismatch")
    require(autocorrelation(a) == autocorrelation(b), "Autocorrelation mismatch")
    print(f"All {len(errors)} magnitudes agree within {TOL:g}. Max error {max(errors):.2e}.")
    print("All circular autocorrelation entries match exactly.")

    for name, image, expected in (("6", a, 1), ("9", b, 0)):
        up = shift(image, -1, 0)
        require(ink_bit(image) == expected, "Unexpected original bit")
        require(ink_bit(up) == 0, "Expected both fixed bits to become 0")
        require(ink_bit(up, moving=True) == expected, "Moving line failed")
        total = sum(map(sum, image))
        p, q = [ink_totals(x)[1] / total for x in (image, up)]
        z = bispectrum(image)
        print(f"{name}: fixed bottom {p:.1%} -> {q:.1%} after one row up. "
              f"Im(B)/|B| = {z.imag / abs(z):+.6f}.")

        safe = list(placements(image))
        require(len(safe) == 55, "Unexpected number of unclipped placements")
        for dy, dx in safe:
            moved = shift(image, dy, dx)
            require(ink_bit(moved, moving=True) == expected, f"Ink failed at {(dy, dx)}")
        for dy in range(N):
            for dx in range(N):
                moved = shift(image, dy, dx)
                require(phase_bit(moved) == expected, f"Phase failed at {(dy, dx)}")
        print(f"{name}: moving line {len(safe)}/55 unclipped. Phase bit {N*N}/784 circular.")

    plain, wrapped = comparison()
    print("Positions preserving both decisions, fixed / moving / phase")
    print("Unclipped positions (55):", *plain)
    print("Circular shifts (784):", *wrapped)
    require(plain == (11, 55, 55) and wrapped == (28, 140, 784), "Position mismatch")

    symmetric = [[int(r == c) for c in range(N)] for r in range(N)]
    require(turn(symmetric) == symmetric, "Expected a half-turn symmetric diagonal")
    require(ink_bit(symmetric) is None and phase_bit(symmetric) is None, "Expected ties")
    print("Symmetric diagonal: both rules abstain.")


if __name__ == "__main__":
    main()
