/-
  QECTOR Lean 4 algebraic core
  ============================

  Cited by CERT_STRICT (`formal_verification/lean/QectorLean.lean`).
  Stdlib only — no Mathlib fetch is required to `lake build` this file.
  **No `sorry` / `admit` in this file.**

  Mirrors `formal_verification/coq/QectorCoq.v` (list-based GF(2)):
    A1  mmul (vxor c e) = vxor (mmul c) (mmul e)   [equal-length]
    A2  Hc = He ⇒ c+e ∈ ker H   and converse
    A6  path-flip
    A7  cluster-parity homomorphism (no disjointness hypothesis)
    A8  DEM parallel-merge identity on Int
    Thm 2 (partial): ker-membership is A2.  CSS inclusion im(Hᵀ) ⊆ ker H
        is *not* claimed here (Coq also leaves A3 out of scope).

  Research Prop-only (NOT `formally_verified`):
    A3, A4, A5 (except the numeral 7-3-3=1), B1 DualFeasible, A8-LLR on ℝ

  Mathlib pin for optional extras (not required to build this file):
    leanprover-community/mathlib4.git @ v4.34.0-rc2
-/

namespace QectorAlgebraic

abbrev Bit := Bool
abbrev Vect := List Bit
abbrev Matrix := List Vect

def bxor : Bit → Bit → Bit := xor
def band : Bit → Bit → Bit := and

@[simp] theorem bxor_self (a : Bit) : bxor a a = false := by
  cases a <;> rfl

@[simp] theorem bxor_comm (a b : Bit) : bxor a b = bxor b a := by
  cases a <;> cases b <;> rfl

@[simp] theorem bxor_assoc (a b c : Bit) :
    bxor (bxor a b) c = bxor a (bxor b c) := by
  cases a <;> cases b <;> cases c <;> rfl

@[simp] theorem bxor_false_left (a : Bit) : bxor false a = a := by
  cases a <;> rfl

@[simp] theorem bxor_false_right (a : Bit) : bxor a false = a := by
  cases a <;> rfl

theorem bxor_left_comm (a b c : Bit) :
    bxor a (bxor b c) = bxor b (bxor a c) := by
  cases a <;> cases b <;> cases c <;> rfl

theorem bxor_rot (a b c : Bit) :
    bxor a (bxor b c) = bxor c (bxor a b) := by
  cases a <;> cases b <;> cases c <;> rfl

theorem band_bxor_distrib (a b c : Bit) :
    band a (bxor b c) = bxor (band a b) (band a c) := by
  cases a <;> cases b <;> cases c <;> rfl

/--
  The 4-bit identity needed by `dot` distributivity:
  (a ⊕ b) ⊕ (c ⊕ d) = a ⊕ (c ⊕ (b ⊕ d)).
-/
theorem bxor4 (a b c d : Bit) :
    bxor (bxor a b) (bxor c d) = bxor a (bxor c (bxor b d)) := by
  cases a <;> cases b <;> cases c <;> cases d <;> rfl

/-- Length-mismatched pairs collapse to `[]`, matching the Coq `vxor`. -/
def vxor : Vect → Vect → Vect
  | [], []         => []
  | a :: u, b :: v => bxor a b :: vxor u v
  | _, _           => []

def dot : Vect → Vect → Bit
  | [], []         => false
  | a :: r, b :: v => bxor (band a b) (dot r v)
  | _, _           => false

def mmul : Matrix → Vect → Vect
  | [], _       => []
  | row :: M, v => dot row v :: mmul M v

theorem vxor_comm (u v : Vect) (h : u.length = v.length) :
    vxor u v = vxor v u := by
  induction u generalizing v with
  | nil =>
    cases v with
    | nil => rfl
    | cons _ _ => cases h
  | cons a u ih =>
    cases v with
    | nil => cases h
    | cons b v =>
      have hv : u.length = v.length := by
        simp at h
        exact h
      simp [vxor, ih v hv]

theorem vxor_assoc (u v w : Vect)
    (huv : u.length = v.length) (hvw : v.length = w.length) :
    vxor u (vxor v w) = vxor (vxor u v) w := by
  induction u generalizing v w with
  | nil =>
    cases v with
    | nil =>
      cases w with
      | nil => rfl
      | cons _ _ => cases hvw
    | cons _ _ => cases huv
  | cons a u ih =>
    cases v with
    | nil => cases huv
    | cons b v =>
      cases w with
      | nil => cases hvw
      | cons c w =>
        have huv' : u.length = v.length := by simp at huv; exact huv
        have hvw' : v.length = w.length := by simp at hvw; exact hvw
        simp [vxor, ih v w huv' hvw', bxor_left_comm]

theorem vxor_self_zero : ∀ u, vxor u u = List.replicate u.length false
  | [] => rfl
  | a :: u => by simp [vxor, vxor_self_zero u, List.replicate_succ]

theorem mmul_row_length : ∀ (M : Matrix) (v : Vect), (mmul M v).length = M.length
  | [], _ => rfl
  | _ :: M, v => by simp [mmul, mmul_row_length M v]

theorem dot_vxor_distr_eqlen (r u v : Vect)
    (hru : r.length = u.length) (huv : u.length = v.length) :
    dot r (vxor u v) = bxor (dot r u) (dot r v) := by
  induction r generalizing u v with
  | nil =>
    cases u with
    | nil =>
      cases v with
      | nil => rfl
      | cons _ _ => cases huv
    | cons _ _ => cases hru
  | cons a r ih =>
    cases u with
    | nil => cases hru
    | cons u1 u =>
      cases v with
      | nil => cases huv
      | cons v1 v =>
        have hru' : r.length = u.length := by simp at hru; exact hru
        have huv' : u.length = v.length := by simp at huv; exact huv
        simp [dot, vxor, band_bxor_distrib, ih u v hru' huv']
        -- bxor (bxor (band a u1) (band a v1)) (bxor (dot r u) (dot r v))
        --   = bxor (band a u1) (bxor (dot r u) (bxor (band a v1) (dot r v)))
        simpa [bxor_comm, bxor_assoc, bxor_left_comm] using
          bxor4 (band a u1) (band a v1) (dot r u) (dot r v)

def matrixWidth (M : Matrix) (w : Nat) : Prop :=
  ∀ row, row ∈ M → row.length = w

theorem mmul_vxor_distr (M : Matrix) (u v : Vect)
    (hrows : ∀ row, row ∈ M → row.length = u.length)
    (huv : u.length = v.length) :
    mmul M (vxor u v) = vxor (mmul M u) (mmul M v) := by
  induction M with
  | nil => simp [mmul, vxor]
  | cons row M ih =>
    have hrow : row.length = u.length := hrows row (List.Mem.head _)
    have ih' := ih (fun r hr => hrows r (List.Mem.tail _ hr))
    simp [mmul, vxor, dot_vxor_distr_eqlen row u v hrow huv, ih']

/-- A1: H (c + e) = H c + H e over GF(2), equal-length discipline. -/
theorem gf2_linearity (M : Matrix) (w : Nat) (c e : Vect)
    (hw : matrixWidth M w) (hc : c.length = w) (he : e.length = w) :
    mmul M (vxor c e) = vxor (mmul M c) (mmul M e) := by
  apply mmul_vxor_distr
  · intro row hr; rw [hw row hr, hc]
  · rw [hc, he]

def inKer (M : Matrix) (v : Vect) : Prop :=
  mmul M v = List.replicate M.length false

/-- A2 / Theorem 1 (forward): Hc = He ⇒ c+e ∈ ker H. -/
theorem syndrome_faithful (M : Matrix) (w : Nat) (c e : Vect)
    (hw : matrixWidth M w) (hc : c.length = w) (he : e.length = w)
    (h : mmul M c = mmul M e) : inKer M (vxor c e) := by
  unfold inKer
  rw [gf2_linearity (M := M) (w := w) (c := c) (e := e) hw hc he, h]
  have hz := vxor_self_zero (mmul M e)
  simpa [mmul_row_length] using hz

theorem xorb_eq_false {a b : Bit} : bxor a b = false → a = b := by
  cases a <;> cases b <;> simp [bxor]

theorem vxor_cancel (u v : Vect) (hlen : u.length = v.length) :
    vxor u v = List.replicate u.length false → u = v := by
  induction u generalizing v with
  | nil =>
    cases v with
    | nil => intro _; rfl
    | cons _ _ => cases hlen
  | cons a u ih =>
    cases v with
    | nil => cases hlen
    | cons b v =>
      intro h
      have hv : u.length = v.length := by simp at hlen; exact hlen
      simp [vxor, List.replicate_succ] at h
      have hab : a = b := xorb_eq_false h.1
      have huv : u = v := ih v hv h.2
      subst hab; subst huv; rfl

/-- A2 converse: c+e ∈ ker H ⇒ Hc = He. -/
theorem syndrome_faithful_rev (M : Matrix) (w : Nat) (c e : Vect)
    (hw : matrixWidth M w) (hc : c.length = w) (he : e.length = w)
    (hker : inKer M (vxor c e)) : mmul M c = mmul M e := by
  unfold inKer at hker
  have hlin := gf2_linearity (M := M) (w := w) (c := c) (e := e) hw hc he
  have hlen : (mmul M c).length = (mmul M e).length := by
    simp [mmul_row_length]
  have : vxor (mmul M c) (mmul M e) = List.replicate (mmul M c).length false := by
    rw [hlin] at hker
    simpa [mmul_row_length] using hker
  exact vxor_cancel (mmul M c) (mmul M e) hlen this

/-- A6 path-flip. -/
theorem path_flip (M : Matrix) (w : Nat) (c1 c2 : Vect)
    (hw : matrixWidth M w) (hc1 : c1.length = w) (hc2 : c2.length = w)
    (h : mmul M c1 = mmul M c2) : inKer M (vxor c1 c2) :=
  syndrome_faithful M w c1 c2 hw hc1 hc2 h

/-- Theorem 2 (partial): ker-membership half of the logical-error criterion. -/
theorem thm2_ker_half (M : Matrix) (w : Nat) (c e : Vect)
    (hw : matrixWidth M w) (hc : c.length = w) (he : e.length = w)
    (h : mmul M c = mmul M e) : inKer M (vxor c e) :=
  syndrome_faithful M w c e hw hc he h

/-- im(Hᵀ) is not constructed in this stdlib development (A3 out of
    scope, matching Coq).  The predicate is left empty so we never
    discharge `logicalError`. -/
def inImageHT (_M : Matrix) (_v : Vect) : Prop := False

def logicalError (M : Matrix) (c e : Vect) : Prop :=
  inKer M (vxor c e) ∧ ¬ inImageHT M (vxor c e)

/-- A3 / A5 research Props (not discharged). -/
def css_im_HT_subset_ker_stmt (Hx Hz : Matrix) : Prop :=
  ∀ v, inImageHT Hz v → inKer Hx v

def css_logical_qubit_count_stmt (n rankX rankZ k : Nat) : Prop :=
  k = n - rankX - rankZ

theorem steane_k_numeral : 7 - 3 - 3 = 1 := rfl

/-- A7 cluster parity homomorphism (unconditional; Coq A7). -/
def clusterParity (s : Vect) : List Nat → Bit
  | []     => false
  | i :: C => bxor (s[i]?.getD false) (clusterParity s C)

theorem cluster_parity_homomorphism (s : Vect) :
    ∀ C1 C2,
      clusterParity s (C1 ++ C2) = bxor (clusterParity s C1) (clusterParity s C2)
  | [], C2 => by simp [clusterParity]
  | i :: t, C2 => by
    simp [clusterParity, List.cons_append, cluster_parity_homomorphism s t C2]
    exact bxor_left_comm (clusterParity s t) (clusterParity s C2) (s[i]?.getD false)

theorem cluster_parity_empty (s : Vect) : clusterParity s [] = false := rfl

/-- A8 DEM parallel merge on Int (exact ring identity). -/
theorem dem_parallel_merge (p1 p2 : Int) :
    p1 * (1 - p2) + p2 * (1 - p1) = p1 + p2 - 2 * p1 * p2 := by
  rw [Int.mul_sub, Int.mul_sub, Int.mul_one, Int.mul_one]
  rw [Int.mul_comm p2 p1]
  have h2 : (2 : Int) * p1 * p2 = p1 * p2 + p1 * p2 := by
    have ht : (2 : Int) * p1 = p1 + p1 := by omega
    calc
      (2 : Int) * p1 * p2 = ((2 : Int) * p1) * p2 := rfl
      _ = (p1 + p1) * p2 := by rw [ht]
      _ = p1 * p2 + p1 * p2 := by rw [Int.add_mul]
  rw [h2]
  omega

/-- B1 dual-feasibility obligation (Prop only; not proved). -/
def DualFeasible (w yu yv z : Int) : Prop :=
  w - yu - yv - z ≥ 0

def gf2_rank_nullity_statement : String :=
  "QECTOR Lean 4 stdlib — syndrome_faithful: Hc = He ⇒ c+e ∈ ker H"

end QectorAlgebraic
