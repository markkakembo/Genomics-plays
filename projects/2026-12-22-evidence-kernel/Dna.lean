import EvidenceKernel
/-!
DNA checker. Part 1: does a reported DNA change produce the reported protein change?
Part 2: edit distance between sequences, with a proof that no cheaper edit exists.
Core Lean only.
-/
namespace EvidenceKernel.Dna
open EvidenceKernel.Code (N aa)

abbrev Seq := List N
def ofChar : Char → Option N
  | 'T' => some .T | 'C' => some .C | 'A' => some .A | 'G' => some .G | _ => none
def seq (s : String) : Seq := s.toList.filterMap ofChar

/-! ### Part 1: variant reports -/

/-- Translate from the first base up to (not including) the first stop codon.
`none` if the reading frame runs out without a stop. -/
def protein : Seq → Option (List Char)
  | a :: b :: c :: rest =>
    if aa (a, b, c) = '*' then some [] else (protein rest).map (aa (a, b, c) :: ·)
  | _ => none

/-- Replace `del` (which must really be there) by `ins` at 1-based coding position `pos`. -/
structure Edit where
  pos : Nat
  del : Seq
  ins : Seq
deriving DecidableEq, Repr
def Edit.Fits (e : Edit) (s : Seq) : Prop :=
  1 ≤ e.pos ∧ (s.drop (e.pos - 1)).take e.del.length = e.del ∧ e.pos - 1 + e.del.length ≤ s.length
def Edit.apply (e : Edit) (s : Seq) : Seq :=
  s.take (e.pos - 1) ++ e.ins ++ s.drop (e.pos - 1 + e.del.length)
instance (e : Edit) (s : Seq) : Decidable (e.Fits s) := by unfold Edit.Fits; infer_instance

/-- Protein-level claims, 1-based positions, one-letter residues. -/
inductive Effect
  /-- residue `r` at `p` becomes `a`; nothing else changes -/
  | missense (p : Nat) (r a : Char)
  /-- residue `r` at `p` becomes a stop -/
  | nonsense (p : Nat) (r : Char)
  /-- the protein is unchanged, and residue `p` is `r` -/
  | silent (p : Nat) (r : Char)
  /-- first changed residue is `r` at `p`, now `a`; the new stop is the `n`-th codon from there -/
  | frameshift (p : Nat) (r a : Char) (n : Nat)
deriving DecidableEq, Repr

/-- What each claim says about the reference protein `P` and the mutant protein `Q`. -/
def Effect.Describes (P Q : List Char) : Effect → Prop
  | .missense p r a => 1 ≤ p ∧ P[p-1]? = some r ∧ r ≠ a ∧ Q = P.set (p-1) a
  | .nonsense p r => 1 ≤ p ∧ P[p-1]? = some r ∧ Q = P.take (p-1)
  | .silent p r => 1 ≤ p ∧ P[p-1]? = some r ∧ Q = P
  | .frameshift p r a n => 1 ≤ p ∧ 2 ≤ n ∧ P[p-1]? = some r ∧ Q[p-1]? = some a ∧ r ≠ a ∧
      Q.take (p-1) = P.take (p-1) ∧ Q.length + 1 = p - 1 + n
instance (P Q : List Char) (f : Effect) : Decidable (f.Describes P Q) := by
  cases f <;> unfold Effect.Describes <;> infer_instance

/-- A length change that is not a multiple of three. -/
def Edit.Shifts (e : Edit) : Prop := e.del.length % 3 ≠ e.ins.length % 3
instance (e : Edit) : Decidable e.Shifts := by unfold Edit.Shifts; infer_instance
def Effect.isShift : Effect → Bool | .frameshift .. => true | _ => false

/-- The DNA change fits the reference and yields exactly the stated protein change. -/
def Report (ref : Seq) (e : Edit) (f : Effect) : Prop :=
  e.Fits ref ∧ (f.isShift = true → e.Shifts) ∧
  match protein ref, protein (e.apply ref) with
  | some P, some Q => f.Describes P Q
  | _, _ => False
instance (ref : Seq) (e : Edit) (f : Effect) : Decidable (Report ref e f) := by
  unfold Report; cases protein ref <;> cases protein (e.apply ref) <;> infer_instance

/-- Two missense claims about the same DNA change cannot both be right. -/
theorem missense_unique {P Q : List Char} {p q : Nat} {r a s b : Char}
    (h : (Effect.missense p r a).Describes P Q) (k : (Effect.missense q s b).Describes P Q) :
    p = q ∧ r = s ∧ a = b := by
  obtain ⟨hp, hr, hra, hQ⟩ := h
  obtain ⟨kq, ks, ksb, kQ⟩ := k
  have hlt : p - 1 < P.length := (List.getElem?_eq_some_iff.mp hr).1
  have e1 : Q[p-1]? = some a := by rw [hQ]; simp [hlt]
  by_cases e : q - 1 = p - 1
  · have : p = q := by omega
    subst this
    rw [kQ] at e1; simp [hlt] at e1
    rw [hr] at ks; simp at ks
    exact ⟨rfl, ks, e1.symm⟩
  · rw [kQ, List.getElem?_set_ne e, hr] at e1
    simp at e1; exact absurd e1 hra

/-- Every single-base substitution at codon `p` (coding positions 3p-2 … 3p). -/
def codonSnvs (ref : Seq) (p : Nat) : List Edit :=
  [3*p-2, 3*p-1, 3*p].flatMap fun i => match ref[i-1]? with
    | some b => (Code.bases.filter (· ≠ b)).map fun x => ⟨i, [b], [x]⟩
    | none => []
/-- The single-base changes in codon `p` that explain a protein claim. -/
def explains (ref : Seq) (p : Nat) (f : Effect) : List Edit :=
  (codonSnvs ref p).filter fun e => decide (Report ref e f)

/-! ### Part 2: certified edit distance -/

/-- `Edits s t n`: `s` can be turned into `t` with `n` substitutions, insertions, deletions. -/
inductive Edits : Seq → Seq → Nat → Prop
  | nil : Edits [] [] 0
  | keep {s t n} (x : N) : Edits s t n → Edits (x :: s) (x :: t) n
  | sub {s t n} (x y : N) : Edits s t n → Edits (x :: s) (y :: t) (n + 1)
  | del {s t n} (x : N) : Edits s t n → Edits (x :: s) t (n + 1)
  | ins {s t n} (y : N) : Edits s t n → Edits s (y :: t) (n + 1)

/-- Distances from `x :: s` to every suffix of `t`, given those from `s` (`prev`). -/
def nextRow (x : N) : Seq → List Nat → List Nat
  | [], prev => [prev.headD 0 + 1]
  | y :: t, prev =>
    let rest := nextRow x t prev.tail
    (if x = y then prev.tail.headD 0
     else 1 + min (prev.tail.headD 0) (min (prev.headD 0) (rest.headD 0))) :: rest
def baseRow : Seq → List Nat
  | [] => [0]
  | _ :: t => (t.length + 1) :: baseRow t
def rowOf (t : Seq) : Seq → List Nat
  | [] => baseRow t
  | x :: s => nextRow x t (rowOf t s)
/-- Edit distance by dynamic programming (|s|·|t| steps). -/
def distance (s t : Seq) : Nat := (rowOf t s).headD 0

/-- `lev` is the textbook recursion; `distance` computes it quickly. -/
def lev : Seq → Seq → Nat
  | [], t => t.length
  | x :: s, t => go x s t
where
  go (x : N) (s : Seq) : Seq → Nat
    | [] => lev s [] + 1
    | y :: t => if x = y then lev s t else 1 + min (lev s t) (min (lev s (y :: t)) (go x s t))

def suffixes : Seq → List Seq
  | [] => [[]]
  | y :: t => (y :: t) :: suffixes t
theorem suffixes_head (t : Seq) (f : Seq → Nat) : ((suffixes t).map f).headD 0 = f t := by
  cases t <;> simp [suffixes]
theorem baseRow_eq (t : Seq) : baseRow t = (suffixes t).map (lev []) := by
  induction t with
  | nil => simp [baseRow, suffixes, lev]
  | cons y t ih => simp [baseRow, suffixes, lev, ih]
theorem nextRow_eq (x : N) (s t : Seq) :
    nextRow x t ((suffixes t).map (lev s)) = (suffixes t).map (lev (x :: s)) := by
  induction t with
  | nil => simp [nextRow, suffixes, lev, lev.go]
  | cons y t ih =>
    have hd := suffixes_head t (lev s)
    have hd' := suffixes_head t (lev (x :: s))
    simp only [suffixes, List.map_cons, nextRow, List.tail_cons, ih, hd, hd', List.headD_cons]
    simp [lev, lev.go]
theorem rowOf_eq (t s : Seq) : rowOf t s = (suffixes t).map (lev s) := by
  induction s with
  | nil => exact baseRow_eq t
  | cons x s ih => rw [rowOf, ih, nextRow_eq]
theorem distance_eq (s t : Seq) : distance s t = lev s t := by
  rw [distance, rowOf_eq, suffixes_head]

theorem lev_cons (x y : N) (s t : Seq) : lev (x :: s) (y :: t) =
    if x = y then lev s t else 1 + min (lev s t) (min (lev s (y :: t)) (lev (x :: s) t)) := by
  simp [lev, lev.go]
theorem lev_nil (x : N) (s : Seq) : lev (x :: s) [] = lev s [] + 1 := by simp [lev, lev.go]

/-- The distance is achieved by some edit. -/
theorem lev_edits : ∀ s t, Edits s t (lev s t) := by
  intro s
  induction s with
  | nil =>
    intro t
    induction t with
    | nil => simpa [lev] using Edits.nil
    | cons y t ih => simpa [lev] using Edits.ins y ih
  | cons x s ihs =>
    intro t
    induction t with
    | nil => rw [lev_nil]; exact .del x (ihs [])
    | cons y t iht =>
      rw [lev_cons]
      split
      · rename_i e; subst e; exact .keep x (ihs t)
      · have h1 := Edits.sub x y (ihs t)
        have h2 := Edits.del x (ihs (y :: t))
        have h3 := Edits.ins y iht
        rcases Nat.le_total (lev s t) (min (lev s (y :: t)) (lev (x :: s) t)) with h | h
        · rw [Nat.min_eq_left h, Nat.add_comm]; exact h1
        · rw [Nat.min_eq_right h]
          rcases Nat.le_total (lev s (y :: t)) (lev (x :: s) t) with k | k
          · rw [Nat.min_eq_left k, Nat.add_comm]; exact h2
          · rw [Nat.min_eq_right k, Nat.add_comm]; exact h3

/-- Dropping or adding one leading base moves the distance by at most one. -/
theorem lev_step : ∀ s t, (∀ x, lev s t ≤ lev (x :: s) t + 1 ∧ lev (x :: s) t ≤ lev s t + 1) ∧
    (∀ y, lev s t ≤ lev s (y :: t) + 1 ∧ lev s (y :: t) ≤ lev s t + 1) := by
  intro s
  induction s with
  | nil =>
    intro t
    constructor
    · intro x
      induction t with
      | nil => simp [lev, lev.go]
      | cons y t ih =>
        rw [lev_cons]
        have a : lev [] (y :: t) = t.length + 1 := by simp [lev]
        have b : lev [] t = t.length := by simp [lev]
        simp only [a, b] at ih ⊢
        split <;> omega
    · intro y; simp only [lev, List.length_cons]; omega
  | cons z s ihs =>
    intro t
    induction t with
    | nil =>
      constructor
      · intro x; simp only [lev_nil]; omega
      · intro y
        have h1 := (ihs []).1 z
        have h2 := (ihs []).2 y
        simp only [lev_nil, lev_cons]
        split <;> omega
    | cons w t iht =>
      have key : ∀ y, lev (z :: s) (w :: t) ≤ lev (z :: s) (y :: w :: t) + 1 ∧
          lev (z :: s) (y :: w :: t) ≤ lev (z :: s) (w :: t) + 1 := by
        intro y
        have h1 := (ihs (w :: t)).1 z
        have h2 := (ihs (w :: t)).2 y
        rw [lev_cons z y]
        split <;> omega
      refine ⟨fun x => ?_, key⟩
      have h1 := iht.1 x
      have h2 := iht.2 w
      rw [lev_cons x w]
      split <;> omega

/-- No edit is cheaper. -/
theorem lev_least {s t n} (h : Edits s t n) : lev s t ≤ n := by
  induction h with
  | nil => simp [lev]
  | keep x _ ih => rw [lev_cons]; simpa using ih
  | sub x y _ ih => rw [lev_cons]; split <;> omega
  | @del s t n x _ ih => have := ((lev_step s t).1 x).2; omega
  | @ins s t n y _ ih => have := ((lev_step s t).2 y).2; omega

/-- **The computed distance is exactly the minimum number of edits.** -/
theorem distance_optimal (s t : Seq) :
    Edits s t (distance s t) ∧ ∀ n, Edits s t n → distance s t ≤ n := by
  rw [distance_eq]; exact ⟨lev_edits s t, fun _ h => lev_least h⟩

end EvidenceKernel.Dna
