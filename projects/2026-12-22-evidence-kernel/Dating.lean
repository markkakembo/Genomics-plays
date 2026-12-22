import EvidenceKernel
/-!
Dating checker. Premises are difference constraints between event times:
`t a - t b ≤ c`. This covers date ranges, stratigraphy ("A before B"), reign lengths
and synchronisms. A search program (untrusted) finds certificates; the theorems here
say what an accepted certificate proves. Core Lean only.
-/
namespace EvidenceKernel.Dating

/-- `t a - t b ≤ c`, asserted by the premise numbered `src`. -/
structure Con where
  a : Nat
  b : Nat
  c : Int
  src : Nat
deriving DecidableEq, Repr

abbrev Times := Nat → Int
def Con.Holds (k : Con) (t : Times) : Prop := t k.a - t k.b ≤ k.c
def Allowed (K : List Con) (t : Times) : Prop := ∀ k ∈ K, k.Holds t

/-- An explicit assignment of times, given as a list. -/
def world (w : List Int) : Times := fun i => w.getD i 0
def okWorld (K : List Con) (w : List Int) : Bool :=
  K.all fun k => decide (world w k.a - world w k.b ≤ k.c)

theorem okWorld_sound {K w} (h : okWorld K w = true) : Allowed K (world w) := by
  intro k hk
  have := List.all_eq_true.mp h k hk
  simpa [Con.Holds] using this

/-- Add up a chain of constraints `a-b ≤ c₁, b-d ≤ c₂, …` into one. -/
def compose : List Con → Option (Nat × Nat × Int)
  | [] => none
  | [k] => some (k.a, k.b, k.c)
  | k :: ks => match compose ks with
    | some (a, b, c) => if k.b = a then some (k.a, b, k.c + c) else none
    | none => none

theorem compose_sound (t : Times) : ∀ (p : List Con) (a b : Nat) (c : Int),
    (∀ k ∈ p, k.Holds t) → compose p = some (a, b, c) → t a - t b ≤ c := by
  intro p
  induction p with
  | nil => intro a b c _ h; simp [compose] at h
  | cons k ks ih =>
    intro a b c hp h
    have hk : t k.a - t k.b ≤ k.c := hp k (by simp)
    cases ks with
    | nil =>
      simp only [compose, Option.some.injEq, Prod.mk.injEq] at h
      obtain ⟨rfl, rfl, rfl⟩ := h; exact hk
    | cons k' ks' =>
      rw [compose] at h
      · split at h
        · rename_i a' b' c' heq
          split at h
          · rename_i e
            simp only [Option.some.injEq, Prod.mk.injEq] at h
            obtain ⟨rfl, rfl, rfl⟩ := h
            have := ih a' b' c' (fun x hx => hp x (by simp [hx])) heq
            rw [← e] at this; omega
          · simp at h
        · simp at h
      · simp

/-- Certificates name premises by position, so they can only use listed ones. -/
def pick (K : List Con) (is : List Nat) : List Con := is.filterMap fun i => K[i]?

theorem pick_mem {K : List Con} {is : List Nat} {k : Con} (h : k ∈ pick K is) : k ∈ K := by
  obtain ⟨i, _, hi⟩ := List.mem_filterMap.mp h
  exact List.mem_of_getElem? hi

/-- The chain proves `t a - t b ≤ c`. -/
def okPath (K : List Con) (is : List Nat) (a b : Nat) (c : Int) : Bool :=
  match compose (pick K is) with
  | some (a', b', s) => decide (a' = a ∧ b' = b ∧ s ≤ c)
  | none => false

theorem okPath_sound {K is a b c} (h : okPath K is a b c = true) {t : Times}
    (ht : Allowed K t) : t a - t b ≤ c := by
  unfold okPath at h
  split at h
  · rename_i a' b' s heq
    obtain ⟨rfl, rfl, hs⟩ := of_decide_eq_true h
    have := compose_sound t _ _ _ _ (fun k hk => ht k (pick_mem hk)) heq
    omega
  · simp at h

/-- The chain closes on itself with a negative total: impossible. -/
def okCycle (K : List Con) (is : List Nat) : Bool :=
  match compose (pick K is) with
  | some (a, b, s) => decide (a = b ∧ s < 0)
  | none => false

theorem okCycle_sound {K is} (h : okCycle K is = true) (t : Times) :
    ¬ ∀ k ∈ pick K is, k.Holds t := by
  intro ht
  unfold okCycle at h
  split at h
  · rename_i a b s heq
    obtain ⟨rfl, hs⟩ := of_decide_eq_true h
    have := compose_sound t _ _ _ _ ht heq
    omega
  · simp at h

/-! ### The four verdicts. A claim is `t a - t b ≤ c`. -/
def Claim (a b : Nat) (c : Int) (t : Times) : Prop := t a - t b ≤ c

theorem conflict {K} (is : List Nat) (h : okCycle K is = true) : Conflict (Allowed K) :=
  fun ⟨t, ht⟩ => okCycle_sound h t fun k hk => ht k (pick_mem hk)

theorem forced {K a b c} (w : List Int) (is : List Nat)
    (hw : okWorld K w = true) (h : okPath K is a b c = true) :
    Forced (Allowed K) (Claim a b c) :=
  ⟨⟨_, okWorld_sound hw⟩, fun _ ht => okPath_sound h ht⟩

theorem refuted {K a b c} (w : List Int) (is : List Nat)
    (hw : okWorld K w = true) (h : okPath K is b a (-c - 1) = true) :
    Refuted (Allowed K) (Claim a b c) :=
  ⟨⟨_, okWorld_sound hw⟩, fun t ht hc => by
    have := okPath_sound h ht; simp only [Claim] at hc; omega⟩

theorem underdetermined {K a b c} (w v : List Int)
    (hw : okWorld K w = true) (hv : okWorld K v = true)
    (h1 : world w a - world w b ≤ c) (h2 : ¬ world v a - world v b ≤ c) :
    Underdetermined (Allowed K) (Claim a b c) :=
  ⟨⟨_, okWorld_sound hw, h1⟩, ⟨_, okWorld_sound hv, h2⟩⟩

/-! ### Fewest premises that must be given up -/

/-- Can every conflict be hit by giving up at most `n` premises? -/
def hittable : Nat → List (List Nat) → Bool
  | _, [] => true
  | 0, _ :: _ => false
  | n + 1, c :: cs => c.any fun s => hittable n (cs.filter fun d => !d.contains s)

theorem hittable_complete : ∀ (n : Nat) (cs : List (List Nat)) (V : List Nat),
    V.length ≤ n → (∀ c ∈ cs, ∃ s ∈ c, s ∈ V) → hittable n cs = true := by
  intro n
  induction n with
  | zero =>
    intro cs V hV h
    cases cs with
    | nil => rfl
    | cons c cs =>
      obtain ⟨s, _, hs⟩ := h c (by simp)
      have : V = [] := List.length_eq_zero_iff.mp (by omega)
      simp [this] at hs
  | succ n ih =>
    intro cs V hV h
    cases cs with
    | nil => rfl
    | cons c cs =>
      obtain ⟨s, hsc, hsV⟩ := h c (by simp)
      simp only [hittable, List.any_eq_true]
      refine ⟨s, hsc, ih _ (V.erase s) ?_ ?_⟩
      · rw [List.length_erase_of_mem hsV]; omega
      · intro d hd
        obtain ⟨hd1, hd2⟩ := List.mem_filter.mp hd
        obtain ⟨r, hr, hrV⟩ := h d (by simp [hd1])
        refine ⟨r, hr, (List.mem_erase_of_ne ?_).mpr hrV⟩
        rintro rfl
        simp [hr] at hd2

/-- Premises left after giving up those numbered in `V`. -/
def without (K : List Con) (V : List Nat) : List Con := K.filter fun k => !V.contains k.src

/-- **At least `n+1` premises must go**: no choice of `n` or fewer restores consistency. -/
theorem must_drop {K : List Con} (n : Nat) (cycles : List (List Nat))
    (hc : cycles.all (okCycle K) = true)
    (hh : hittable n (cycles.map fun is => (pick K is).map Con.src) = false) :
    ∀ V : List Nat, V.length ≤ n → Conflict (Allowed (without K V)) := by
  rintro V hV ⟨t, ht⟩
  have : hittable n (cycles.map fun is => (pick K is).map Con.src) = true := by
    refine hittable_complete n _ V hV ?_
    intro c hcm
    obtain ⟨is, his, rfl⟩ := List.mem_map.mp hcm
    refine Classical.byContradiction fun hno => ?_
    refine okCycle_sound (List.all_eq_true.mp hc is his) t fun k hk => ht k ?_
    refine List.mem_filter.mpr ⟨pick_mem hk, ?_⟩
    simp only [Bool.not_eq_true', List.contains_eq_mem, decide_eq_false_iff_not]
    exact fun hin => hno ⟨k.src, List.mem_map.mpr ⟨k, hk, rfl⟩, hin⟩
  simp [hh] at this

/-- Giving up exactly these works. -/
theorem enough {K : List Con} (V : List Nat) (w : List Int)
    (h : okWorld (without K V) w = true) : ∃ t, Allowed (without K V) t :=
  ⟨_, okWorld_sound h⟩

end EvidenceKernel.Dating
