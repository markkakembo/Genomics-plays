# Evidence Kernel: a path to Lean-checked verdicts outside mathematics

Status: working prototype, developed with AI assistance, not reviewed by a domain expert.
Run it with `LEAN=/path/to/lean bash check.sh` (tested with Lean 4.27.0, no Mathlib).

## The boundary

Lean cannot check that an olive shrub died in 1538 BCE. It can check that a conclusion follows from a
list of named premises, that no premise is hidden, and that the conclusion was not overstated.
So the target is never "Lean proved the history". It is:

> **Given exactly these premises, this verdict is forced. Disagree? Name the premise.**

The physics and biology desks of [Left to Solve](https://lefttosolve.com), an open-problems site, exclude questions "that only new experiments, observations or data on
one sample could settle". This proposal does not lift that rule. It adds a different object those
questions can have: a checked verdict *relative to an evidence ledger*.

## Four verdicts

| Verdict | Meaning | What Lean checks |
|---|---|---|
| Forced | Every world the evidence allows satisfies the claim | proof, plus one allowed world |
| Refuted | No allowed world satisfies it | proof, plus one allowed world |
| Underdetermined | The evidence allows both answers | two explicit worlds |
| Conflict | The premises contradict each other | proof that no world exists |

`verdict_exhaustive` proves that every claim gets one of these. The third is the most valuable outside
mathematics: it proves that **more argument cannot settle the question, only new evidence can**,
and the two worlds show which measurement would separate them.

"One allowed world" is required because contradictory premises would otherwise prove anything.

## What the prototype proves

| Field | Result | Data |
|---|---|---|
| Archaeology | The 2006 radiocarbon range for Thera (1627-1600 BCE) conflicts with an eruption after the start of the New Kingdom, for any start in 1600 BCE or later | published ranges |
| Archaeology | With the 2023 range and a start in 1540, the c. 1538 ice-core candidate is forced. With a start in 1560 the same claim is underdetermined | published ranges |
| Archaeology | The 2023 range excludes the 1611 candidate by one year, so that exclusion is fragile | published ranges |
| DNA and manuscripts | Two variants that each arose once on a tree never show all four combinations | general theorem |
| DNA | From codon GAG, one base change gives Val only as GTG. Met to Trp needs at least two changes | standard genetic code |
| Proteins | A 128.05858 Da gap at 10 ppm excludes Lys but fits both Gln and Gly+Ala | residue masses |
| Proteins | Swapping Leu and Ile never changes a peptide's mass, so intact mass cannot separate them | general theorem |
| Any | A two-premise conclusion fails with at most the sum of the premises' failure weights, with no independence assumption | general theorem |

`NegativeControls.lean` holds three false claims. `check.sh` passes only if Lean rejects all three.

The four-combination theorem is the four-gamete test of population genetics. The same proof covers
manuscripts: four combinations of two readings rule out a contamination-free stemma in which each reading arose once.

### Limits of the Thera example
- The ranges are 95.4 % ranges, treated here as hard limits. Two such premises carry a combined failure
  allowance of up to 9.2 %. They are also conditional on a calibration model.
- "c. 1538" is entered as exactly 1538, although the source says that layer is less securely dated.
- "The eruption is one of the listed ice-core layers" is itself a premise. The source also lists
  events at 1586 and 1550 BCE that it considers less likely, and they are left out here.
- The source does not wholly rule out 1611. The hard-limit model does, by one year. Reporting that
  margin with the verdict is the safeguard.

Source: Pearson et al. 2023, https://doi.org/10.1038/s41598-023-33696-w (retrieved through PubMed).
The 2006 range is from Friedrich et al. 2006, seen through secondary sources only.

## The two checkers

Write a JSON case and run it. Python searches for a certificate and is **not trusted**. A verdict prints
only if Lean accepts the certificate, using theorems in `Dating.lean` or `Dna.lean` proved once for all cases.

```bash
LEAN=/path/to/lean python3 ek.py dating examples/thera.json
LEAN=/path/to/lean python3 ek.py dna examples/hbb.json --keep out   # also writes out/Case.lean
```

**Dating** (`examples/thera*.json`, `kings*.json`). Premises are date ranges, "A before B", "n years
between A and B", or `either`: a list of options of which at least one holds. For each `either`, it reports which
options the other premises rule out. Output: a verdict per claim, the premises it rests on, and which single premises would undo
it. If the premises clash, it names the contradictions and proves the smallest number that must be given up.

**DNA** (`examples/hbb.json`). Checks a coding change (`c.`) against its stated protein change (`p.`), lists
every single-base cause of a protein change, and computes edit distance with a proof that no cheaper edit exists.

### Worked result: the reigns in 1-2 Kings
Read with no overlapping reigns and counts allowed to be a year off, the 28 statements from Jeroboam to
Jehu contradict each other. At least two must be re-read, and exactly two pairs suffice: 2 Kgs 1:17 together
with one half of 1 Kgs 16:23. Those are the places where scholars already posit a co-regency and the
Omri-Tibni contest. With both re-readings the text is consistent, and the span is forced to 91-95 years.
Lean checks the minimum of two and that each pair works; that no other pair works is the search program's finding.
This shows that the re-readings are *sufficient*, not that they are what happened.

**Prior work.** Rodger C. Young tested alternative readings of these reigns systematically with decision tables
("Tables of Reign Lengths from the Hebrew Court Recorders", JETS 48/2, 2005). The co-regency and Omri–Tibni
readings are long established (Thiele and others). What this checker adds is a machine-checked proof of each
step, not the readings themselves. The figures used are those of the King James text (the Hebrew tradition);
the Greek (Old Greek/Septuagint) figures differ in places and were not modelled.

Two things about the model matter here:
- "No overlapping reigns" is our assumption, not the text's. It is built into every premise that gives a
  reign length. The conflict between 2 Kgs 1:17 and 8:16 does not depend on it.
- 2 Kgs 8:16 says Jehoram of Judah began to reign "Jehoshaphat being then king of Judah", which itself
  describes an overlap. `kings.json` and `kings_reread.json` leave that clause out, and the 91-95 year span
  depends on that.

`kings_readings.json` honours the clause and gives the checker a choice of readings instead of picking for it:
- 1 Kgs 16:23: counting Omri's 12 years from Asa's year 31 is ruled out. Counting from Zimri's fall survives.
- 2 Kgs 1:17: counting "year 2 of Jehoram" from the beginning in 8:16 is ruled out. An earlier co-regency survives.
- 2 Kgs 8:17: both starting points for Jehoram's 8 years survive, so the figures do not decide it.
- The span becomes 90-95 years.

Only the listed readings are compared. An option that survives is possible, not established, and one that nobody
listed is not considered.

### Worked result: Thera and the ice cores
`thera_icecore.json` assumes the eruption is one of the dated sulfate layers in its source, and leaves the start
of the New Kingdom open between the high and conventional views. The 1611 and 1586 BCE layers are ruled out, by
the archaeological premise. The 1562-1555, 1550 and c. 1538 layers all survive, so this evidence does not decide
between them. "By" names one sufficient set of premises; there may be others.

### Trusted, and not proved
- The translation from JSON to Lean (dates, HGVS notation). Read `Case.lean` if a verdict matters.
- The premises themselves. Lean checks what follows from them, not whether they are true.

### Source checks (2026-12-22)
- **HBB:** the reference is identical to the coding sequence of NM_000518.5 fetched from NCBI (444 bases).
- **1-2 Kings:** all 28 figures match the King James text (Project Gutenberg eBook 10). Other textual
  traditions, such as the Greek, were not compared and may give different figures.

### Not supported
- Dating: probabilities, and durations finer than a year. Ranges are hard limits. Options cannot be nested, and
  a case that needs more than 4,000 combinations is refused.
- DNA: introns, UTRs, start or stop loss, in-frame insertions and deletions at protein level, and frames
  with no stop inside the sequence. These print NOT JUDGED. This is not a clinical tool.

## The verification ladder

| Level | Requirement | Who or what checks |
|---|---|---|
| 0 Claim | One sentence with a truth value, and what would falsify it | person |
| 1 Ledger | Every premise named, sourced, quoted, hashed, with a failure weight | script and person |
| 2 Model | Worlds, evidence and claim defined in Lean, readable by a domain expert | two experts, blind to the verdict |
| 3 Verdict | One of the four, standard axioms only | Lean |
| 4 Fragility | Smallest premise change that flips the verdict, and which sources can be dropped | Lean |
| 5 Exposure | A public challenge period and a pre-registered next measurement | adversaries, then nature |

Level 3 is "Lean level". Levels 1, 2 and 5 are where these fields will actually go wrong.

## Portfolio

**Ready now: finite and exact**
- *Bioinformatics:* certify outputs, not programs. An aligner or phylogeny tool emits a result plus a
  small certificate, and Lean checks it: an alignment is optimal, a tree is most parsimonious, a set of
  haplotypes needs at least k recombinations.
- *DNA:* a consistency checker for variant reports (does the DNA change produce the stated protein change?).
- *DNA k-mers:* `minimizer-density-lower-bound-dna`, an open problem on the Left to Solve biology desk. A lookup table that
  attains 439/1024 at (w,k) = (3,4) would be a real result with a small finite check.
- *Proteins:* peptide identification with a proved list of every alternative the spectrum allows;
  lattice folds with matching energy bounds.

**Next: constraint reasoning over sources**
- *Archaeology:* stratigraphy (A lies below B) plus dates is a system of difference constraints. A
  contradiction is a cycle, so its certificate is short and names the guilty premises.
- *History:* reign lengths, synchronisms and eclipse records are the same system. King lists are a natural first corpus.
- *Manuscripts and languages:* tree or no tree, and the least contamination or borrowing needed.
- *Provenance:* prove that an object's documented custody has a gap, or that two documents cannot both be genuine.

**Hard: statistical claims**
- *Ancient DNA, isotopes, radiocarbon:* exact rational likelihood bounds under a stated model. Lean
  can check the arithmetic and the model comparison. It cannot check that the model is right.

**Out of reach:** motive, meaning, "why did Rome fall". Break these into sub-claims with truth values,
or do not list them.

## Roadmap with stopping rules

1. **Pilot, one dispute per field.** Thera, one variant report set, one manuscript tradition.
   *Stop if* two experts given the same sources write models with different verdicts more than about
   one time in three. That would mean the difficulty is in the modelling, and Lean adds false confidence.
2. **Certificate checkers.** Proved correct once, so new cases need data, not proofs. Built: difference
   constraints with either/or premises, and edit distance. Still to do: tree compatibility.
3. **Ledger format.** JSON premises with quote, DOI, file hash and failure weight, compiled to Lean
   hypotheses, so a premise cannot be used without being listed.
4. **Desk proposal.** A fourth contract, "verdict relative to a ledger", with its ceiling stated: it
   never marks a question settled. Needs maintainer agreement before any code goes into that site.
5. **Scale** only after an adversarial round: outsiders try to get a wrong but Lean-accepted verdict through.

## How this fails

| Failure | Defence |
|---|---|
| The Lean statement does not say what the claim says | blind double modelling, false controls |
| A decisive premise is smuggled into a definition | definitions reviewed as premises |
| Contradictory premises prove everything | an allowed world is required |
| Correlated sources counted as independent | sum of failure weights, never a product |
| "Lean-verified" is quoted without its premises | the verdict text always carries the ledger |

The last one is the largest risk. A green tick on a contested history will travel further than its caveats.
