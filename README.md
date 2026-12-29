# When can a classifier stop?

**[MNIST benchmark](mnist/README.md) · 40% lower median CPU latency · 0 changed predictions**

On 10,000 handwritten digits, the same optimized 101-tree forest took 16.384 µs per digit when it ran every tree and 9.825 µs when it stopped once the winner was certain. A fresh run with the standalone code measured a 41.29% reduction.

- Run `python3 mnist/verify.py` to check the measurements offline.
- [Train the model and time it yourself](mnist/README.md#train-and-time-it-yourself) or [read the Lean 4 proof](mnist/EarlyStop.lean).

The experiment below asks a related question about transmission. How much does a receiver need to know to tell a label’s orientation?

# 784 pixels in. 1 bit out.

**Can a camera catch an upside-down label without sending the image?** Try this 28 × 28 drawing of a 6 and the 9 you get by turning it upside down. The camera sees all **784 pixels**. The receiver gets **1 bit**.

<p align="center"><img width="740" src="label.svg" alt="Upright 6 sends 1. The same label upside down looks like a 9 and sends 0."></p>

**The experiment.** Use exactly one decision bit. Keep the original codebook when the label moves. A position passes only if the upright label still gives 1 and the upside-down label still gives 0. A tie fails.

## Try it

[Download the experiment](https://github.com/isgandarov/one-bit-label/archive/refs/heads/main.zip), unzip it and open [index.html](index.html) in a browser. It runs offline. You can also serve the folder with `python3 -m http.server 8000 --bind 127.0.0.1` and visit [localhost](http://127.0.0.1:8000).

1. Move both digits up one pixel. The fixed line now reports 0 for both.
2. Try the moving line, then test all 55 placements. What changes when pixels wrap around the edges?
3. Switch to the phase bit. Read the dot at the start of the wave. Try the hidden-label challenge below the spectra.
4. Draw another shape and look for cases where the bit fails. A rule based on row sums ignores changes that leave the row totals unchanged.

## Reproduce the counts

Run the following from this directory with Python 3.10 or newer. Only the standard library is needed.

```sh
python3 verify.py
python3 -m unittest -v
```

| One-bit decision | Unclipped placements | Circular shifts |
|---|---:|---:|
| Ink below the frame midpoint | 11 / 55 | 28 / 784 |
| Ink below the occupied midpoint | 55 / 55 | 140 / 784 |
| Sign from two Fourier phases | 55 / 55 | 784 / 784 |

The two columns describe different experiments. In the first, the whole digit remains visible in one piece. In the second, a pixel crossing an edge reappears at the opposite edge. Both columns count positions preserving both decisions. These counts are exhaustive for this drawing and should not be interpreted as population accuracy.

**Why keep a phase?** All 784 exact Fourier magnitudes agree for the two orientations. Any receiver given just those values has a 50% success ceiling with equal priors. For this pair, an encoder with access to pixels can use the sign of one bispectrum entry instead. The [short derivation](MATH.md) explains why the sign survives translation and changes on a half-turn.

**What is the benefit?** In a design where the receiver only needs an orientation flag, the image can stay at the sensor. Computing a binary decision locally is familiar engineering practice. The experiment asks which decision remains correct when the input moves. A moving line already solves the simple unclipped case. The phase rule also handles wraparound. It uses established signal processing. We make no claim of a new general recognition algorithm.

**Limits.** The simulated sender has the entire image. One bit counts only its decision payload. Real traffic includes overhead. This orientation exercise used no camera and measured no bandwidth, latency or energy savings. Cropping, optical blur, arbitrary rotations and new handwriting are separate tests.

## Check the proof in Lean 4

Let a and b denote two Fourier phases. Moving the image changes them by s and 2s. Doubling the first phase cancels the translation in their difference. Here is the exact integer version from the film.

```lean
theorem shift_cancel (a b s : Int) :
    2 * (a - s) - (b - 2 * s) =
    2 * a - b := by
  omega
```

Run `lean OneBit.lean` with Lean 4.15.0. The [proof file](OneBit.lean) uses only the standard library. It also proves the shift and half-turn identities abstractly under the Fourier coefficient laws, accounts for ties, and checks all 28 vertical rotations of the fixed-line rule from the sample row sums. The numerical sign for these pixels is checked separately in Python. See [the proof boundaries](MATH.md#what-lean-checks).

## Build a stronger test

Try finding an asymmetric drawing with equal row sums in both orientations. Then choose a different frequency pair. Keep each rule fixed before sweeping positions, count abstentions as failures and report the failing image alongside the result.

- [six.json](six.json) holds the original 8-bit ink intensities. The 9 is computed by reversing both axes. The offline page embeds the same data.
- [verify.py](verify.py) contains the rules and a separate Fourier and autocorrelation check.
- [test_verify.py](test_verify.py) checks both successes and counterexamples.

## Further reading

- [Zhao and Singer, Rotationally Invariant Image Representation for Viewing Direction Classification in Cryo-EM](https://pmc.ncbi.nlm.nih.gov/articles/PMC4014198/), especially the shift calculation in equations 13–14. 
- [Bendory et al., Bispectrum Inversion with Application to Multireference Alignment](https://arxiv.org/abs/1705.00641).

[invarianti.org](https://invarianti.org)
