import Std

/-!
# A one-bit orientation test

Run `lean OneBit.lean` with Lean 4.15.0. Only the standard library is needed.

The integer model below uses exact ticks without rounding. The multiplicative
proof works abstractly, so it also covers arbitrary unit phase factors under
the stated coefficient law. The DFT shift and half-turn laws are derived in
MATH.md. The numerical sign of the sample is tested in verify.py. Lean proves
the algebra given those laws, and independently evaluates the ink rule on
the 28 integer row totals recorded below.
-/

namespace OneBit

/-- As the first phase advances one step, the second advances two. -/
theorem shift_cancel (a b s : Int) :
    2 * (a - s) - (b - 2 * s) =
    2 * a - b := by
  omega

/-- A half-turn conjugates both coefficients and may change the origin. -/
theorem turn_negates (a b s : Int) :
    2 * (s - a) - (2 * s - b) =
    -(2 * a - b) := by
  omega

/-- The cancellation survives reducing the result modulo a turn. -/
theorem wrapped_shift (a b s period : Int) :
    (2 * (a - s) - (b - 2 * s)) % period = (2 * a - b) % period := by
  rw [shift_cancel]

/-- Identical observations cannot produce both required labels. -/
theorem shared_input {X R : Type} (measure : X → R) (decode : R → Bool)
    (a b : X) (h : measure a = measure b) :
    ¬ (decode (measure a) = true ∧ decode (measure b) = false) := by
  rw [h]
  intro pair
  exact Bool.noConfusion (pair.1.symm.trans pair.2)

/-- For m equally weighted random seeds per label, k guesses of "upright"
on the shared input yield m correct guesses among 2m trials. -/
theorem balanced_count (k m : Nat) (h : k ≤ m) :
    k + (m - k) = m := by omega

/-! ## Phase algebra

In the Fourier application, q is a unit complex number. A shift acts by
(u,v) ↦ (qu,q²v). A half-turn acts by (u,v) ↦ (q ū,q² v̄).
The following abstract proofs use just a commutative, associative product,
a unit, and a multiplicative involution.
-/

structure PhaseModel (C : Type) [Mul C] where
  one : C
  conj : C → C
  right_one : ∀ z, z * one = z
  conj_mul : ∀ z w, conj (z * w) = conj z * conj w
  conj_conj : ∀ z, conj (conj z) = z

namespace PhaseModel

variable {C : Type} [Mul C]
  [Std.Associative (α := C) (· * ·)] [Std.Commutative (α := C) (· * ·)]
  (P : PhaseModel C)

def power (u : C) : C := u * P.conj u
def entry (u v : C) : C := u * u * P.conj v

/-- Squared magnitude is unchanged by a unit times the conjugate. -/
theorem turn_power (u q : C) (unit : q * P.conj q = P.one) :
    P.power (q * P.conj u) = P.power u := by
  unfold power
  rw [P.conj_mul, P.conj_conj]
  calc
    _ = (u * P.conj u) * (q * P.conj q) := by ac_rfl
    _ = _ := by rw [unit, P.right_one]

/-- No classifier can distinguish the two orientations from the power
values if each measured coefficient obeys the half-turn law. -/
theorem power_obstruction {I : Type} (u q : I → C)
    (unit : ∀ k, q k * P.conj (q k) = P.one) (decode : (I → C) → Bool) :
    ¬ (decode (fun k => P.power (u k)) = true ∧
       decode (fun k => P.power (q k * P.conj (u k))) = false) := by
  have same : (fun k => P.power (u k)) =
      (fun k => P.power (q k * P.conj (u k))) :=
    funext fun k => (P.turn_power _ _ (unit k)).symm
  exact shared_input id decode _ _ same

/-- A coefficient at twice the frequency picks up two phase factors. -/
theorem shift_entry (u v q : C) (unit : q * P.conj q = P.one) :
    P.entry (q * u) (q * q * v) = P.entry u v := by
  unfold entry
  rw [P.conj_mul (q * q), P.conj_mul q q]
  calc
    _ = (u * u * P.conj v) * (q * P.conj q) * (q * P.conj q) := by ac_rfl
    _ = _ := by rw [unit, P.right_one, P.right_one]

/-- The product for a turned image is the conjugate of the original. -/
theorem turn_entry (u v q : C) (unit : q * P.conj q = P.one) :
    P.entry (q * P.conj u) (q * q * P.conj v) = P.conj (P.entry u v) := by
  rw [P.shift_entry _ _ _ unit]
  unfold entry
  rw [P.conj_mul (u * u), P.conj_mul u u]

/-- Take `below z` to test whether the imaginary part of z is negative.
For an exact test this is a comparison with zero. A common tolerance
can also be used on both sides. Abstain when the two tests agree. -/
def read (below : C → Bool) (z : C) : Option Bool :=
  if below z = below (P.conj z) then none else some (below z)

omit [Std.Associative (α := C) (· * ·)] [Std.Commutative (α := C) (· * ·)] in
/-- Conjugation exchanges answers and preserves ties. -/
theorem read_conj (below : C → Bool) (z : C) :
    P.read below (P.conj z) = (P.read below z).map Bool.not := by
  unfold read
  rw [P.conj_conj]
  cases below z <;> cases below (P.conj z) <;> rfl

/-- The two images may be shifted independently. We assume that the
unshifted reference has a definite bit and orient the codebook accordingly. -/
theorem both_bits (u v p q : C) (pUnit : p * P.conj p = P.one)
    (qUnit : q * P.conj q = P.one) (below : C → Bool)
    (known : P.read below (P.entry u v) = some true) :
    P.read below (P.entry (p * u) (p * p * v)) = some true ∧
    P.read below (P.entry (q * P.conj u) (q * q * P.conj v)) = some false := by
  rw [P.shift_entry _ _ _ pUnit, P.turn_entry _ _ _ qUnit, P.read_conj, known]
  exact ⟨rfl, rfl⟩

end PhaseModel

/-! ## Fixed-line counterexample

Each number is the sum of one row in six.json. Reversing both axes
reverses the row totals. Because the first row is empty in each orientation,
a left rotation of this list by one row moves the label up without clipping.
-/

def sixRows : List Nat :=
  [0, 0, 678, 1255, 1569, 1578, 1422, 1303, 1223, 1152, 1652, 3020,
   3475, 3785, 2864, 2283, 2001, 1818, 1806, 1861, 2012, 2375, 3302,
   3024, 2359, 992, 0, 0]

def nineRows := sixRows.reverse

def ink (rows : List Nat) : Nat × Nat :=
  ((rows.take 14).sum, (rows.drop 14).sum)

def inkBit (rows : List Nat) : Option Bool :=
  let (top, bottom) := ink rows
  if top = bottom then none else some (decide (top < bottom))

theorem ink_counts :
    ink sixRows = (22112, 26697) ∧ ink nineRows = (26697, 22112) ∧
    ink (sixRows.rotateLeft 1) = (24976, 23833) ∧
    ink (nineRows.rotateLeft 1) = (30482, 18327) := by decide

theorem one_pixel_failure :
    inkBit sixRows = some true ∧ inkBit nineRows = some false ∧
    inkBit (sixRows.rotateLeft 1) = some false ∧
    inkBit (nineRows.rotateLeft 1) = some false := by decide

/-- Horizontal circular shifts preserve each row sum. On the row totals,
only zero vertical rotation keeps both fixed-line answers correct. -/
def fixedSuccess (k : Nat) : Bool :=
  inkBit (sixRows.rotateLeft k) == some true &&
  inkBit (nineRows.rotateLeft k) == some false

set_option maxRecDepth 4096 in
set_option maxHeartbeats 800000 in
theorem fixed_sweep :
    (List.range 28).filter fixedSuccess = [0] := by decide

end OneBit
