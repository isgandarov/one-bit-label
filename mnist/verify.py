"""Audit both published captures or check a fresh bench.cpp result with Python 3.10+."""
import argparse
import base64
import csv
import gzip
import hashlib
import io
import itertools
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECORD = ROOT / "record"
IMAGES, PASSES, BLOCKS, PER_BLOCK = 10000, 6, 50, 200


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def load_reference():
    for line in (ROOT / "checksums.sha256").read_text().splitlines():
        digest, path = line.split()
        data = (ROOT / path).read_bytes().replace(b"\r\n", b"\n")
        check(hashlib.sha256(data).hexdigest() == digest,
              f"Wrong digest for {path}")
    with (RECORD / "digits.csv").open() as f:
        rows = [list(map(int, row)) for row in list(csv.reader(f))[1:]]
    check([row[0] for row in rows] == list(range(IMAGES)), "Image order differs")
    _, labels, expected, full, early = zip(*rows)
    check(hashlib.sha256(bytes(labels)).hexdigest() ==
          "ddeff807876a9661a1110d45c266c86239a3a1b7d37da0c3716a7a683c852ff5", "Labels differ")
    check(hashlib.sha256(bytes(expected)).hexdigest() ==
          "bdfa826f7ee59f4d386c6a586f60960410c3bee2af8e5260c888e7cae66ac2e0", "Forest differs")
    correct = sum(a == b for a, b in zip(labels, expected))
    check(correct == 9722, "Accuracy mismatch")
    check(all(0 < b <= a <= 784 for a, b in zip(full, early)), "Impossible pixel count")
    check((sum(full), sum(early)) == (3949357, 3443192), "Site totals differ")
    check(rows[3721] == [3721, 7, 7, 395, 344], "Example differs")
    print(f"Correct {correct:,}/{IMAGES:,}. Mean distinct pixels "
          f"{statistics.mean(full):.4f} -> {statistics.mean(early):.4f}")
    return expected, {"full": full, "early": early}


def read_new(path, sites):
    """Join the two ordered blocks for each pair. Validate every timed prediction."""
    with path.open() as f:
        reader = csv.DictReader(f)
        for p, b in itertools.product(range(PASSES), range(BLOCKS)):
            blocks = {}
            for slot in range(2):
                group = list(itertools.islice(reader, PER_BLOCK))
                check(len(group) == PER_BLOCK, "Incomplete block")
                method = group[0]["method"]
                check(method in sites and method not in blocks, "Missing or duplicate method")
                for r in group:
                    check((int(r["pass"]), int(r["block"]), int(r["slot"]), r["method"])
                          == (p, b, slot, method), "Block order mismatch")
                    i = int(r["index"])
                    check(0 <= i < IMAGES and int(r["pixels"]) == sites[method][i],
                          f"Site mismatch at {i}")
                blocks[method] = group
            for a, z in zip(blocks["full"], blocks["early"]):
                check(a["index"] == z["index"], "Unpaired images")
                yield (p, b, int(a["index"]), int(a["ns"]), int(z["ns"]),
                       int(a["prediction"]), int(z["prediction"]))
        check(next(reader, None) is None, "Unexpected extra row")


def unpack(name):
    """Decode the portable text form of a gzip-compressed CSV file."""
    encoded = (RECORD / (name + ".b64")).read_bytes()
    raw = base64.b64decode(b"".join(encoded.split()), validate=True)
    return io.StringIO(gzip.decompress(raw).decode("ascii"))


def read_record(name):
    with unpack(name) as f:
        records = csv.reader(f)
        next(records)
        for row in records:
            yield tuple(map(int, row[:7]))


def score(rows, expected, name):
    times = [[], []]
    for p in range(PASSES):
        seen = set()
        for b in range(BLOCKS):
            block = list(itertools.islice(rows, PER_BLOCK))
            check(len(block) == PER_BLOCK, "Truncated capture")
            for rep, pair, i, full, early, y, z in block:
                check((rep, pair) == (p, b), "Out-of-order block")
                check(0 <= i < IMAGES and i not in seen, "Duplicate or invalid index")
                seen.add(i)
                check(y == z == expected[i], f"Changed prediction for image {i}")
                check(min(full, early) >= 0, "Negative duration")
                times[0].append(full)
                times[1].append(early)
        check(len(seen) == IMAGES, "Missing image")
    check(next(rows, None) is None, "Unexpected extra results")
    a, b = map(statistics.median, times)
    check(a > 0, "Clock resolution too low")
    print(f"{name}: {a/1000:.4f} -> {b/1000:.4f} microseconds, "
          f"median latency reduction {100*(1-b/a):.2f}%, 0 changed predictions")
    return a, b


def block_summary(bootstrap):
    with (RECORD / "blocks.csv").open() as f:
        records = list(csv.DictReader(f))
    check([(int(r["pass"]), int(r["block"])) for r in records] ==
          list(itertools.product(range(PASSES), range(BLOCKS))), "Missing pairs")
    ratios = [int(r["early_wall_ns"])/int(r["full_wall_ns"]) for r in records]
    wins = sum(x < 1 for x in ratios)
    check(wins == 259, "Block win count differs")
    print(f"Recorded wall time: early wins {wins}/{len(ratios)} blocks, "
          f"median paired ratio {statistics.median(ratios):.4f}")
    if bootstrap:
        import numpy as np
        rng = np.random.default_rng(8464)
        indices = rng.integers(len(ratios), size=(2500, len(ratios)))
        draws = np.median(np.asarray(ratios)[indices], axis=1)
        lo, hi = np.percentile(draws, [2.5, 97.5])
        print(f"Paired ratio bootstrap interval [{lo:.4f}, {hi:.4f}]")


def other_counts():
    """Unpaired marginal frequencies only. No individual selection traces."""
    dist = {name: Counter() for name in ("pixels", "packet_bytes", "selector_ns")}
    with unpack("counts.csv.gz") as f:
        for r in csv.DictReader(f):
            key, n, frequency = r["quantity"], int(r["value"]), int(r["frequency"])
            check(n >= 0 and frequency > 0 and n not in dist[key], "Invalid frequency")
            dist[key][n] = frequency
    x, y, z = [list(c.elements()) for c in dist.values()]
    check((len(x), len(y), len(z)) == (10000, 10000, 60000), "Bad counts")
    check((sum(x), sum(y), statistics.median(z)) == (3083286, 1377430, 51448),
          "Unexpected secondary result")
    print(f"Separate recorded distributions: {statistics.mean(x):.4f} pixels, "
          f"{statistics.mean(y):.3f} bytes, {statistics.median(z)/1000:.3f} microseconds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path, nargs="?", help="optional new bench.cpp CSV")
    parser.add_argument("--bootstrap", action="store_true", help="requires NumPy")
    args = parser.parse_args()
    expected, sites = load_reference()
    first = score(read_record("calls.csv.gz"), expected, "Recorded experiment")
    check(first == (16384, 9825), "Original medians differ")
    block_summary(args.bootstrap)
    second = score(read_record("repeat.csv.gz"), expected, "Standalone rerun")
    check(second == (14432, 8473), "Repeat medians differ")
    other_counts()
    if args.result:
        score(read_new(args.result, sites), expected, "Local measurement")


if __name__ == "__main__":
    main()
