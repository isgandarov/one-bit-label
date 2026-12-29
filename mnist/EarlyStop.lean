import Std

/-!
Each tree casts one vote. A strict lead is safe if the runner-up cannot
tie even by receiving all remaining votes. This checks the vote arithmetic.
The benchmark checks the tree outputs and measures elapsed time separately.
-/

namespace EarlyStop

section General

variable {Label : Type} [DecidableEq Label]

/-- The tally after a list of additional votes. -/
def finish (votes : Label → Nat) (rest : List Label) (d : Label) : Nat :=
  votes d + rest.count d

/-- A sufficient lead survives every possible assignment of the remaining votes. -/
theorem strictStop (votes : Label → Nat) (winner : Label) (rest : List Label)
    (gap : ∀ d, d ≠ winner → votes d + rest.length < votes winner) :
    ∀ d, d ≠ winner → finish votes rest d < finish votes rest winner := by
  intro d hd
  calc
    finish votes rest d ≤ votes d + rest.length :=
      Nat.add_le_add_left (List.count_le_length d rest) _
    _ < votes winner := gap d hd
    _ ≤ finish votes rest winner := Nat.le_add_right _ _

/-- With unrestricted future votes this condition is also necessary for a
    guaranteed strict win. In the reverse direction, give every vote to d. -/
theorem strictStop_iff (votes : Label → Nat) (winner : Label) (n : Nat) :
    (∀ d, d ≠ winner → votes d + n < votes winner) ↔
    (∀ rest : List Label, rest.length = n →
      ∀ d, d ≠ winner → finish votes rest d < finish votes rest winner) := by
  constructor
  · intro gap rest size
    apply strictStop
    rw [size]
    exact gap
  · intro wins d hd
    have h := wins (List.replicate n d) (List.length_replicate n d) d hd
    simpa [finish, List.count_replicate, hd] using h

end General

/-! ## MNIST test index 3721 (zero-based)

After 56 of 101 trees, digit 7 has 54 votes. Digits 3 and 9 have one
vote each. Every other digit has zero. There are 45 votes left.
-/

abbrev Digit := Fin 10

def current (d : Digit) : Nat :=
  if d = 7 then 54 else if d = 3 ∨ d = 9 then 1 else 0

/-- The final comparison shown in the video. -/
theorem sevenWins (seven rival : Nat)
    (locked : 54 ≤ seven)
    (cap : rival ≤ 46) :
    rival < seven := by
  omega

theorem worstRival :
    (∀ d : Digit, d ≠ 7 → current d + 45 ≤ 46) ∧
    current 9 + 45 = 46 := by
  decide +kernel

/-- Apply the general rule to the recorded tally and any 45 further votes. -/
theorem allRivals (rest : List Digit) (size : rest.length = 45) :
    ∀ d, d ≠ 7 → finish current rest d < finish current rest 7 := by
  apply strictStop
  intro d hd
  rw [size]
  exact sevenWins _ _ (by decide) (worstRival.1 d hd)

#print axioms strictStop
#print axioms strictStop_iff
#print axioms sevenWins
#print axioms worstRival
#print axioms allRivals

end EarlyStop
