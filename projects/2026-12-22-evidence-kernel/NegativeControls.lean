import EvidenceKernel
/-! Every theorem here is FALSE. The check passes only if Lean rejects all of them. -/
open EvidenceKernel
-- the 2023 range with a high New Kingdom start does not force 1538
theorem bad1 : Forced (fun y => Thera.Therasia2023 y ∧ Thera.AfterNewKingdom 1560 y ∧ Thera.IceCore y) (· = 1538) := by
  refine ⟨⟨1538, by simp [Thera.Therasia2023, Thera.AfterNewKingdom, Thera.IceCore]⟩, ?_⟩
  rintro y ⟨h, k, i⟩; simp only [Thera.Therasia2023, Thera.AfterNewKingdom, Thera.IceCore] at h k i; omega
-- GAG cannot reach Lys only through GTG
theorem bad2 : Code.snvTo (.G, .A, .G) 'K' = [(.G, .T, .G)] := by decide
-- Gln is not the only 10 ppm explanation of the 128.05858 gap
theorem bad3 : Mass.explain 12805858 128 = ["Q"] := by decide
