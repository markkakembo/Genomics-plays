import EvidenceKernel
/-!
Dating checker. Premises are difference constraints between event times:
`t a - t b ≤ c`. This covers date ranges, stratigraphy ("A before B"), reign lengths
and synchronisms, plus either/or premises that offer several such options. A search program (untrusted) finds certificates; the theorems here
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

/-! ### Ledgers with either/or premises -/

/-- An either/or premise: at least one option holds. Each option is a list of constraints. -/
structure Choice where
  src : Nat
  options : List (List Con)
deriving Repr

structure Ledger where
  facts : List Con
  choices : List Choice
deriving Repr

def OneOf (cs : List Choice) (t : Times) : Prop := ∀ c ∈ cs, ∃ o ∈ c.options, Allowed o t
def Ledger.Allows (L : Ledger) (t : Times) : Prop := Allowed L.facts t ∧ OneOf L.choices t

def okFit (L : Ledger) (w : List Int) : Bool :=
  okWorld L.facts w && L.choices.all fun c => c.options.any fun o => okWorld o w
theorem okFit_sound {L w} (h : okFit L w = true) : L.Allows (world w) := by
  simp only [okFit, Bool.and_eq_true, List.all_eq_true, List.any_eq_true] at h
  exact ⟨okWorld_sound h.1, fun c hc => let ⟨o, ho, hw⟩ := h.2 c hc; ⟨o, ho, okWorld_sound hw⟩⟩

/-- A certificate: close the case at once, or split on the next either/or premise and
give one certificate per option. Positions count the facts, then the options taken. -/
inductive Cert
  | cycle (is : List Nat)
  | path (is : List Nat)
  | split (cases : List Cert)

/-- What is to be shown: `some (a, b, c)` is `t a - t b ≤ c`; `none` is a contradiction. -/
def Goal : Option (Nat × Nat × Int) → Times → Prop
  | some (a, b, c), t => t a - t b ≤ c
  | none, _ => False

def check (goal : Option (Nat × Nat × Int)) : List Choice → List Con → Cert → Bool
  | _, K, .cycle is => okCycle K is
  | _, K, .path is => match goal with
    | some (a, b, c) => okPath K is a b c
    | none => false
  | [], _, .split _ => false
  | c :: cs, K, .split l =>
    c.options.length == l.length && (c.options.zip l).all fun p => check goal cs (K ++ p.1) p.2

/-- An accepted certificate has dealt with every option of every premise it splits on. -/
theorem check_sound {goal} {t : Times} : ∀ (cs : List Choice) (K : List Con) (x : Cert),
    check goal cs K x = true → Allowed K t → OneOf cs t → Goal goal t := by
  have cyc : ∀ K is, okCycle K is = true → Allowed K t → Goal goal t := fun K is h ht =>
    (okCycle_sound h t fun k hk => ht k (pick_mem hk)).elim
  have pth : ∀ K is, (match goal with
      | some (a, b, c) => okPath K is a b c
      | none => false) = true → Allowed K t → Goal goal t := by
    intro K is h ht
    split at h
    · exact okPath_sound h ht
    · simp at h
  intro cs
  induction cs with
  | nil =>
    intro K x h ht _
    cases x with
    | cycle is => exact cyc K is (by simpa [check] using h) ht
    | path is => exact pth K is (by simpa only [check] using h) ht
    | split l => simp [check] at h
  | cons c cs ih =>
    intro K x h ht hc
    cases x with
    | cycle is => exact cyc K is (by simpa [check] using h) ht
    | path is => exact pth K is (by simpa only [check] using h) ht
    | split l =>
      simp only [check, Bool.and_eq_true, beq_iff_eq, List.all_eq_true] at h
      obtain ⟨o, ho, hot⟩ := hc c (by simp)
      obtain ⟨n, hn, rfl⟩ := List.getElem_of_mem ho
      have hl : n < l.length := h.1 ▸ hn
      have hz : (c.options[n], l[n]) ∈ c.options.zip l := by
        have : (c.options.zip l)[n]'(by rw [List.length_zip]; omega) = (c.options[n], l[n]) := by simp
        rw [← this]; exact List.getElem_mem _
      refine ih _ _ (h.2 _ hz) ?_ (fun d hd => hc d (by simp [hd]))
      intro k hk
      rcases List.mem_append.mp hk with hk | hk
      · exact ht k hk
      · exact hot k hk

/-! ### The four verdicts. A claim is `t a - t b ≤ c`. -/
def Claim (a b : Nat) (c : Int) (t : Times) : Prop := t a - t b ≤ c

theorem conflict {L : Ledger} (x : Cert) (h : check none L.choices L.facts x = true) :
    Conflict L.Allows := fun ⟨_, ht⟩ => check_sound _ _ _ h ht.1 ht.2

theorem forced {L : Ledger} {a b c} (w : List Int) (x : Cert) (hw : okFit L w = true)
    (h : check (some (a, b, c)) L.choices L.facts x = true) : Forced L.Allows (Claim a b c) :=
  ⟨⟨_, okFit_sound hw⟩, fun _ ht => check_sound _ _ _ h ht.1 ht.2⟩

theorem refuted {L : Ledger} {a b c} (w : List Int) (x : Cert) (hw : okFit L w = true)
    (h : check (some (b, a, -c - 1)) L.choices L.facts x = true) :
    Refuted L.Allows (Claim a b c) :=
  ⟨⟨_, okFit_sound hw⟩, fun t ht hc => by
    have : t b - t a ≤ -c - 1 := check_sound _ _ _ h ht.1 ht.2
    simp only [Claim] at hc; omega⟩

theorem underdetermined {L : Ledger} {a b c} (w v : List Int)
    (hw : okFit L w = true) (hv : okFit L v = true)
    (h1 : world w a - world w b ≤ c) (h2 : ¬ world v a - world v b ≤ c) :
    Underdetermined L.Allows (Claim a b c) :=
  ⟨⟨_, okFit_sound hw, h1⟩, ⟨_, okFit_sound hv, h2⟩⟩

theorem consistent {L : Ledger} (w : List Int) (h : okFit L w = true) : ∃ t, L.Allows t :=
  ⟨_, okFit_sound h⟩

/-- The ledger with one option taken as fact. Used to ask which options are still possible. -/
def Ledger.taking (L : Ledger) (o : List Con) : Ledger := ⟨L.facts ++ o, L.choices⟩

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

/-- Only the premises numbered in `S`. -/
def Ledger.only (L : Ledger) (S : List Nat) : Ledger :=
  ⟨L.facts.filter fun k => S.contains k.src, L.choices.filter fun c => S.contains c.src⟩
/-- Premises left after giving up those numbered in `V`. An either/or premise goes as a whole. -/
def Ledger.without (L : Ledger) (V : List Nat) : Ledger :=
  ⟨L.facts.filter fun k => !V.contains k.src, L.choices.filter fun c => !V.contains c.src⟩

/-- **At least `n+1` premises must go**: no choice of `n` or fewer restores consistency.
Each listed set of premises is certified contradictory by itself. -/
theorem must_drop {L : Ledger} (n : Nat) (cs : List (List Nat × Cert))
    (hc : (cs.all fun p => check none (L.only p.1).choices (L.only p.1).facts p.2) = true)
    (hh : hittable n (cs.map (·.1)) = false) :
    ∀ V : List Nat, V.length ≤ n → Conflict (L.without V).Allows := by
  rintro V hV ⟨t, hf, ho⟩
  have : hittable n (cs.map (·.1)) = true := by
    refine hittable_complete n _ V hV ?_
    intro S hS
    obtain ⟨p, hp, rfl⟩ := List.mem_map.mp hS
    refine Classical.byContradiction fun hno => ?_
    have hV : ∀ s ∈ p.1, (!V.contains s) = true := by
      intro s hs
      simp only [Bool.not_eq_true', List.contains_eq_mem, decide_eq_false_iff_not]
      exact fun h => hno ⟨s, hs, h⟩
    refine check_sound (goal := none) (t := t) _ _ _ (List.all_eq_true.mp hc p hp) ?_ ?_
    · intro k hk
      obtain ⟨h1, h2⟩ := List.mem_filter.mp hk
      exact hf k (List.mem_filter.mpr ⟨h1, hV _ (by simpa using h2)⟩)
    · intro c hk
      obtain ⟨h1, h2⟩ := List.mem_filter.mp hk
      exact ho c (List.mem_filter.mpr ⟨h1, hV _ (by simpa using h2)⟩)
  simp [hh] at this

end EvidenceKernel.Dating
