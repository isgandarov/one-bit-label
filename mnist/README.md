# When can a forest stop counting votes?

**40.0% lower median CPU latency, with all 10,000 MNIST predictions unchanged.** Both runs of the classifier use the same trained trees, compact storage and eight-way traversal. The full method runs all 101 trees. The early method checks after each group whether the remaining votes could still change the winner.

<p align="center"><img src="comparison.svg" width="460" alt="One handwritten 7 shown with 395 versus 344 queried sites. The benchmark median fell from 16.4 to 9.8 microseconds."></p>

| Single-image inference | All 101 trees | Stop between groups | Reduction |
|---|---:|---:|---:|
| Recorded median CPU latency | 16.384 µs | 9.825 µs | **40.03%** |
| Standalone public implementation, fresh run | 14.432 µs | 8.473 µs | **41.29%** |
| Mean distinct pixels per digit, both runs | 394.9357 | 344.3192 | 12.82% |
| Correct predictions | 9,722 | 9,722 | 0 changed |

The speedup compares two implementations of inference for the same forest. The 278 mistakes also match. The images were already in memory. No hardware energy readings were available.

## Check the published results in seconds

From the repository root, use Python 3.10 or later. The first command uses only the standard library and runs offline.

```sh
python3 mnist/verify.py
python3 -m unittest discover -s mnist -p 'test_*.py' -v
```

The verifier checks hashes, paired observations and forest predictions, then recomputes the medians from individual calls. Each timing row in the table above covers 60,000 calls per method, six passes over the same 10,000 test images. The second row comes from [the standalone C++ code](bench.cpp) on the same host. It is a separate measurement. CPU, compiler and background load affect both times and speedups.

## Train and time it yourself

Use a little-endian Linux host, Python 3.12 and a C++17 compiler. The tested build used GCC 14.2. Run the following commands from the repository root after cloning.

```sh
cd mnist
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python train.py
g++ -O3 -std=c++17 -march=native bench.cpp -o bench
./bench work work/local.csv
python verify.py --bootstrap work/local.csv
```

To use a local copy, replace the training command with `python train.py --archive /path/to/mnist.npz`. Otherwise the script fetches the [Keras MNIST archive](https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz). It verifies the download, trains on the 60,000 training examples and checks the resulting forest against the recorded hashes. No trained model or test images are bundled. Choose a fresh output filename when rerunning. For a correctness check without timing, run `./bench work --check`.

The program tests the full and early predictions against scikit-learn, audits pixel counts outside timing, and checks the votes for the pictured 7. The verifier then compares every timed result and every distinct pixel count to the recorded reference. Timing results can vary freely. A different input or model fails the checks.

## Why the 7 is settled after 56 trees

At zero-based test index **3721**, digit 7 has 54 votes. Digits 3 and 9 have one each. Even if one rival gets all 45 remaining votes, it reaches only 46. No remaining vote can overturn the result. The example uses 344 distinct pixels up to this point and 395 if all trees run. The times above summarize the entire test set.

For a leader with count $L$, largest rival count $R$ and $u$ votes left, a strict victory is guaranteed when

$$L > R + u.$$

A possible tie keeps the forest running. Once every tree has voted, an exact tie goes to the smallest digit. Each tree casts a single vote. Training checks that all leaves are pure, so the reference probability average has the same winner as the vote count.

[EarlyStop.lean](EarlyStop.lean) proves this stopping test for any list of future votes and proves its converse when every allocation is allowed and a strict win is required. It checks the recorded tally for the 7 against every rival. The proof concerns vote arithmetic. The executable independently checks the actual model output and measures time.

```sh
# From the repository root using the pinned Lean 4.15.0 toolchain
lean mnist/EarlyStop.lean
```

## Measurements and scope

- **Original experiment.** Seven methods ran in randomized order within each matched block. The two reported methods saw identical images in identical order. This comparison was selected for reporting after timing the seven methods. Predictions and timings were scored under masked method IDs before names were joined. The dataset was already known. This is a performance replay on public test data.
- **Standalone rerun.** The two methods use the same packed traversal loop. Training regenerates the same model. The standalone benchmark uses a two-method randomized schedule and checks reference predictions after timing. This implementation has its own node encoding and vote counting. It does not attempt to recreate a particular machine time.
- **Timing.** One worker pinned to one virtual AMD EPYC 9V74 CPU, one digit per call, six passes of 50 paired blocks of 200 images. Warm-up used 300 calls per method initially and 12 more before each method block. Selection, pixel access and voting are timed. Loading, training, packing, pixel-count instrumentation and file writes are excluded. All observations are retained.
- **Statistics.** The headline is one minus the ratio of the two pooled per-call medians. A separate analysis uses elapsed time for each pair of whole blocks, including clock and recording overhead. Early stopping won 259 of 300 blocks. The median paired ratio was 0.6221, with a 95% bootstrap interval of 0.5812 to 0.6560 from 2,500 paired resamples. Use `python verify.py --bootstrap` with NumPy installed to check it.
- **Other results in the video.** A separate adaptive selector averaged 308.3286 distinct pixels and took 51.448 µs at the median. A separate replay experiment with a pre-shared forest averaged 137.743 bytes per decision packet, including framing. The [frequency tables](record/counts.csv.gz.b64) let readers check those aggregate numbers. They do not provide the selector, the packet encoder or enough data to rerun those two algorithms. Packet bytes exclude the model and network overhead. Both headline timings use conventional grouped tree evaluation.

### Recorded data

Files ending in `.gz.b64` are gzip-compressed CSV tables stored as Base64 text. The offline verifier decodes them with the Python standard library. To see the timing table header, run this in the `mnist` directory.

```sh
python -c 'from verify import unpack; print(unpack("calls.csv.gz").readline())'
```


| File | Contents |
|---|---|
| [digits.csv](record/digits.csv) | Test index, true label, reference prediction and distinct site counts |
| [calls.csv.gz.b64](record/calls.csv.gz.b64) | Original paired call times in nanoseconds and predictions, one row per image per pass |
| [blocks.csv](record/blocks.csv) | Original paired wall times and which of the two methods ran first |
| [repeat.csv.gz.b64](record/repeat.csv.gz.b64) | Paired times, predictions and order for the standalone rerun |
| [counts.csv.gz.b64](record/counts.csv.gz.b64) | Unlinked frequency tables for the two secondary experiments |
| [checksums.sha256](checksums.sha256) | SHA-256 digests for the five files |

### Context and attribution

Miles Cranmer’s [tiny MNIST classifier post](https://www.linkedin.com/posts/milescranmer_p-ugcPost-7543010659568021504-9gJ1/) inspired the question. Here the model stays fixed and the experiment measures how much of it must run. Early termination in voting ensembles has prior literature, including [statistical instance-based pruning](https://doi.org/10.1109/TPAMI.2008.204). This demonstration uses a deterministic vote bound.

[MNIST](https://keras.io/api/datasets/mnist/) by Yann LeCun and Corinna Cortes derives from the NIST datasets. The MNIST labels and adapted digit illustration are provided under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). The illustration recolors the digit and masks unexamined locations.

[One-bit orientation experiment](../README.md) · [invarianti.org](https://invarianti.org)
