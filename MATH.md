# What one bit buys you

A sender sees the pixels of a 6 or its exact half-turn, labeled 9. Each label has probability 1/2. The receiver knows the pair and the agreed encoding. We count the message length separately from the work needed to compute it.

## Where the distinction disappears

Let $N=28$. For a real image $x$, use the unnormalized transform with row frequency first.

$$
F_x(k,l)=\sum_{r,c=0}^{N-1}x[r,c]\exp\!\left(-\frac{2\pi i}{N}(kr+lc)\right).
$$

The image $y[r,c]=x[N-1-r,N-1-c]$ has transform

$$
F_y(k,l)=e^{2\pi i(k+l)/N}\overline{F_x(k,l)}.
$$

This follows by substituting the reversed indices in the sum. Every magnitude agrees. A classifier observing only the exact magnitudes has the same input in both cases. If its probability of predicting 6 is $p$, its success rate is $(p+1-p)/2=1/2$. Unequal priors would give the more frequent label an advantage.

The script also compares the 784 entries of the circular autocorrelation using integer arithmetic. Its DFT equals the squared Fourier magnitude, as can be seen by expanding $F_x\overline{F_x}$. Tiny discrepancies in floating-point magnitudes are numerical artifacts.

## Where to put the line

Count ink by summing pixel intensities. Send 1 if the bottom holds more ink, 0 if the top holds more, and abstain on a tie. The following percentages are below the line.

| Placement and split | 6 | 9 | Bits |
|---|---:|---:|---|
| Centered, fixed | 54.7% | 45.3% | 1, 0 |
| Up one row, fixed | 48.8% | 37.5% | 0, 0 |
| Up one row, moving | 54.7% | 45.3% | 1, 0 |

The moving line bisects the first and last occupied rows. A row exactly on the line contributes equally to the two sides and cancels. Translating all ink without clipping shifts the line by the same vertical distance. The example has two empty rows on each side vertically and five empty columns on each side horizontally. This gives $5\times 11=55$ placements per digit.

## A phase bit that survives wraparound

Take two complex coefficients $f_j=F_x(j,0)$ and one bispectrum entry

$$
B=f_1^2\overline{f_2}.
$$

A circular translation by $d$ rows multiplies $f_j$ by $e^{-2\pi i j d/N}$. Horizontal shifts have no effect at zero column frequency. The factors in $B$ cancel because $1+1-2=0$. A half-turn instead conjugates $B$ by the reversal formula above. Its imaginary part therefore changes sign whenever it is nonzero.

On screen, the plotted angle is $\Delta=2\varphi_1-\varphi_2$ modulo $2\pi$, where $\varphi_j=\arg f_j$. The dot is at height $\sin\Delta$ on the unit circle. When $B$ is nonzero, this equals $\operatorname{Im}(B)/|B|$.

For these pixels, $\operatorname{Im}(B)/|B|$ is approximately $-0.245614$ for 6 and $+0.245614$ for 9. Send 1 for a negative imaginary part and 0 for a positive one. The script checks all $28^2$ circular shifts of each image, including wraps that would split a digit across canvas edges. Cropping a stroke is a different operation.

## Limits

All three one-bit rules require access to information lost by the magnitudes. One bit suffices for this known pair and zero bits cannot identify it. This is a statement about exact identification under the stated transformations. It establishes no accuracy on other handwriting or resistance to noise.

The code treats $|\operatorname{Im}(B)|\leq 10^{-12}(\sum x)^3$ as a numerical tie for nonnegative ink. An abstention is a failed distinction, never an extra symbol counted as a successful one-bit transmission. The tests include two distinct images with constant row sums for which both rules abstain.

## What Lean checks

The file [OneBit.lean](OneBit.lean) uses Lean 4.15.0 with the standard library. It separates the analytical Fourier argument, the abstract algebra and the data check.

- `shift_cancel`, `turn_negates` and `wrapped_shift` check the two identities in integer ticks. The two offsets below need not be the same physical displacement. For a shift, $s$ is an angular displacement. For the half-turn, it accounts for the chosen origin.

$$
2(a-s)-(b-2s)=2a-b,
\qquad
2(s-a)-(2s-b)=-(2a-b).
$$

- `shared_input` and `balanced_count` cover a shared measurement and a finite balanced count of correct guesses.
- `PhaseModel.turn_power` and `power_obstruction` show why a power-only decoder cannot assign the two different answers when corresponding coefficients differ by conjugation and a unit factor.
- `shift_entry` and `turn_entry` use the frequency factors $q,q^2$ with $q\overline q=1$. These are abstract identities, so real-valued angles need no quantization. For $B(u,v)=u^2\overline{v}$ the results are

$$
B(qu,q^2v)=B(u,v),
\qquad
B(q\overline u,q^2\overline v)=\overline{B(u,v)}.
$$

- `read_conj` and `both_bits` establish opposite decisions for independently shifted orientations given the coefficient laws and a definite reference bit.
- `ink_counts`, `one_pixel_failure` and `fixed_sweep` evaluate the exact integer row sums. The Python tests compare those values with the JSON image.

Lean does not compute the sample's complex DFT or prove the camera idealizations. The Fourier laws are derived above. The numerical sign, agreement of magnitudes and all three position counts can be checked with `python3 verify.py`.
