/-
Evidence Kernel: prototype of Lean-checked reasoning about empirical claims.
Core Lean 4 only (no Mathlib, no `native_decide`, no new axioms).

Lean never checks that a premise is TRUE of the world. It checks that a verdict
follows from named premises. Every empirical premise is an explicit hypothesis.
-/
namespace EvidenceKernel

/-! ## 0. The verdicts -/

/-- `W`: possible worlds. `E`: worlds the evidence allows. `C`: worlds where the claim holds. -/
def Forced {W : Type} (E C : W → Prop) : Prop := (∃ w, E w) ∧ ∀ w, E w → C w
def Refuted {W : Type} (E C : W → Prop) : Prop := (∃ w, E w) ∧ ∀ w, E w → ¬ C w
def Underdetermined {W : Type} (E C : W → Prop) : Prop :=
  (∃ w, E w ∧ C w) ∧ (∃ w, E w ∧ ¬ C w)
def Conflict {W : Type} (E : W → Prop) : Prop := ¬ ∃ w, E w

/-- Every claim gets one of the four verdicts. -/
theorem verdict_exhaustive {W : Type} (E C : W → Prop) :
    Forced E C ∨ Refuted E C ∨ Underdetermined E C ∨ Conflict E := by
  by_cases h : ∃ w, E w
  · by_cases hc : ∃ w, E w ∧ C w
    · by_cases hn : ∃ w, E w ∧ ¬ C w
      · exact .inr (.inr (.inl ⟨hc, hn⟩))
      · exact .inl ⟨h, fun w hw => Classical.byContradiction fun k => hn ⟨w, hw, k⟩⟩
    · exact .inr (.inl ⟨h, fun w hw k => hc ⟨w, hw, k⟩⟩)
  · exact .inr (.inr (.inr h))

/-- An underdetermined claim is not forced: no argument from `E` alone can settle it. -/
theorem underdetermined_not_forced {W : Type} {E C : W → Prop}
    (h : Underdetermined E C) : ¬ Forced E C ∧ ¬ Refuted E C :=
  ⟨fun f => let ⟨w, hw, hn⟩ := h.2; hn (f.2 w hw),
   fun r => let ⟨w, hw, hc⟩ := h.1; r.2 w hw hc⟩

/-! ## 1. Error budget
If a conclusion follows from premises, it fails in at most as many weighted worlds as
the premises do in total. No independence assumption is needed. -/

/-- Total weight of the worlds (weight, world) where `bad` holds. -/
def mass {W : Type} (Ω : List (Nat × W)) (bad : W → Bool) : Nat :=
  match Ω with
  | [] => 0
  | (m, w) :: t => (if bad w then m else 0) + mass t bad

theorem mass_mono {W : Type} (Ω : List (Nat × W)) (p q : W → Bool)
    (h : ∀ w, p w = true → q w = true) : mass Ω p ≤ mass Ω q := by
  induction Ω with
  | nil => simp [mass]
  | cons a t ih =>
    obtain ⟨m, w⟩ := a
    have := h w
    simp only [mass]
    cases hp : p w <;> cases hq : q w <;> simp_all <;> omega

theorem mass_or {W : Type} (Ω : List (Nat × W)) (p q : W → Bool) :
    mass Ω (fun w => p w || q w) ≤ mass Ω p + mass Ω q := by
  induction Ω with
  | nil => simp [mass]
  | cons a t ih =>
    obtain ⟨m, w⟩ := a
    simp only [mass]
    by_cases hp : p w = true <;> by_cases hq : q w = true <;> simp [hp, hq] <;> omega

/-- Two premises `P`, `Q` that entail `C`: failure of `C` costs at most the sum. -/
theorem error_budget {W : Type} (Ω : List (Nat × W)) (P Q C : W → Bool)
    (h : ∀ w, P w = true → Q w = true → C w = true) :
    mass Ω (fun w => !C w) ≤ mass Ω (fun w => !P w) + mass Ω (fun w => !Q w) := by
  refine Nat.le_trans (mass_mono Ω _ (fun w => !P w || !Q w) ?_) (mass_or Ω _ _)
  intro w hw
  have := h w
  cases hP : P w <;> cases hQ : Q w <;> simp_all

/-! ## 2. Archaeology: the date of the Thera (Santorini) eruption
Years are BCE, so a LARGER number is EARLIER. Premises quoted from Pearson et al. 2023,
Sci. Rep., doi:10.1038/s41598-023-33696-w, and the 2006 range from Friedrich et al. 2006. -/

namespace Thera
abbrev Friedrich2006 (y : Nat) : Prop := 1600 ≤ y ∧ y ≤ 1627      -- 95.4 % range
abbrev Therasia2023 (y : Nat) : Prop := 1510 ≤ y ∧ y ≤ 1610       -- 95.4 % range, no offset
/-- "The eruption is after the start of the New Kingdom", which began in year `s`. -/
abbrev AfterNewKingdom (s y : Nat) : Prop := y < s
/-- Ice-core sulfate candidates: 1611, 1562-1555, c. 1538 BCE. -/
abbrev IceCore (y : Nat) : Prop := y = 1611 ∨ (1555 ≤ y ∧ y ≤ 1562) ∨ y = 1538

/-- The 2006 range conflicts with the archaeology even for a New Kingdom starting in 1570. -/
theorem friedrich_conflict (s : Nat) (hs : s ≤ 1600) :
    Conflict fun y => Friedrich2006 y ∧ AfterNewKingdom s y := by
  rintro ⟨y, h, k⟩; simp only [Friedrich2006, AfterNewKingdom] at h k; omega

/-- With the 2023 range instead, a conventional start (1540) forces the 1538 candidate... -/
theorem therasia_forces_1538 :
    Forced (fun y => Therasia2023 y ∧ AfterNewKingdom 1540 y ∧ IceCore y) (· = 1538) := by
  refine ⟨⟨1538, by simp [Therasia2023, AfterNewKingdom, IceCore]⟩, ?_⟩
  rintro y ⟨h, k, i⟩; simp only [Therasia2023, AfterNewKingdom, IceCore] at h k i; omega

/-- ...but a high start (1560) makes the same claim provably undecidable from this evidence. -/
theorem therasia_underdetermined :
    Underdetermined (fun y => Therasia2023 y ∧ AfterNewKingdom 1560 y ∧ IceCore y) (· = 1538) :=
  ⟨⟨1538, by simp [Therasia2023, AfterNewKingdom, IceCore]⟩,
   ⟨1557, by simp [Therasia2023, AfterNewKingdom, IceCore]⟩⟩

/-- Fragility: radiocarbon alone excludes 1611 by ONE year. Widen by 1 and it is back. -/
theorem excludes_1611 : ¬ Therasia2023 1611 := by simp [Therasia2023]
theorem fragile_1611 : (1510 - 1 ≤ 1611 ∧ 1611 ≤ 1610 + 1) := by omega
end Thera

/-! ## 3. DNA and manuscripts: one theorem, two fields
A lineage is its path from the root of a branching history (a genealogy, or a stemma of
copies). A variant arises once, on one branch, and is inherited without mixing. -/

namespace Tree
abbrev Lineage := List Nat
/-- A one-origin variant: the branch where it arose, and which state counts as "1". -/
structure Variant where
  origin : Lineage
  flipped : Bool
def Variant.carried (v : Variant) (x : Lineage) : Bool :=
  (v.origin.isPrefixOf x) != v.flipped

/-- **Four-gamete theorem.** Two one-origin variants on a tree never show all four
combinations. Seeing all four proves recombination or repeated mutation (DNA), or
contamination or coincident error (manuscripts), whatever the tree was. -/
theorem four_gamete (u v : Variant) (a b c d : Lineage)
    (h11 : u.carried a = true ∧ v.carried a = true)
    (h10 : u.carried b = true ∧ v.carried b = false)
    (h01 : u.carried c = false ∧ v.carried c = true)
    (h00 : u.carried d = false ∧ v.carried d = false) : False := by
  -- whatever the polarity, some lineage descends from both origins, one from each alone
  have key : ∀ (p q x y z : Lineage),
      p.isPrefixOf x = true → q.isPrefixOf x = true →
      p.isPrefixOf y = true → q.isPrefixOf y = false →
      p.isPrefixOf z = false → q.isPrefixOf z = true → False := by
    intro p q x y z px qx py qy pz qz
    rw [List.isPrefixOf_iff_prefix] at px qx py qz
    have ny : ¬ q <+: y := by rw [← List.isPrefixOf_iff_prefix]; simp [qy]
    have nz : ¬ p <+: z := by rw [← List.isPrefixOf_iff_prefix]; simp [pz]
    rcases List.prefix_or_prefix_of_prefix px qx with h | h
    · exact nz (h.trans qz)
    · exact ny (h.trans py)
  obtain ⟨p, f⟩ := u
  obtain ⟨q, g⟩ := v
  simp only [Variant.carried] at h11 h10 h01 h00
  cases f <;> cases g <;> simp at h11 h10 h01 h00
  · exact key p q a b c (by simpa using h11.1) (by simpa using h11.2) (by simpa using h10.1) (by simpa using h10.2) (by simpa using h01.1) (by simpa using h01.2)
  · exact key p q b a d (by simpa using h10.1) (by simpa using h10.2) (by simpa using h11.1) (by simpa using h11.2) (by simpa using h00.1) (by simpa using h00.2)
  · exact key p q c d a (by simpa using h01.1) (by simpa using h01.2) (by simpa using h00.1) (by simpa using h00.2) (by simpa using h11.1) (by simpa using h11.2)
  · exact key p q d c b (by simpa using h00.1) (by simpa using h00.2) (by simpa using h01.1) (by simpa using h01.2) (by simpa using h10.1) (by simpa using h10.2)
end Tree

/-! ## 4. DNA: the genetic code as a refutation engine -/

namespace Code
inductive N | T | C | A | G deriving DecidableEq, Repr
def bases : List N := [.T, .C, .A, .G]
def idx : N → Nat | .T => 0 | .C => 1 | .A => 2 | .G => 3
/-- NCBI translation table 1 in TCAG order; `*` is stop. -/
def table : List Char :=
  "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG".toList
abbrev Codon := N × N × N
def aa (c : Codon) : Char := table.getD (16 * idx c.1 + 4 * idx c.2.1 + idx c.2.2) '?'
def codons : List Codon :=
  bases.flatMap fun a => bases.flatMap fun b => bases.map fun c => (a, b, c)
def dist (c d : Codon) : Nat :=
  (if c.1 = d.1 then 0 else 1) + (if c.2.1 = d.2.1 then 0 else 1) + (if c.2.2 = d.2.2 then 0 else 1)
/-- One-letter codes reachable from a codon by changing exactly one base. -/
def snvTo (c : Codon) (x : Char) : List Codon := codons.filter fun d => dist c d = 1 ∧ aa d = x

/-- Sickle-cell codon GAG (Glu): exactly one single-base change gives Val, namely GTG. -/
theorem sickle_unique : snvTo (.G, .A, .G) 'V' = [(.G, .T, .G)] := by decide
/-- No single-base change turns any Met codon into Trp: such a report is refuted. -/
theorem met_trp_needs_two :
    ∀ c ∈ codons, ∀ d ∈ codons, aa c = 'M' → aa d = 'W' → 2 ≤ dist c d := by
  decide +kernel
end Code

/-! ## 5. Proteins: what a mass spectrum cannot tell you
Monoisotopic residue masses in units of 10⁻⁵ Da. -/

namespace Mass
def residues : List (Char × Nat) :=
  [('G', 5702146), ('A', 7103711), ('S', 8703203), ('P', 9705276), ('V', 9906841),
   ('T', 10104768), ('C', 10300919), ('L', 11308406), ('I', 11308406), ('N', 11404293),
   ('D', 11502694), ('Q', 12805858), ('K', 12809496), ('E', 12904259), ('M', 13104049),
   ('H', 13705891), ('F', 14706841), ('R', 15610111), ('Y', 16306333), ('W', 18607931)]
/-- All one- and two-residue explanations (unordered) of mass `m` within `tol`. -/
def explain (m tol : Nat) : List String :=
  let ok x := decide (x ≤ m + tol ∧ m ≤ x + tol)
  (residues.filter fun r => ok r.2).map (fun r => String.ofList [r.1]) ++
  (residues.flatMap fun r => (residues.filter fun s => r.2 ≤ s.2 ∧ r.1 ≤ s.1 ∨ r.2 < s.2).filterMap
    fun s => if ok (r.2 + s.2) then some (String.ofList [r.1, s.1]) else none)

/-- Gap of 128.05858 Da at ±0.00128 Da (10 ppm): Lys is excluded; Gln and Gly+Ala both fit. -/
theorem gap128 : explain 12805858 128 = ["Q", "GA"] := by decide
/-- At ±0.05 Da the same peak also admits Lys. -/
theorem gap128_lowres : explain 12805858 5000 = ["Q", "K", "GA"] := by decide
/-- Sum of residue masses of a peptide (an unknown letter counts 0). -/
def total (pep : List Char) : Nat := (pep.map fun c => (residues.lookup c).getD 0).sum
def swapLI (c : Char) : Char := if c = 'L' then 'I' else if c = 'I' then 'L' else c
/-- Swapping every Leu and Ile leaves the mass of ANY peptide unchanged, so no intact-mass
measurement, at any precision, can tell the two sequences apart. -/
theorem leu_ile (pep : List Char) : total (pep.map swapLI) = total pep := by
  have h : ∀ c, (residues.lookup (swapLI c)).getD 0 = (residues.lookup c).getD 0 := by
    intro c
    by_cases h1 : c = 'L'
    · subst h1; decide
    · by_cases h2 : c = 'I'
      · subst h2; decide
      · simp [swapLI, h1, h2]
  simp only [total, List.map_map]
  congr 1
  exact List.map_congr_left fun c _ => h c
end Mass

end EvidenceKernel

open EvidenceKernel in
#print axioms verdict_exhaustive
#print axioms EvidenceKernel.error_budget
#print axioms EvidenceKernel.Thera.friedrich_conflict
#print axioms EvidenceKernel.Thera.therasia_forces_1538
#print axioms EvidenceKernel.Thera.therasia_underdetermined
#print axioms EvidenceKernel.Tree.four_gamete
#print axioms EvidenceKernel.Code.sickle_unique
#print axioms EvidenceKernel.Code.met_trp_needs_two
#print axioms EvidenceKernel.Mass.gap128
#print axioms EvidenceKernel.Mass.gap128_lowres
#print axioms EvidenceKernel.Mass.leu_ile
